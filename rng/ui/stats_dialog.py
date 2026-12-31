"""统计窗口：摘要卡片 + 柱状图 + 环形饼图。

统计数据直接来自当前保留的历史记录（每个历史条目里的所有数字都计入一次）。
类别很多时由 :func:`rng.stats.build_chart_data` 自动合并区间 / 合并为「其它」，
图表本身不会因为结果精细或种类多而变得拥挤。
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..i18n import Translator
from ..stats import ChartData, build_chart_data
from .charts import BarChartWidget, PieChartWidget


def _format_stat(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


class _StatCard(QFrame):
    """顶部的一张摘要卡片：大号数字 + 标题 + 补充说明。"""

    def __init__(self, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)
        self.caption = QLabel(caption)
        self.caption.setObjectName("statCardCaption")
        self.value = QLabel("—")
        self.value.setObjectName("statCardValue")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.sub = QLabel("")
        self.sub.setObjectName("statCardSub")
        self.sub.setWordWrap(True)
        layout.addWidget(self.caption)
        layout.addWidget(self.value)
        layout.addWidget(self.sub)
        layout.addStretch(1)

    def set_content(self, value: str, sub: str = "", tooltip: str = "") -> None:
        self.value.setText(value)
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))
        tip = tooltip or value
        self.value.setToolTip(tip)
        self.caption.setToolTip(tip)


class StatsDialog(QDialog):
    """会话统计窗口（柱状图 + 饼图 + 摘要）。"""

    def __init__(
        self,
        counts: Mapping[int | float, int] | None = None,
        format_value: Callable[[int | float], str] | None = None,
        *,
        accent: str = "#4f8cff",
        theme_name: str = "dark",
        tr: Translator | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tr = tr or Translator()
        self._format_value = format_value or (lambda value: str(value))
        self._raw_counts: Counter = Counter(counts or {})
        self._data: ChartData | None = None

        self.setWindowTitle(self._tr("stats_dialog_title"))
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumSize(620, 480)
        self.resize(920, 900)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        title = QLabel(self._tr("stats_dialog_title"))
        title.setObjectName("dialogTitle")
        subtitle = QLabel(self._tr("stats_subtitle"))
        subtitle.setObjectName("status")
        subtitle.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("statsContent")
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 4, 6, 4)
        body.setSpacing(12)

        # ---- 摘要卡片 ----
        self._cards = QGridLayout()
        self._cards.setHorizontalSpacing(10)
        self._cards.setVerticalSpacing(10)
        self.card_total = _StatCard(self._tr("stats_card_total"))
        self.card_distinct = _StatCard(self._tr("stats_card_distinct"))
        self.card_top = _StatCard(self._tr("stats_card_top"))
        self.card_avg = _StatCard(self._tr("stats_card_avg"))
        for column, card in enumerate((self.card_total, self.card_distinct, self.card_top, self.card_avg)):
            self._cards.addWidget(card, 0, column)
            self._cards.setColumnStretch(column, 1)
        body.addLayout(self._cards)

        # ---- 柱状图 ----
        self._bar_title = QLabel(self._tr("chart_bar_title"))
        self._bar_title.setObjectName("sectionTitle")
        self._bar_caption = QLabel("")
        self._bar_caption.setObjectName("status")
        self._bar_caption.setWordWrap(True)
        self.bar_chart = BarChartWidget()
        self.bar_chart.setMinimumHeight(250)
        body.addWidget(self._bar_title)
        body.addWidget(self._bar_caption)
        body.addWidget(self.bar_chart)

        # ---- 饼图 ----
        self._pie_title = QLabel(self._tr("chart_pie_title"))
        self._pie_title.setObjectName("sectionTitle")
        self._pie_caption = QLabel("")
        self._pie_caption.setObjectName("status")
        self._pie_caption.setWordWrap(True)
        self.pie_chart = PieChartWidget()
        self.pie_chart.set_center_caption(self._tr("stats_pie_center"))
        self.pie_chart.setMinimumHeight(240)
        body.addWidget(self._pie_title)
        body.addWidget(self._pie_caption)
        body.addWidget(self.pie_chart)

        self._empty_hint = QLabel(self._tr("stats_empty_hint"))
        self._empty_hint.setObjectName("status")
        self._empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_hint.setWordWrap(True)
        body.addWidget(self._empty_hint)
        body.addStretch(1)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        source_hint = QLabel(self._tr("stats_source_hint"))
        source_hint.setObjectName("status")
        source_hint.setWordWrap(True)
        close_btn = QPushButton(self._tr("btn_close"))
        close_btn.setObjectName("primary")
        close_btn.setDefault(True)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(source_hint, 1)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        self.bar_chart.set_style(accent, theme_name)
        self.pie_chart.set_style(accent, theme_name)
        self._refresh()

    def refresh(self, counts: Mapping[int | float, int] | None = None) -> None:
        """更新统计数字并重新绘制（数据来自主窗口本次会话的计数）。"""
        if counts is not None:
            self._raw_counts = Counter(counts)
        counts = Counter(
            {
                value: int(count)
                for value, count in self._raw_counts.items()
                if not isinstance(value, bool)
                and isinstance(value, (int, float))
                and int(count) > 0
            }
        )
        self._refresh()

    @property
    def chart_data(self) -> ChartData | None:
        return self._data

    def _refresh(self) -> None:
        counts = self._raw_counts
        total = sum(counts.values())
        other_label = self._tr("stats_other_label")
        try:
            data = build_chart_data(
                counts,
                self._format_value,
                max_bars=8,
                max_slices=6,
                other_label=other_label,
            )
        except Exception:
            data = None
        self._data = data

        if data is None or total <= 0:
            self.card_total.set_content("—", "")
            self.card_distinct.set_content("—", "")
            self.card_top.set_content("—", "")
            self.card_avg.set_content("—", "")
            self._bar_caption.setText("")
            self._pie_caption.setText("")
            self.bar_chart.set_data(None)
            self.pie_chart.set_data(None)
            for widget in (
                self._bar_title,
                self._bar_caption,
                self.bar_chart,
                self._pie_title,
                self._pie_caption,
                self.pie_chart,
            ):
                widget.setVisible(False)
            self._empty_hint.setVisible(True)
            return

        self._empty_hint.setVisible(False)
        for widget in (
            self._bar_title,
            self._bar_caption,
            self.bar_chart,
            self._pie_title,
            self._pie_caption,
            self.pie_chart,
        ):
            widget.setVisible(True)
        self.card_total.set_content(str(data.total), "")
        self.card_distinct.set_content(str(data.distinct), "")
        self.card_top.set_content(
            data.top_label,
            self._tr("stats_card_top_sub").format(count=data.top_count),
            data.top_label,
        )
        self.card_avg.set_content(
            _format_stat(data.total / data.distinct if data.distinct else 0.0),
            self._tr("stats_card_avg_sub"),
        )
        self.card_top.value.setToolTip(data.top_label)

        if data.mode == "bins":
            self._bar_caption.setText(
                self._tr("chart_bar_caption_bins").format(
                    distinct=data.distinct, bins=data.bin_count, max_bars=8
                )
            )
        else:
            self._bar_caption.setText(self._tr("chart_bar_caption_values"))
        shown = len(data.slices) - (1 if data.slices and data.slices[-1].is_other else 0)
        if data.others > 0:
            self._pie_caption.setText(
                self._tr("chart_pie_caption").format(shown=shown, others=data.others)
            )
        else:
            self._pie_caption.setText(
                self._tr("chart_pie_caption_all").format(count=data.distinct)
            )
        self.bar_chart.set_data(data)
        self.pie_chart.set_data(data)

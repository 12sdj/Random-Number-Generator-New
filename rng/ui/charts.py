"""轻量级自绘图表：柱状图与环形饼图（不依赖 matplotlib / QtCharts）。

两个控件都只依赖 :mod:`rng.stats` 生成的 :class:`~rng.stats.ChartData`，
颜色跟随当前主题与强调色；悬停时显示完整标签与占比，并在图上高亮对应项。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ..stats import ChartData, SliceDatum
from ..theme import palette as theme_palette


def _rotate_hue(color: QColor, degrees: float) -> QColor:
    hue, sat, val, alpha = color.getHsv()
    if hue < 0:
        hue = 0
    return QColor.fromHsv(int((hue + degrees) % 360), sat, val, alpha)


def series_colors(data: ChartData | None, accent: QColor) -> list[QColor]:
    """为图表条目生成一组协调的颜色：以强调色为起点做色相偏移。

    强调色接近灰色（饱和度很低）时，色相偏移没有意义，改用一组固定的高辨识度配色。
    """
    count = 0
    if data is not None:
        count = len(data.bars) if data.mode == "bins" or data.bars else len(data.slices)
    if count <= 0:
        return []
    hue, sat, val, _ = accent.getHsv()
    if sat >= 40:
        return [QColor.fromHsv(int((hue + i * 38) % 360), sat, val) for i in range(count)]
    fixed = ["#4f8cff", "#22c55e", "#f59e0b", "#ec4899", "#8b5cf6", "#06b6d4", "#ef4444", "#14b8a6"]
    return [QColor(fixed[i % len(fixed)]) for i in range(count)]


def _nice_ticks(max_count: float, target: int = 4) -> tuple[float, list[float]]:
    """返回 (纵轴顶值, 刻度列表)，让柱状图纵轴落在整数且不超过约 5 条网格线。"""
    if max_count <= 0:
        return 1.0, [0.0, 1.0]
    if max_count <= 4:
        top = int(math.ceil(max_count))
        return float(top), [float(i) for i in range(top + 1)]
    raw = max_count / target
    magnitude = 10.0 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1.0, 2.0, 2.5, 5.0, 10.0) if m * magnitude >= raw)
    if step < 1.0:
        step = 1.0
    top = math.ceil(max_count / step) * step
    ticks = []
    value = 0.0
    while value <= top + step * 0.5:
        ticks.append(round(value, 6))
        value += step
    return float(top), ticks


def _format_tick(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    return f"{value:.1f}".rstrip("0").rstrip(".")


class _ChartBase(QWidget):
    """图表控件的公共部分：主题色、悬停状态、提示文字与卡片背景。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data: ChartData | None = None
        self._accent = QColor("#4f8cff")
        self._theme = "dark"
        self._hover = -1
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(230)

    def set_data(self, data: ChartData | None) -> None:
        self._data = data
        self._hover = -1
        self.updateGeometry()
        self.update()

    def data(self) -> ChartData | None:
        return self._data

    def set_style(self, accent: str, theme: str) -> None:
        self._accent = QColor(accent)
        if not self._accent.isValid():
            self._accent = QColor("#4f8cff")
        self._theme = theme if theme in ("light", "dark") else "dark"
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(480, 300)

    def _palette(self) -> dict[str, str]:
        return theme_palette(self._theme)

    def _font(self, delta: int = 0, bold: bool = False) -> QFont:
        font = QFont(self.font())
        px = font.pixelSize()
        if px <= 0:
            px = 13
        font.setPixelSize(max(9, px + delta))
        font.setBold(bold)
        return font

    def _colors(self) -> list[QColor]:
        return series_colors(self._data, self._accent)

    def _paint_card(self, painter: QPainter, pal: dict[str, str]) -> None:
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        painter.setPen(QPen(QColor(pal["border"]), 1.0))
        painter.setBrush(QColor(pal["panel"]))
        painter.drawRoundedRect(rect, 12.0, 12.0)

    def _paint_empty(self, painter: QPainter, pal: dict[str, str]) -> None:
        painter.setPen(QColor(pal["sub"]))
        painter.setFont(self._font(0))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "—")

    def _elide(self, text: str, width: float, font: QFont) -> str:
        metrics = QFontMetricsF(font)
        if metrics.horizontalAdvance(text) <= width:
            return text
        return metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(8.0, width))

    def _tooltip(self, index: int) -> str:
        data = self._data
        if data is None or not (0 <= index < len(data.slices)):
            return ""
        datum: SliceDatum = data.slices[index]
        pct = (datum.count / data.total * 100.0) if data.total else 0.0
        return f"{datum.label}: {datum.count}  ({pct:.1f}%)"


class BarChartWidget(_ChartBase):
    """柱状图：类别不多时每个值一根柱；类别很多时自动合并为等宽区间柱。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hit_rects: list[tuple[QRectF, int]] = []
        self.setMinimumHeight(260)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(520, 320)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        found = -1
        for rect, index in self._hit_rects:
            if rect.contains(pos):
                found = index
                break
        if found != self._hover:
            self._hover = found
            self.update()
            if found >= 0:
                QToolTip.showText(event.globalPosition().toPoint(), self._tooltip(found), self)
            else:
                QToolTip.hideText()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover != -1:
            self._hover = -1
            self.update()
        QToolTip.hideText()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self._palette()
        self._paint_card(painter, pal)
        self._hit_rects = []
        data = self._data
        if data is None or not data.bars:
            self._paint_empty(painter, pal)
            return

        w, h = float(self.width()), float(self.height())
        text_color = QColor(pal["text"])
        sub_color = QColor(pal["sub"])
        border_color = QColor(pal["border"])
        font_axis = self._font(-2)
        font_label = self._font(-2)
        font_value = self._font(-1, bold=True)
        axis_metrics = QFontMetricsF(font_axis)
        label_metrics = QFontMetricsF(font_label)

        left = 18.0 + max(30.0, axis_metrics.horizontalAdvance(_format_tick(data.max_count * 2)))
        right = 16.0
        top = 26.0
        n = len(data.bars)
        slot_w = (w - left - right) / n
        max_line = max(
            (label_metrics.horizontalAdvance(line) for d in data.bars for line in d.label_lines),
            default=0.0,
        )
        rotated = n >= 4 and (max_line > slot_w * 0.94 or max_line > 70.0)
        bottom = 58.0 if rotated else (46.0 if any(len(d.label_lines) > 1 for d in data.bars) else 34.0)
        plot = QRectF(left, top, max(10.0, w - left - right), max(10.0, h - top - bottom))

        max_count = max(d.count for d in data.bars) or 1
        top_value, ticks = _nice_ticks(float(max_count))
        top_value = max(top_value, 1.0)
        colors = self._colors()

        # 横向网格与纵轴刻度
        painter.setFont(font_axis)
        for tick in ticks:
            y = plot.bottom() - plot.height() * (tick / top_value)
            pen = QPen(QColor(border_color.red(), border_color.green(), border_color.blue(), 150), 1.0)
            painter.setPen(pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(sub_color)
            painter.drawText(
                QRectF(2.0, y - 9.0, left - 8.0, 18.0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                _format_tick(tick),
            )

        bar_w = max(8.0, min(48.0, slot_w * 0.56))
        baseline = plot.bottom()
        for index, datum in enumerate(data.bars):
            slot_left = left + slot_w * index
            slot_rect = QRectF(slot_left, top, slot_w, plot.height())
            self._hit_rects.append((slot_rect, index))
            hovered = index == self._hover
            bar_h = plot.height() * (datum.count / max_count) * (max_count / top_value)
            # 按纵轴顶值换算：柱高 = 数量 / 顶值 * 绘图区高度
            bar_h = plot.height() * (datum.count / top_value)
            x = slot_left + (slot_w - bar_w) / 2.0
            rect = QRectF(x, baseline - bar_h, bar_w, bar_h)
            color = colors[index % len(colors)] if colors else self._accent
            if hovered:
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(color.red(), color.green(), color.blue(), 26))
                painter.drawRoundedRect(slot_rect.adjusted(3.0, 2.0, -3.0, -2.0), 8.0, 8.0)
                painter.restore()
                color = _rotate_hue(color, 0.0).lighter(114)
            painter.save()
            if rect.height() > 0.5:
                grad = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
                top_color = color.lighter(128)
                bottom_color = QColor(color.red(), color.green(), color.blue(), 200)
                grad.setColorAt(0.0, top_color)
                grad.setColorAt(1.0, bottom_color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawRoundedRect(rect, min(6.0, bar_w / 2.5), min(6.0, bar_w / 2.5))
                # 底部补一小段方角，让柱子“落地”
                if rect.height() > 6.0:
                    painter.drawRect(QRectF(rect.left(), rect.bottom() - 6.0, rect.width(), 6.0))
                if hovered:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(color.lighter(150), 1.4))
                    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), min(6.0, bar_w / 2.5), min(6.0, bar_w / 2.5))
            painter.restore()

            # 柱顶数量（柱数不多、放得下时始终显示）
            if n <= 8 and slot_w >= 26.0:
                painter.setFont(font_value)
                painter.setPen(self._accent if hovered else text_color)
                painter.drawText(
                    QRectF(slot_left, rect.top() - 20.0, slot_w, 18.0),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                    str(datum.count),
                )

            # 横轴标签
            painter.setFont(font_label)
            painter.setPen(QColor(pal["text"] if hovered else pal["sub"]))
            center_x = slot_left + slot_w / 2.0
            if rotated:
                painter.save()
                painter.translate(center_x + 4.0, baseline + 8.0)
                painter.rotate(-34.0)
                painter.drawText(QPointF(0.0, 0.0), self._elide(datum.label, 96.0, font_label))
                painter.restore()
            else:
                line_height = label_metrics.height()
                lines = datum.label_lines or (datum.label,)
                start_y = baseline + 7.0
                for line_index, line in enumerate(lines):
                    elided = self._elide(line, slot_w - 4.0, font_label)
                    painter.drawText(
                        QRectF(slot_left, start_y + line_index * line_height, slot_w, line_height),
                        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                        elided,
                    )
        painter.end()


class PieChartWidget(_ChartBase):
    """环形饼图：Top N 单独显示，其余合并为「其它」；右侧（窄屏时下方）为图例。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._center_caption = "Total"
        self._legend_rects: list[tuple[QRectF, int]] = []
        self._pie_geom: tuple[QPointF, float, float] | None = None

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(520, 250)

    def set_center_caption(self, caption: str) -> None:
        self._center_caption = caption
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        found = -1
        for rect, index in self._legend_rects:
            if rect.contains(pos):
                found = index
                break
        if found < 0:
            found = self._slice_at(pos)
        if found != self._hover:
            self._hover = found
            self.update()
            if found >= 0:
                QToolTip.showText(event.globalPosition().toPoint(), self._tooltip(found), self)
            else:
                QToolTip.hideText()
        super().mouseMoveEvent(event)

    def _slice_at(self, pos: QPointF) -> int:
        data = self._data
        if data is None or self._pie_geom is None or data.total <= 0:
            return -1
        center, inner, outer = self._pie_geom
        dx = pos.x() - center.x()
        dy = pos.y() - center.y()
        dist = math.hypot(dx, dy)
        if dist < inner or dist > outer:
            return -1
        # 从 12 点方向开始顺时针计算角度，与绘制顺序保持一致
        angle = (math.degrees(math.atan2(dx, -dy)) + 360.0) % 360.0
        cumulative = 0.0
        for index, datum in enumerate(data.slices):
            cumulative += datum.count / data.total * 360.0
            if angle <= cumulative:
                return index
        return len(data.slices) - 1

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover != -1:
            self._hover = -1
            self.update()
        QToolTip.hideText()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self._palette()
        self._paint_card(painter, pal)
        self._legend_rects = []
        self._pie_geom = None
        data = self._data
        if data is None or not data.slices or data.total <= 0:
            self._paint_empty(painter, pal)
            return

        w, h = float(self.width()), float(self.height())
        font_legend = self._font(-1)
        font_small = self._font(-3)
        font_value = self._font(0, bold=True)
        legend_metrics = QFontMetricsF(font_legend)
        slices = data.slices
        colors = self._colors()

        wide = w >= 430.0
        if wide:
            pie_area = QRectF(6.0, 12.0, w * 0.46, h - 24.0)
            legend_x = pie_area.right() + 4.0
            legend_top = 20.0
            legend_w = max(80.0, w - legend_x - 14.0)
        else:
            pie_size = min(w - 24.0, max(140.0, h - 150.0))
            pie_area = QRectF((w - pie_size) / 2.0, 8.0, pie_size, pie_size)
            legend_x = 18.0
            legend_top = pie_area.bottom() + 10.0
            legend_w = max(80.0, w - 36.0)
            font_legend = self._font(-2)
            legend_metrics = QFontMetricsF(font_legend)

        outer = min(pie_area.width(), pie_area.height()) / 2.0 - 6.0
        outer = max(24.0, outer)
        center = pie_area.center()
        inner = outer * 0.56
        self._pie_geom = (center, inner, outer)
        slice_rect = QRectF(center.x() - outer, center.y() - outer, outer * 2.0, outer * 2.0)

        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        start_angle = 90.0
        for index, datum in enumerate(slices):
            span = datum.count / data.total * 360.0
            color = colors[index % len(colors)] if colors else self._accent
            if datum.is_other:
                color = QColor(pal["sub"])
            hovered = index == self._hover
            if hovered:
                color = color.lighter(116)
            painter.setBrush(color)
            painter.drawPie(slice_rect, int(round(start_angle * 16.0)), int(round(-span * 16.0)))
            start_angle -= span
        painter.restore()

        # 环形中心：挖出与卡片同色的圆，再写总数
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(pal["panel"]))
        painter.drawEllipse(center, inner, inner)
        # 中心细圆环：一圈强调色，作为视觉锚点
        painter.setBrush(Qt.BrushStyle.NoBrush)
        ring_color = QColor(self._accent)
        ring_color.setAlpha(80)
        painter.setPen(QPen(ring_color, 1.2))
        painter.drawEllipse(center, inner - 1.0, inner - 1.0)
        painter.setPen(QColor(pal["text"]))
        painter.setFont(font_value if inner > 40 else self._font(-2, bold=True))
        value_rect = QRectF(center.x() - inner, center.y() - inner * 0.58, inner * 2.0, inner * 0.72)
        painter.drawText(value_rect, Qt.AlignmentFlag.AlignCenter, str(data.total))
        painter.setPen(QColor(pal["sub"]))
        painter.setFont(font_small)
        caption_rect = QRectF(center.x() - inner, center.y() + inner * 0.10, inner * 2.0, inner * 0.44)
        painter.drawText(caption_rect, Qt.AlignmentFlag.AlignCenter, self._elide(self._center_caption, inner * 1.7, font_small))
        painter.restore()

        # 图例：色块 + 名称 + 数量/占比；悬停时整行高亮，对应扇区也变亮
        row_h = max(22.0, legend_metrics.height() + 8.0)
        columns = 1 if wide else (2 if w >= 340.0 else 1)
        rows = math.ceil(len(slices) / columns)
        col_w = legend_w / columns
        for index, datum in enumerate(slices):
            col = index // rows if not wide else 0
            row = index if not wide else index
            x = legend_x + col * col_w
            y = legend_top + row * row_h
            row_rect = QRectF(x, y, col_w - 6.0, row_h - 2.0)
            if wide and y + row_h > h - 6.0:
                break
            self._legend_rects.append((row_rect, index))
            hovered = index == self._hover
            color = colors[index % len(colors)] if colors else self._accent
            if datum.is_other:
                color = QColor(pal["sub"])
            if hovered:
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                highlight = QColor(color)
                highlight.setAlpha(34)
                painter.setBrush(highlight)
                painter.drawRoundedRect(row_rect.adjusted(-2.0, 0.0, 0.0, 0.0), 6.0, 6.0)
                painter.restore()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color.lighter(112) if hovered else color)
            dot = 9.0
            painter.drawEllipse(QPointF(x + 10.0, y + row_h / 2.0 - 1.0), dot / 2.0 + 1.0, dot / 2.0 + 1.0)
            pct = datum.count / data.total * 100.0 if data.total else 0.0
            stats_text = f"{datum.count} · {pct:.1f}%"
            painter.setFont(font_small)
            stats_w = QFontMetricsF(font_small).horizontalAdvance(stats_text) + 4.0
            name_w = max(20.0, row_rect.width() - 26.0 - stats_w - 4.0)
            painter.setFont(font_legend)
            painter.setPen(QColor(pal["text"] if hovered else pal["text"]))
            painter.drawText(
                QRectF(x + 24.0, y, name_w, row_h - 2.0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self._elide(datum.label, name_w, font_legend),
            )
            painter.setFont(font_small)
            painter.setPen(QColor(pal["sub"] if not hovered else pal["text"]))
            painter.drawText(
                QRectF(x + 24.0 + name_w, y, stats_w, row_h - 2.0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                stats_text,
            )
        painter.end()

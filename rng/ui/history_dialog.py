"""历史记录窗口：卡片式列表、即时搜索、单条复制、删除 / 清空与撤销。

历史条目格式为 ``(时间戳, 文本, 数值列表)``，按时间从旧到新保存；
窗口内部从新到旧显示。删除或清空后通过 ``rows_changed`` 信号把最新列表交还给
主窗口，主窗口据此重建统计与「未出现加权」的记忆。
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_PAIR_TOKENS = {"+", "×", "x", "*"}


def normalise_row(row: object) -> tuple[str, str, list[object]]:
    """把各种历史条目规整成 ``(stamp, text, values)``。"""
    if isinstance(row, (list, tuple)):
        if len(row) >= 3 and isinstance(row[2], (list, tuple)):
            return str(row[0]), str(row[1]), list(row[2])
        if len(row) >= 2:
            return str(row[0]), str(row[1]), []
        if len(row) == 1:
            return "", str(row[0]), []
    return "", str(row), []


def row_tokens(text: str) -> list[str]:
    """把已经格式化好的结果文本拆成一个个数字 / 符号，用于卡片里的胶囊标签。"""
    return [token for token in re.split(r"\s+", text.strip()) if token]


class _HistoryRow(QFrame):
    """一条历史记录：序号 + 数字胶囊 + 最新标签 + 复制按钮。"""

    def __init__(
        self,
        ordinal: int,
        row: tuple[str, str, list[object]],
        latest: bool,
        tr,
        on_copy,
        on_delete,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("historyRow")
        self._row = row
        self._on_copy = on_copy
        self._on_delete = on_delete
        self.setToolTip(tr("history_hint"))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(8)

        stamp, text, _values = row
        index_label = QLabel(f"#{ordinal:03d}")
        index_label.setObjectName("historyIndex")
        index_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        index_label.setMinimumWidth(34)
        layout.addWidget(index_label)

        tokens = row_tokens(text)
        if not tokens:
            tokens = ["—"]
        for token in tokens:
            chip = QLabel(token)
            chip.setObjectName("historyPair" if token in _PAIR_TOKENS else "historyChip")
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if len(token) > 12:
                # 超长小数（例如任意精度有理数）缩小一点字号，避免把一行撑爆
                chip.setProperty("longValue", True)
            layout.addWidget(chip)

        if latest:
            tag = QLabel(tr("history_latest"))
            tag.setObjectName("historyTag")
            tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(tag)

        layout.addStretch(1)

        stamp_label = QLabel(stamp)
        stamp_label.setObjectName("historyStamp")
        stamp_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        layout.addWidget(stamp_label)

        copy_btn = QPushButton(tr("btn_copy"))
        copy_btn.setObjectName("smallButton")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(lambda: self._on_copy(self._row))
        layout.addWidget(copy_btn)
        delete_btn = QPushButton(tr("btn_delete"))
        delete_btn.setObjectName("smallButton")
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.clicked.connect(lambda: self._on_delete(self._row))
        layout.addWidget(delete_btn)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self._on_copy(self._row)
        super().mouseDoubleClickEvent(event)


class HistoryDialog(QDialog):
    """历史记录窗口。``rows`` 为 ``(stamp, text, values)`` 列表（旧 → 新）。"""

    rows_changed = Signal(list)

    def __init__(self, rows: list, tr, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tr = tr
        self._rows: list[tuple[str, str, list[object]]] = [normalise_row(row) for row in rows]
        self._undo: tuple[str, object, int | None] | None = None
        self.row_widgets: list[QWidget] = []

        self.setWindowTitle(self._tr("history_dialog_title"))
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumSize(600, 420)
        self.resize(860, 640)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(self._tr("history_dialog_title"))
        title.setObjectName("dialogTitle")
        self._summary = QLabel("")
        self._summary.setObjectName("status")
        titles.addWidget(title)
        titles.addWidget(self._summary)
        header.addLayout(titles, 1)

        self.undo_btn = QPushButton(self._tr("history_undo"))
        self.undo_btn.setObjectName("ghostButton")
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self.undo)
        self.clear_btn = QPushButton(self._tr("history_clear"))
        self.clear_btn.setObjectName("ghostButton")
        self.clear_btn.clicked.connect(self._confirm_clear)
        header.addWidget(self.undo_btn, 0, Qt.AlignmentFlag.AlignBottom)
        header.addWidget(self.clear_btn, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(header)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText(self._tr("history_search_placeholder"))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._render_rows)
        root.addWidget(self.search_input)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("historyContent")
        self._rows_layout = QVBoxLayout(container)
        self._rows_layout.setContentsMargins(0, 2, 6, 2)
        self._rows_layout.setSpacing(8)
        self._scroll.setWidget(container)
        root.addWidget(self._scroll, 1)

        footer = QHBoxLayout()
        self._toast = QLabel("")
        self._toast.setObjectName("status")
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(2400)
        self._toast_timer.timeout.connect(lambda: self._toast.setText(""))
        close_btn = QPushButton(self._tr("btn_close"))
        close_btn.setObjectName("primary")
        close_btn.setDefault(True)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(self._toast, 1)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        self._render_rows()

    # ------------------------------------------------------------ 数据与渲染

    def rows(self) -> list[tuple[str, str, list[object]]]:
        return list(self._rows)

    def _emit_rows(self) -> None:
        self.rows_changed.emit(list(self._rows))

    def _filtered(self) -> list[tuple[int, tuple[str, str, list[object]]]]:
        """返回 [(原始下标, 行)]，保持旧 → 新顺序；支持空格分隔的多个关键词（全部命中才显示）。"""
        query = self.search_input.text().strip().lower()
        terms = [term for term in query.split() if term]
        result: list[tuple[int, tuple[str, str, list[object]]]] = []
        for index, row in enumerate(self._rows):
            if terms:
                haystack = f"{row[0]} {row[1]}".lower()
                if not all(term in haystack for term in terms):
                    continue
            result.append((index, row))
        return result

    def _clear_row_widgets(self) -> None:
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.row_widgets = []

    def _show_empty(self, title: str, hint: str) -> None:
        self._rows_layout.addStretch(1)
        title_label = QLabel(title)
        title_label.setObjectName("emptyTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_label = QLabel(hint)
        hint_label.setObjectName("status")
        hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_label.setWordWrap(True)
        self._rows_layout.addWidget(title_label)
        self._rows_layout.addWidget(hint_label)
        self._rows_layout.addStretch(2)

    def _render_rows(self) -> None:
        self._clear_row_widgets()
        filtered = self._filtered()
        total = len(self._rows)
        has_query = bool(self.search_input.text().strip())
        if has_query:
            self._summary.setText(
                self._tr("history_filtered").format(shown=len(filtered), total=total)
            )
        else:
            self._summary.setText(self._tr("history_count").format(count=total))
        self.clear_btn.setEnabled(total > 0)

        if total == 0:
            self._show_empty(self._tr("history_empty"), self._tr("history_hint"))
        elif not filtered:
            self._show_empty(self._tr("history_no_match"), self._tr("history_no_match_hint"))
        else:
            newest_index = total - 1
            for original_index, row in reversed(filtered):
                widget = _HistoryRow(
                    original_index + 1,
                    row,
                    original_index == newest_index and not has_query,
                    self._tr,
                    self._copy_row,
                    self.delete_row,
                )
                self.row_widgets.append(widget)
                self._rows_layout.addWidget(widget)
            self._rows_layout.addStretch(1)

    # ------------------------------------------------------------ 操作

    def _copy_row(self, row: tuple[str, str, list[object]]) -> None:
        QApplication.clipboard().setText(row[1])
        self._toast.setText(f"{self._tr('history_copied')} · {row[0]}")
        self._toast_timer.start()

    def _sync_undo_button(self) -> None:
        if self._undo is None:
            self.undo_btn.setText(self._tr("history_undo"))
            self.undo_btn.setEnabled(False)
            return
        kind = self._undo[0]
        self.undo_btn.setText(
            self._tr("history_undo_clear") if kind == "clear" else self._tr("history_undo")
        )
        self.undo_btn.setEnabled(True)

    def delete_row(self, row: tuple[str, str, list[object]]) -> bool:
        """删除一行（按对象身份或完全相等的值定位），并记录撤销信息。"""
        try:
            index = self._rows.index(row)
        except ValueError:
            return False
        removed = self._rows.pop(index)
        self._undo = ("delete", removed, index)
        self._sync_undo_button()
        self._emit_rows()
        self._render_rows()
        return True

    def delete_index(self, original_index: int) -> bool:
        """按原始下标删除一行（供界面按钮与测试使用）。"""
        if not (0 <= original_index < len(self._rows)):
            return False
        return self.delete_row(self._rows[original_index])

    def clear_all(self) -> bool:
        if not self._rows:
            return False
        backup = list(self._rows)
        self._rows = []
        self._undo = ("clear", backup, None)
        self._sync_undo_button()
        self._emit_rows()
        self._render_rows()
        return True

    def _confirm_clear(self) -> None:
        if not self._rows:
            return
        answer = QMessageBox.question(
            self,
            self._tr("history_clear_title"),
            self._tr("history_clear_text").format(count=len(self._rows)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.clear_all()

    def undo(self) -> bool:
        if self._undo is None:
            return False
        kind, payload, index = self._undo
        if kind == "clear":
            self._rows = list(payload)  # type: ignore[arg-type]
        else:
            insert_at = len(self._rows) if index is None else max(0, min(int(index), len(self._rows)))
            self._rows.insert(insert_at, payload)  # type: ignore[arg-type]
        self._undo = None
        self._sync_undo_button()
        self._emit_rows()
        self._render_rows()
        return True

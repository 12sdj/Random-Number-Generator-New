"""辅助工具窗口：时钟、画布、性能监视器。"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QColorDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rng.i18n import Translator


class ClockWindow(QWidget):
    """时钟：显示时分秒，点击在「时间 / 日期」间切换。"""

    def __init__(self, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.t = t
        self._show_date = False
        self.setWindowTitle(t.tr("clock_title"))
        self.resize(320, 140)

        layout = QVBoxLayout(self)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setObjectName("number")
        layout.addWidget(self.label)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    def _refresh(self) -> None:
        now = datetime.now()
        text = now.strftime("%Y-%m-%d") if self._show_date else now.strftime("%H:%M:%S")
        self.label.setText(text)
        font = self.label.font()
        font.setPixelSize(56)
        self.label.setFont(font)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        self._show_date = not self._show_date
        self._refresh()


class _CanvasSurface(QWidget):
    """可绘制表面：自管理笔画、画笔颜色与鼠标事件，坐标相对自身。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(400, 260)
        self.color = QColor("#4f8cff")
        self._strokes: list[tuple[QColor, list[QPoint]]] = []
        self._current: tuple[QColor, list[QPoint]] | None = None

    def clear(self) -> None:
        self._strokes.clear()
        self._current = None
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._current = (self.color, [event.position().toPoint()])
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._current is not None:
            self._current[1].append(event.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._current is not None:
            self._strokes.append(self._current)
            self._current = None
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#10131d"))
        pen = QPen()
        pen.setWidth(6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        for color, points in self._strokes:
            self._draw_stroke(painter, pen, color, points)
        if self._current is not None:
            self._draw_stroke(painter, pen, self._current[0], self._current[1])

    @staticmethod
    def _draw_stroke(painter: QPainter, pen: QPen, color: QColor, points: list[QPoint]) -> None:
        pen.setColor(color)
        painter.setPen(pen)
        for i in range(1, len(points)):
            painter.drawLine(points[i - 1], points[i])


class CanvasWindow(QWidget):
    """画布窗口：颜色选择 + 清空按钮 + 可绘制表面。"""

    def __init__(self, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.t = t
        self.setWindowTitle(t.tr("canvas_title"))
        self.resize(560, 400)

        self.surface = _CanvasSurface(self)

        bar = QHBoxLayout()
        color_btn = QPushButton(t.tr("canvas_color"))
        color_btn.clicked.connect(self._pick_color)
        bar.addWidget(color_btn)
        clear_btn = QPushButton(t.tr("canvas_clear"))
        clear_btn.clicked.connect(self.surface.clear)
        bar.addWidget(clear_btn)
        bar.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.surface, 1)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(self.surface.color, self, self.t.tr("canvas_color"))
        if color.isValid():
            self.surface.color = color


class PerfWindow(QWidget):
    """性能监视器：CPU / 内存 / 磁盘使用率，每秒刷新（依赖 psutil）。"""

    def __init__(self, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.t = t
        self.setWindowTitle(t.tr("perf_title"))
        self.resize(360, 260)

        layout = QVBoxLayout(self)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.label)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    def _refresh(self) -> None:
        try:
            import psutil
        except ImportError:
            self.label.setText(self.t.tr("perf_unavailable"))
            self._timer.stop()
            return

        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        cores = psutil.cpu_count(logical=True) or 0
        freq = psutil.cpu_freq()

        freq_text = f"{freq.current / 1000:.2f} GHz" if freq and freq.current else "N/A"
        lines = [
            f"<b>{self.t.tr('perf_cpu')}</b>: {cpu:.1f}%",
            f"<b>{self.t.tr('perf_mem')}</b>: {mem.percent:.1f}%  ({mem.used / 2**30:.1f}/{mem.total / 2**30:.1f} GB)",
            f"<b>{self.t.tr('perf_disk')}</b>: {disk.percent:.1f}%",
            f"<b>{self.t.tr('perf_cores')}</b>: {cores}",
            f"<b>{self.t.tr('perf_freq')}</b>: {freq_text}",
        ]
        self.label.setText("<br>".join(lines))

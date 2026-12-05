"""3D 风格抛硬币与掷骰子窗口（软件绘制，点击模型触发动画）。

硬币按绕水平轴翻转做投影，骰子按等轴测投影绘制立方体与点数。
动画全部由 QTimer 逐帧驱动，不阻塞主线程。
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from rng.i18n import Translator

FLIP_MS = 1100
ROLL_MS = 1300
FRAME_MS = 16

# 骰子点数在正方形面上的相对坐标（u, v），取值 0..1
PIP_LAYOUTS: dict[int, list[tuple[float, float]]] = {
    1: [(0.5, 0.5)],
    2: [(0.28, 0.28), (0.72, 0.72)],
    3: [(0.28, 0.28), (0.5, 0.5), (0.72, 0.72)],
    4: [(0.28, 0.28), (0.72, 0.28), (0.28, 0.72), (0.72, 0.72)],
    5: [(0.28, 0.28), (0.72, 0.28), (0.5, 0.5), (0.28, 0.72), (0.72, 0.72)],
    6: [(0.28, 0.28), (0.72, 0.28), (0.28, 0.5), (0.72, 0.5), (0.28, 0.72), (0.72, 0.72)],
}


def _lerp(a: QPointF, b: QPointF, t: float) -> QPointF:
    return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)


class _AnimatedView(QWidget):
    """带逐帧动画的视图基类；子类在 _advance 里更新状态。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 320)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_frame)
        self._busy = False
        self._frame = 0
        self._frames = 1

    def _start(self, duration_ms: int) -> None:
        self._frame = 0
        self._frames = max(1, int(duration_ms / FRAME_MS))
        self._busy = True
        self._timer.start(FRAME_MS)

    def _on_frame(self) -> None:
        self._frame += 1
        progress = min(1.0, self._frame / self._frames)
        self._advance(progress)
        self.update()
        if self._frame >= self._frames:
            self._stop_animation()

    def _advance(self, progress: float) -> None:
        raise NotImplementedError

    def _stop_animation(self) -> None:
        self._timer.stop()
        self._busy = False


class CoinView(_AnimatedView):
    """会翻转的硬币；点击抛投。"""

    result_changed = Signal(str)  # "heads" / "tails"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._angle = 0.0
        self._start_angle = 0.0
        self._target_angle = 0.0
        self._result = "heads"

    def flip(self) -> None:
        """开始一次抛硬币（约 4 圈后停到正面或反面）。"""
        if self._busy:
            return
        self._result = random.choice(("heads", "tails"))
        phase = 0.0 if self._result == "heads" else math.pi
        current = self._angle % (2 * math.pi)
        delta = (phase - current) % (2 * math.pi)
        if delta < 0.05:
            delta += 2 * math.pi
        self._start_angle = self._angle
        self._target_angle = self._start_angle + 2 * math.pi * 4 + delta
        self._start(FLIP_MS)

    def _advance(self, progress: float) -> None:
        eased = 1.0 - (1.0 - progress) ** 3  # 先快后慢，像硬币减速停住
        self._angle = self._start_angle + (self._target_angle - self._start_angle) * eased

    def _stop_animation(self) -> None:
        super()._stop_animation()
        self._angle = self._target_angle % (2 * math.pi)
        self.result_changed.emit(self._result)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if event.button() == Qt.MouseButton.LeftButton:
            self.flip()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        cx, cy = width / 2.0, height / 2.0
        radius = min(width, height) * 0.33

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 55))
        painter.drawEllipse(QRectF(cx - radius, cy + radius * 0.92, radius * 2, radius * 0.26))

        cos_t = math.cos(self._angle)
        squash = abs(cos_t)
        heads = cos_t >= 0

        if squash < 0.06:  # 侧视：只剩一条边
            pen = QPen(QColor("#a8842f"))
            pen.setWidthF(max(2.0, radius * 0.07))
            painter.setPen(pen)
            painter.drawLine(QPointF(cx - radius, cy), QPointF(cx + radius, cy))
            return

        face = QRectF(cx - radius, cy - radius * squash, radius * 2, radius * 2 * squash)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#8a6316"))
        painter.drawEllipse(face.translated(0, radius * 0.12 * (1 - squash) + 3))

        gradient = QRadialGradient(
            cx - radius * 0.35, cy - radius * squash * 0.4, radius * 1.5
        )
        gradient.setColorAt(0.0, QColor("#fff3c8"))
        gradient.setColorAt(0.55, QColor("#e9c25f"))
        gradient.setColorAt(1.0, QColor("#b8891f"))
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(face)

        painter.setPen(QPen(QColor(255, 255, 255, 110), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(face.adjusted(3, 3, -3, -3))

        if squash > 0.18:  # 面接近侧立时不画字，避免文字被压成一条
            painter.save()
            painter.translate(cx, cy)
            painter.scale(1.0, squash)
            font = QFont()
            font.setPixelSize(int(radius * 1.1))
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("#7a5a12"))
            text = "正" if heads else "反"
            painter.drawText(
                QRectF(-radius, -radius, radius * 2, radius * 2),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )
            painter.restore()


class DiceView(_AnimatedView):
    """等轴测立方体骰子；点击掷骰。"""

    result_changed = Signal(int)  # 1-6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._faces: tuple[int, int, int] = (1, 2, 3)
        self._result = 1
        self._bounce = 0.0
        self._wobble = 0.0

    def roll(self) -> None:
        """开始一次掷骰。"""
        if self._busy:
            return
        self._result = random.randint(1, 6)
        self._start(ROLL_MS)

    def _advance(self, progress: float) -> None:
        decay = (1.0 - progress) ** 1.5
        self._bounce = -abs(math.sin(progress * math.pi * 3)) * decay * 70
        self._wobble = math.sin(progress * math.pi * 8) * decay * 14
        if progress < 0.82:
            self._faces = tuple(random.randint(1, 6) for _ in range(3))
        else:
            self._faces = self._final_faces()

    def _final_faces(self) -> tuple[int, int, int]:
        """落地时顶面为结果，另外两面取与结果不同的两个点数。"""
        result = self._result
        others = random.sample([v for v in range(1, 7) if v != result], 2)
        return (result, others[0], others[1])

    def _stop_animation(self) -> None:
        super()._stop_animation()
        self._faces = self._final_faces()
        self._bounce = 0.0
        self._wobble = 0.0
        self.result_changed.emit(self._result)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if event.button() == Qt.MouseButton.LeftButton:
            self.roll()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0 - 10
        size = min(self.width(), self.height()) * 0.45

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 50))
        painter.drawEllipse(QRectF(cx - size * 0.8, cy + size * 0.95, size * 1.6, size * 0.3))

        painter.save()
        painter.translate(cx, cy + self._bounce)
        painter.rotate(self._wobble)
        self._draw_cube(painter, size)
        painter.restore()

    def _draw_cube(self, painter: QPainter, size: float) -> None:
        """画等轴测立方体：顶点来自 3D 投影，可见 +y/+x/+z 三个面。"""
        s = size / 2.0

        def project(x: float, y: float, z: float) -> QPointF:
            # 标准等轴测：水平 (x-z)，垂直 (x+z)/2 - y（y 朝上）
            return QPointF((x - z) * 0.8660254, (x + z) * 0.5 - y)

        faces: list[tuple[list[QPointF], QColor, int]] = [
            (
                [project(s, s, s), project(-s, s, s), project(-s, s, -s), project(s, s, -s)],
                QColor("#f7f3e8"),
                self._faces[0],
            ),
            (
                [project(s, s, s), project(s, -s, s), project(s, -s, -s), project(s, s, -s)],
                QColor("#e2dbc9"),
                self._faces[1],
            ),
            (
                [project(s, s, s), project(s, -s, s), project(-s, -s, s), project(-s, s, s)],
                QColor("#cbc3ae"),
                self._faces[2],
            ),
        ]

        radius = size * 0.052
        for corners, color, value in faces:
            painter.setPen(QPen(QColor(90, 80, 60, 90), 1.2))
            painter.setBrush(color)
            painter.drawPolygon(QPolygonF(corners))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#2b2620"))
            for u, v in PIP_LAYOUTS.get(value, []):
                top = _lerp(corners[0], corners[1], u)
                bottom = _lerp(corners[3], corners[2], u)
                painter.drawEllipse(_lerp(top, bottom, v), radius, radius)


class CoinWindow(QWidget):
    """独立的抛硬币窗口：点击硬币抛投。"""

    def __init__(self, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.t = t
        self.setWindowTitle(t.tr("coin_window_title"))
        self.resize(380, 470)

        self.view = CoinView(self)
        self.label = QLabel("—")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("font-size: 30px; font-weight: 700;")
        hint = QLabel(t.tr("coin_click_hint"))
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setObjectName("status")

        layout = QVBoxLayout(self)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.label)
        layout.addWidget(hint)

        self.view.result_changed.connect(self._on_result)

    def _on_result(self, face: str) -> None:
        key = "coin_heads" if face == "heads" else "coin_tails"
        self.label.setText(self.t.tr(key))


class DiceWindow(QWidget):
    """独立的掷骰子窗口：点击骰子掷出。"""

    def __init__(self, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.t = t
        self.setWindowTitle(t.tr("dice_window_title"))
        self.resize(380, 490)

        self.view = DiceView(self)
        self.label = QLabel("—")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("font-size: 30px; font-weight: 700;")
        hint = QLabel(t.tr("dice_click_hint"))
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setObjectName("status")

        layout = QVBoxLayout(self)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.label)
        layout.addWidget(hint)

        self.view.result_changed.connect(self._on_result)

    def _on_result(self, value: int) -> None:
        self.label.setText(self.t.tr("dice_value").format(n=value))

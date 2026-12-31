"""光效动画引擎：彩色光晕、极光与光点、颜色流动、底栏泛光与按钮触发的整窗白色柔光，强度四档可调。

设计要点：
- 纯 QPainter 绘制，不依赖 OpenGL 或额外第三方库；
- 只在「正在滚动」或「特效尚未播完」时运行 16ms 定时器，静止后自动停止，不空转 CPU；
- 粒子和颜色抖动使用独立的 random.Random，不消耗 RandomEngine 的随机源，不影响取数结果；
- 强度 0（关闭）时不绘制任何特效，数字回到单色强调色，行为与旧版一致。
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from rng import theme

FX_OFF = 0
FX_SUBTLE = 1
FX_STANDARD = 2
FX_FANCY = 3
FX_MIN = FX_OFF
FX_MAX = FX_FANCY
FX_DEFAULT = FX_STANDARD

FRAME_MS = 16
FALLBACK_ACCENT = "#4f8cff"


def normalize_fx_level(value: object, default: int = FX_DEFAULT) -> int:
    """把配置里的任意值规整成 0-3 的合法档位；非法值回退到 default。"""
    if isinstance(value, bool):
        return default
    try:
        level = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(FX_MIN, min(FX_MAX, level))


def _parse_color(value: object, fallback: str = FALLBACK_ACCENT) -> QColor:
    color = QColor(str(value)) if value is not None else QColor()
    if not color.isValid():
        color = QColor(fallback)
    return color


# --------------------------------------------------------------------- 颜色工具


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if value < lo else hi if value > hi else value


def _smooth(value: float) -> float:
    value = _clamp(value)
    return value * value * (3.0 - 2.0 * value)


def _ease_out_cubic(value: float) -> float:
    value = _clamp(value)
    inv = 1.0 - value
    return 1.0 - inv * inv * inv


def blend(c1: QColor, c2: QColor, t: float) -> QColor:
    """按 t 在两色之间线性插值（含 alpha）。"""
    t = _clamp(t)
    return QColor(
        round(c1.red() + (c2.red() - c1.red()) * t),
        round(c1.green() + (c2.green() - c1.green()) * t),
        round(c1.blue() + (c2.blue() - c1.blue()) * t),
        round(c1.alpha() + (c2.alpha() - c1.alpha()) * t),
    )


def with_alpha(color: QColor, alpha: float) -> QColor:
    out = QColor(color)
    out.setAlpha(int(round(_clamp(alpha) * 255)))
    return out


def lighten(color: QColor, amount: float) -> QColor:
    return blend(color, QColor(255, 255, 255, color.alpha()), amount)


def rotate_hue(color: QColor, degrees: float) -> QColor:
    """保持饱和度 / 明度，只旋转色相。"""
    h, s, v, a = color.getHsv()
    if h < 0:
        h = 210
    return QColor.fromHsv(int(h + degrees) % 360, s, v, a)


# --------------------------------------------------------------------- 档位参数


@dataclass(frozen=True)
class FxParams:
    burst: int            # 开始迸发的光点数量
    stop_burst: int       # 停止迸发的光点数量
    white_light: float    # 彩色极光柔光团（bloom）的强度 0-1；整窗白光由 ButtonLightOverlay 单独绘制
    button_glow: float    # 底部按钮光晕强度 0-1
    hue_swing: float      # 滚动时色相摆动幅度（度）
    gradient_hue: float   # 单个数字内部渐变跨度（度）
    hue_speed: float      # 颜色流动速度（弧度/秒）
    glow: float           # 数字光晕强度 0-1
    aura: float           # 环境光 / 边框发光强度 0-1
    embers: float         # 滚动时每秒飘出的光点数
    twinkles: float       # 滚动时每秒闪烁的星光数
    pop: float            # 停止定格时数字放大比例


FX_PRESETS: dict[int, FxParams] = {
    FX_OFF: FxParams(
        burst=0, stop_burst=0, white_light=0.0, button_glow=0.0,
        hue_swing=0.0, gradient_hue=0.0, hue_speed=0.0,
        glow=0.0, aura=0.0, embers=0.0, twinkles=0.0, pop=0.0,
    ),
    FX_SUBTLE: FxParams(
        burst=6, stop_burst=4, white_light=0.45, button_glow=0.40,
        hue_swing=10.0, gradient_hue=12.0, hue_speed=1.3,
        glow=0.30, aura=0.50, embers=0.0, twinkles=0.0, pop=0.045,
    ),
    FX_STANDARD: FxParams(
        burst=20, stop_burst=12, white_light=0.70, button_glow=0.70,
        hue_swing=20.0, gradient_hue=24.0, hue_speed=1.7,
        glow=0.55, aura=0.80, embers=7.0, twinkles=2.0, pop=0.07,
    ),
    FX_FANCY: FxParams(
        burst=48, stop_burst=22, white_light=0.95, button_glow=1.0,
        hue_swing=42.0, gradient_hue=30.0, hue_speed=2.3,
        glow=0.85, aura=1.00, embers=20.0, twinkles=6.0, pop=0.11,
    ),
}


@dataclass(frozen=True)
class WhiteSweepParams:
    """点击按钮后白色柔光的传播参数。"""

    duration: float   # 一次柔光从出现到完全散去所需秒数
    peak: float       # 深色主题下的峰值不透明度 0-1
    radius: float     # 光池最终半径 = 窗口长边 × radius
    travel: float     # 光池中心向窗口上方移动的比例 0-1


# 白色光晕只由按钮触发的柔光扫过构成：慢速升起、缓慢散去，不做同心圆、
# 不做频闪。四档只改变持续时间、覆盖范围与峰值亮度。
WHITE_SWEEP_PRESETS: dict[int, WhiteSweepParams] = {
    FX_OFF: WhiteSweepParams(0.0, 0.0, 0.0, 0.0),
    FX_SUBTLE: WhiteSweepParams(1.35, 0.20, 0.98, 0.58),
    FX_STANDARD: WhiteSweepParams(1.85, 0.34, 1.14, 0.76),
    FX_FANCY: WhiteSweepParams(2.40, 0.46, 1.30, 0.90),
}


@dataclass
class _Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: QColor
    kind: str
    rotation: float = 0.0
    spin: float = 0.0
    gravity: float = 0.0
    drag: float = 0.0
    sway: float = 0.0
    sway_phase: float = 0.0
    aspect: float = 1.0


# --------------------------------------------------------------------- 数字标签


class FxNumberLabel(QLabel):
    """自绘数字标签：支持流动渐变、柔光晕和定格缩放脉冲。

    文字始终由本类绘制（不走 QLabel 默认绘制），这样渐变、光晕和缩放可以在
    不触发样式表重算的前提下逐帧变化；停止动画后颜色会平滑回到强调色。
    """

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._fx_c1 = QColor(FALLBACK_ACCENT)
        self._fx_c2 = QColor(FALLBACK_ACCENT)
        self._fx_glow = 0.0
        self._fx_scale = 1.0
        self._glow_key: tuple | None = None
        self._glow_pix: QPixmap | None = None

    def set_fx_visual(self, c1: QColor, c2: QColor, glow: float = 0.0, scale: float = 1.0) -> None:
        """由 FxStage 调用；参数没变化时不触发重绘。"""
        c1 = QColor(c1)
        c2 = QColor(c2)
        if (
            c1.rgba() == self._fx_c1.rgba()
            and c2.rgba() == self._fx_c2.rgba()
            and abs(glow - self._fx_glow) < 1e-5
            and abs(scale - self._fx_scale) < 1e-4
        ):
            return
        self._fx_c1 = c1
        self._fx_c2 = c2
        self._fx_glow = float(glow)
        self._fx_scale = float(scale)
        self.update()

    # -- 光晕缓存：把文字渲染到 1/5 分辨率的小图，再平滑放大得到模糊光晕
    def _glow_pixmap(self, text: str, font: QFont, rect: QRectF, align) -> QPixmap | None:
        w, h = int(rect.width()), int(rect.height())
        if w < 2 or h < 2:
            return None
        color = lighten(self._fx_c1, 0.12)
        px = font.pixelSize()
        if px <= 0:
            px = max(1, round(font.pointSizeF() * self.logicalDpiY() / 72.0))
        key = (text, font.key(), px, w, h, color.rgba(), str(align))
        if key == self._glow_key and self._glow_pix is not None:
            return self._glow_pix

        ds = 5
        sw, sh = max(1, w // ds), max(1, h // ds)
        pix = QPixmap(sw, sh)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        try:
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            small = QFont(font)
            small.setPixelSize(max(3, round(px / ds)))
            p.setFont(small)
            p.setPen(color)
            p.drawText(QRectF(0.0, 0.0, float(sw), float(sh)), align, text)
        finally:
            p.end()
        self._glow_key = key
        self._glow_pix = pix
        return pix

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        text = self.text()
        if not text:
            return
        rect = QRectF(self.rect())
        font = QFont(self.font())
        painter.setFont(font)
        align = self.alignment() or Qt.AlignmentFlag.AlignCenter

        scale = self._fx_scale
        if abs(scale - 1.0) > 1e-4:
            center = rect.center()
            painter.translate(center)
            painter.scale(scale, scale)
            painter.translate(-center)

        glow = _clamp(self._fx_glow)
        if glow > 0.02:
            pix = self._glow_pixmap(text, font, rect, align)
            if pix is not None:
                painter.setOpacity(_clamp(0.25 + 0.55 * glow))
                painter.drawPixmap(self.rect(), pix)
                painter.setOpacity(1.0)

        c1, c2 = self._fx_c1, self._fx_c2
        if c1.rgba() == c2.rgba():
            painter.setPen(c1)
            painter.drawText(rect, align, text)
            return

        metrics = QFontMetricsF(font)
        text_w = metrics.horizontalAdvance(text)
        text_h = metrics.height()
        center = rect.center()
        left = center.x() - text_w * 0.5
        right = center.x() + text_w * 0.5
        top = center.y() - text_h * 0.4
        bottom = center.y() + text_h * 0.4
        gradient = QLinearGradient(left, bottom, right, top)
        gradient.setColorAt(0.0, lighten(c1, 0.22))
        gradient.setColorAt(0.42, c1)
        gradient.setColorAt(1.0, c2)
        painter.setPen(QPen(QBrush(gradient), 1.0))
        painter.drawText(rect, align, text)


# --------------------------------------------------------------------- 舞台


class FxStage(QWidget):
    """数字显示舞台：承载子控件（数字标签），并在底层绘制全部光效。

    用法：
        stage = FxStage(level=2, accent="#4f8cff", theme_name="dark")
        layout = QGridLayout(stage)
        ...
        stage.set_labels(number_labels, pair_label)
        stage.start_effects()   # 开始滚动
        stage.stop_effects()    # 停止定格
    """

    def __init__(
        self,
        level: int = FX_DEFAULT,
        accent: str = FALLBACK_ACCENT,
        theme_name: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._level = normalize_fx_level(level)
        self._accent = _parse_color(accent)
        self._theme_name = theme_name if theme_name in theme.THEMES else "dark"
        self._palette = theme.palette(self._theme_name)
        self._sub = QColor(self._palette["sub"])
        self._params = FX_PRESETS[self._level]

        self._labels: list[FxNumberLabel] = []
        self._pair: FxNumberLabel | None = None
        self._companions: list[QWidget] = []
        self._running = False
        self._roll_mix = 0.0
        self._now = 0.0
        self._rng = random.Random()

        self._sparks: list[_Particle] = []
        self._pop_t0: float | None = None
        self._pop_amount = 0.0
        self._pop_dur = 0.42
        self._ember_acc = 0.0
        self._twinkle_acc = 0.0
        self._last_wall = 0.0

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._on_frame)

        self._apply_label_visuals()

    # ------------------------------------------------------------ 状态属性

    @property
    def level(self) -> int:
        return self._level

    @property
    def running(self) -> bool:
        return self._running

    @property
    def roll_mix(self) -> float:
        return self._roll_mix

    @property
    def particle_count(self) -> int:
        return len(self._sparks)

    @property
    def fx_clock(self) -> float:
        return self._now

    @property
    def accent(self) -> QColor:
        return QColor(self._accent)

    @property
    def theme_name(self) -> str:
        return self._theme_name

    def is_animating(self) -> bool:
        """是否仍有需要逐帧推进的特效或滚动动画。"""
        return self._has_work()

    def companion_glow(self) -> dict[str, object]:
        """给底部按钮条等「伴随控件」的当前光晕快照（无光效时 strength=0）。"""
        if self._level <= FX_OFF:
            return {"strength": 0.0}
        energy = max(
            self._roll_mix,
            self._pop_env() * 0.75,
        )
        strength = _clamp(energy * self._params.button_glow)
        return {
            "strength": strength,
            "energy": _clamp(energy),
            "level": self._level,
            "phase": self._now,
            "accent": QColor(self._accent),
            "sub": QColor(self._sub),
            "theme": self._theme_name,
            "white": self._params.white_light,
        }

    def add_companion(self, widget: QWidget) -> None:
        """登记需要随特效同步重绘的控件（例如底部按钮条）。"""
        if widget not in self._companions:
            self._companions.append(widget)
        widget.update()

    def _notify_companions(self) -> None:
        for widget in list(self._companions):
            widget.update()

    # ------------------------------------------------------------ 外部接口

    def set_style(self, level: object, accent: object, theme_name: object) -> None:
        """应用新的档位 / 强调色 / 主题；可在任意时刻调用（包括滚动中）。"""
        new_level = normalize_fx_level(level)
        new_theme = str(theme_name) if str(theme_name) in theme.THEMES else "dark"
        new_accent = _parse_color(accent)
        self._level = new_level
        self._params = FX_PRESETS[new_level]
        self._theme_name = new_theme
        self._palette = theme.palette(new_theme)
        self._sub = QColor(self._palette["sub"])
        self._accent = new_accent
        if new_level == FX_OFF:
            self._clear_transients()
            self._roll_mix = 0.0
            self.timer.stop()
            self._last_wall = 0.0
        elif self._running:
            self._ensure_timer()
        self._apply_label_visuals(force=True)
        self.update()
        self._notify_companions()

    def set_labels(self, labels: list[FxNumberLabel], pair: FxNumberLabel | None = None) -> None:
        self._labels = list(labels)
        self._pair = pair
        self._apply_label_visuals(force=True)

    def start_effects(self) -> None:
        """开始滚动：播放彩色光点迸发，并进入光晕与颜色流动状态。

        白色柔光不在这里生成：它由主窗口的按钮光波覆盖层在点击按钮时绘制。
        彩色同心圆水波已移除，只保留柔和的极光、光晕、光点与边框微光。
        """
        self._running = True
        prm = self._params
        if self._level <= FX_OFF:
            self._roll_mix = 0.0
            self._clear_transients()
            self.timer.stop()
            self._apply_label_visuals(force=True)
            self.update()
            self._notify_companions()
            return
        now = self._now
        self._sparks.clear()
        self._pop_t0 = None

        self._spawn_burst(prm.burst, speed=(0.55, 1.45), life=(0.45, 1.10))

        self._ensure_timer()
        self._apply_label_visuals(force=True)
        self.update()
        self._notify_companions()

    def stop_effects(self) -> None:
        """停止滚动：数字回弹脉冲与收束光点，随后平滑回到单色强调色。"""
        was_running = self._running
        self._running = False
        prm = self._params
        if self._level <= FX_OFF:
            self._roll_mix = 0.0
            self._clear_transients()
            self.timer.stop()
            self._last_wall = 0.0
            self._apply_label_visuals(force=True)
            self.update()
            self._notify_companions()
            return
        if not was_running:
            return
        now = self._now
        self._pop_t0 = now
        self._pop_amount = prm.pop

        self._spawn_burst(prm.stop_burst, speed=(0.35, 1.00), life=(0.40, 0.95))

        self._ensure_timer()
        self._apply_label_visuals(force=True)
        self.update()
        self._notify_companions()

    def stop_animation(self) -> None:
        """立即取消全部特效并停止定时器（关闭预览、销毁窗口时调用）。"""
        self._running = False
        self._clear_transients()
        self._roll_mix = 0.0
        self.timer.stop()
        self._last_wall = 0.0
        self._apply_label_visuals(force=True)
        self.update()
        self._notify_companions()

    # ------------------------------------------------------------ 帧推进

    def advance(self, dt: float) -> None:
        """推进 dt 秒（由定时器调用，也便于测试用固定步长驱动）。"""
        if dt <= 0.0:
            return
        dt = min(dt, 0.1)
        self._now += dt
        prm = self._params

        target = 1.0 if (self._running and self._level > FX_OFF) else 0.0
        tau = 0.085 if target > self._roll_mix else 0.12
        self._roll_mix += (target - self._roll_mix) * (1.0 - math.exp(-dt / tau))
        if self._level <= FX_OFF:
            self._roll_mix = 0.0

        alive: list[_Particle] = []
        for part in self._sparks:
            part.life -= dt
            if part.life <= 0.0:
                continue
            if part.kind == "ember":
                part.sway_phase += dt * 2.2
                part.x += (part.vx + math.sin(part.sway_phase) * part.sway) * dt
                part.y += part.vy * dt
            elif part.kind != "star":
                damp = math.exp(-part.drag * dt)
                part.vx *= damp
                part.vy = part.vy * damp + part.gravity * dt
                part.x += part.vx * dt
                part.y += part.vy * dt
                part.rotation += part.spin * dt
            alive.append(part)
        self._sparks = alive

        if self._running and self._level > FX_OFF:
            self._ember_acc += prm.embers * dt
            while self._ember_acc >= 1.0:
                self._ember_acc -= 1.0
                self._spawn_ember()
            self._twinkle_acc += prm.twinkles * dt
            while self._twinkle_acc >= 1.0:
                self._twinkle_acc -= 1.0
                self._spawn_twinkle()

        if self._pop_t0 is not None and self._now - self._pop_t0 >= self._pop_dur:
            self._pop_t0 = None

        self._apply_label_visuals()
        self.update()
        self._notify_companions()
        if not self._has_work():
            self._settle()

    def _on_frame(self) -> None:
        now = time.perf_counter()
        dt = now - self._last_wall if self._last_wall else FRAME_MS / 1000.0
        self._last_wall = now
        self.advance(min(max(dt, 0.001), 0.05))

    def _ensure_timer(self) -> None:
        if not self._has_work():
            return
        if not self.timer.isActive():
            self._last_wall = time.perf_counter()
            self.timer.start()

    def _has_work(self) -> bool:
        if self._running and self._level > FX_OFF:
            return True
        if self._level <= FX_OFF:
            return False
        if self._roll_mix > 0.004:
            return True
        if self._sparks:
            return True
        if self._pop_t0 is not None:
            return True
        return False

    def _settle(self) -> None:
        self._roll_mix = 0.0
        self.timer.stop()
        self._last_wall = 0.0
        self._apply_label_visuals(force=True)
        self.update()
        self._notify_companions()

    def _clear_transients(self) -> None:
        self._sparks.clear()
        self._pop_t0 = None
        self._pop_amount = 0.0
        self._ember_acc = 0.0
        self._twinkle_acc = 0.0

    # ------------------------------------------------------------ 颜色计算

    def _pop_state(self) -> tuple[float, float]:
        """返回 (缩放, 附加光晕)。"""
        if self._pop_t0 is None or self._pop_amount <= 0.0:
            return 1.0, 0.0
        e = (self._now - self._pop_t0) / self._pop_dur
        if e < 0.0 or e >= 1.0:
            return 1.0, 0.0
        remaining = 1.0 - e
        return 1.0 + self._pop_amount * remaining ** 3, remaining * remaining

    def _visual_for(self, index: int, is_pair: bool) -> tuple[QColor, QColor, float, float]:
        prm = self._params
        pop_scale, pop_glow = self._pop_state()
        mix = self._roll_mix
        accent = self._accent
        if self._level <= FX_OFF or mix <= 0.002:
            if is_pair:
                return QColor(self._sub), QColor(self._sub), 0.0, pop_scale
            return QColor(accent), QColor(accent), pop_glow * prm.glow, pop_scale

        t = self._now
        h, s, v, _a = accent.getHsv()
        if h < 0:
            h = 210
        # 低饱和度的强调色（灰 / 白 / 黑）在滚动时补一点饱和度，避免渐变不可见
        sat = s if s >= 90 else int(s + (90 - s) * 0.65 * mix)
        phase = index * 0.85
        speed = prm.hue_speed
        swing = prm.hue_swing
        grad = prm.gradient_hue
        light = self._theme_name == "light"
        if light:
            # 浅色背景上收窄色相摆动，避免数字变成刺眼的彩虹色、对比度下降
            swing *= 0.65
            grad *= 0.75
        offset = math.sin(t * speed + phase) * swing * mix
        shift = grad * mix + math.sin(t * speed * 0.72 + phase + 1.1) * swing * 0.35 * mix
        h1 = (h + offset) % 360.0
        h2 = (h1 + shift) % 360.0
        if light:
            sat = max(sat, 185)
            val = int(min(v, 232))
        else:
            val = int(min(255, v + 26 * mix))
        c1 = QColor.fromHsv(int(h1) % 360, sat, val, 255)
        c2 = QColor.fromHsv(int(h2) % 360, sat, val, 255)
        pulse = 0.82 + 0.18 * math.sin(t * 5.0 + phase)
        glow = mix * prm.glow * pulse + pop_glow * prm.glow
        if is_pair:
            c1 = blend(self._sub, c1, 0.78 * mix)
            c2 = blend(self._sub, c2, 0.78 * mix)
            glow *= 0.55
        return c1, c2, min(1.0, glow), pop_scale

    def _apply_label_visuals(self, force: bool = False) -> None:
        for index, label in enumerate(self._labels):
            c1, c2, glow, scale = self._visual_for(index, False)
            label.set_fx_visual(c1, c2, glow, scale)
        if self._pair is not None:
            c1, c2, glow, scale = self._visual_for(len(self._labels), True)
            self._pair.set_fx_visual(c1, c2, glow, scale)

    # ------------------------------------------------------------ 粒子生成

    def _palette_colors(self, include_white: bool = True) -> list[QColor]:
        base = self._accent
        h, s, _v, _a = base.getHsv()
        if h < 0 or s < 24:
            colors = [
                base,
                lighten(base, 0.45),
                QColor("#ff5fa2"),
                QColor("#4fd1ff"),
                QColor("#ffd166"),
                QColor("#9d7bff"),
            ]
        else:
            colors = [
                base,
                lighten(base, 0.45),
                lighten(rotate_hue(base, 32.0), 0.08),
                lighten(rotate_hue(base, -36.0), 0.08),
                lighten(rotate_hue(base, 68.0), 0.05),
                lighten(rotate_hue(base, -72.0), 0.05),
            ]
        if include_white:
            colors.append(QColor(255, 255, 255))
        return colors

    def _spawn_burst(self, count: int, speed: tuple[float, float], life: tuple[float, float]) -> None:
        if count <= 0:
            return
        w, h = max(1, self.width()), max(1, self.height())
        cx, cy = w / 2.0, h / 2.0
        base = min(w, h)
        colors = self._palette_colors(True)
        for _ in range(count):
            angle = self._rng.uniform(0.0, math.tau)
            speed_px = self._rng.uniform(*speed) * base
            life_s = self._rng.uniform(*life)
            start = self._rng.uniform(0.0, base * 0.035)
            self._sparks.append(
                _Particle(
                    x=cx + math.cos(angle) * start,
                    y=cy + math.sin(angle) * start,
                    vx=math.cos(angle) * speed_px,
                    vy=math.sin(angle) * speed_px,
                    life=life_s,
                    max_life=life_s,
                    size=self._rng.uniform(0.9, 2.3) * (0.85 + base / 900.0),
                    color=colors[self._rng.randrange(len(colors))],
                    kind="spark",
                    rotation=self._rng.uniform(0.0, math.tau),
                    spin=self._rng.uniform(-5.0, 5.0),
                    gravity=base * 0.12,
                    drag=1.9,
                )
            )

    def _spawn_ember(self) -> None:
        w, h = max(1, self.width()), max(1, self.height())
        colors = self._palette_colors(False)
        life = self._rng.uniform(1.1, 2.2)
        self._sparks.append(
            _Particle(
                x=self._rng.uniform(w * 0.06, w * 0.94),
                y=self._rng.uniform(h * 0.60, h * 0.98),
                vx=self._rng.uniform(-6.0, 6.0),
                vy=-self._rng.uniform(0.05, 0.13) * h,
                life=life,
                max_life=life,
                size=self._rng.uniform(0.8, 1.9) * (0.8 + min(w, h) / 800.0),
                color=colors[self._rng.randrange(len(colors))],
                kind="ember",
                sway=self._rng.uniform(0.006, 0.02) * w,
                sway_phase=self._rng.uniform(0.0, math.tau),
            )
        )

    def _spawn_twinkle(self) -> None:
        w, h = max(1, self.width()), max(1, self.height())
        colors = self._palette_colors(True)
        life = self._rng.uniform(0.45, 0.95)
        self._sparks.append(
            _Particle(
                x=self._rng.uniform(w * 0.04, w * 0.96),
                y=self._rng.uniform(h * 0.06, h * 0.94),
                vx=0.0,
                vy=0.0,
                life=life,
                max_life=life,
                size=self._rng.uniform(2.2, 5.2) * (0.8 + min(w, h) / 900.0),
                color=colors[self._rng.randrange(len(colors))],
                kind="star",
                rotation=self._rng.uniform(0.0, math.pi / 2.0),
            )
        )

    # ------------------------------------------------------------ 绘制：背景与光效

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if self._level <= FX_OFF:
            return
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            return
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        radius = 18.0
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        pal = self._palette
        accent = self._accent
        bg = QColor(pal["bg"])
        panel = QColor(pal["panel"])

        painter.save()
        painter.setClipPath(clip)
        base = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
        base.setColorAt(0.0, blend(panel, accent, 0.05))
        base.setColorAt(1.0, blend(bg, accent, 0.035))
        painter.fillRect(rect, base)

        self._paint_ambient(painter, rect)
        self._paint_bloom(painter, rect)
        self._paint_particles(painter)
        painter.restore()

        self._paint_border(painter, rect, radius)

    def _paint_ambient(self, painter: QPainter, rect: QRectF) -> None:
        prm = self._params
        w, h = rect.width(), rect.height()
        t = self._now
        moving = self._roll_mix > 0.01
        dark = self._theme_name != "light"
        energy = (0.55 + 0.45 * self._roll_mix) * prm.aura
        if energy <= 0.004:
            return
        hue_shift = math.sin(t * 0.6) * 26.0 * self._roll_mix if moving else 0.0
        c1 = rotate_hue(self._accent, hue_shift)
        c2 = rotate_hue(self._accent, 68.0 + hue_shift * 1.4)
        c3 = rotate_hue(self._accent, -62.0 - hue_shift)
        span = max(w, h)
        if moving:
            blobs = [
                (0.22 * w + 0.10 * w * math.sin(t * 0.55), 0.18 * h + 0.10 * h * math.cos(t * 0.47), span * 0.62, c1, 0.30),
                (0.80 * w + 0.08 * w * math.cos(t * 0.42 + 0.7), 0.82 * h + 0.08 * h * math.sin(t * 0.39), span * 0.58, c2, 0.20),
            ]
            if self._level >= FX_FANCY:
                blobs.append(
                    (0.55 * w + 0.12 * w * math.sin(t * 0.33 + 2.0), 0.30 * h + 0.15 * h * math.cos(t * 0.5 + 1.0), span * 0.45, c3, 0.18)
                )
        else:
            blobs = [
                (0.24 * w, 0.16 * h, span * 0.60, c1, 0.24),
                (0.82 * w, 0.86 * h, span * 0.55, c2, 0.14),
            ]
        if not dark:
            energy *= 0.55
        painter.save()
        if dark:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        painter.setPen(Qt.PenStyle.NoPen)
        for x, y, radius, color, alpha in blobs:
            a = alpha * energy
            if a <= 0.003:
                continue
            grad = QRadialGradient(x, y, radius)
            grad.setColorAt(0.0, with_alpha(color, a))
            grad.setColorAt(0.55, with_alpha(color, a * 0.38))
            grad.setColorAt(1.0, with_alpha(color, 0.0))
            painter.setBrush(QBrush(grad))
            painter.drawEllipse(QPointF(x, y), radius, radius)
        painter.restore()

    def _paint_bloom(self, painter: QPainter, rect: QRectF) -> None:
        """滚动时的彩色柔光团（白色光团已移除，白色只来自按钮触发的窗口柔光）。"""
        prm = self._params
        if prm.white_light <= 0.0 or self._level < FX_STANDARD or self._roll_mix <= 0.02:
            return
        w, h = rect.width(), rect.height()
        dark = self._theme_name != "light"
        t = self._now
        energy = _clamp(
            0.34 + 0.50 * self._roll_mix + 0.40 * self._pop_env()
        )
        span = max(w, h)
        orb = lighten(rotate_hue(self._accent, 52.0 * math.sin(t * 0.58)), 0.36)
        blobs: list[tuple[float, float, float, QColor, float]] = [
            (
                0.5 * w + 0.33 * w * math.sin(t * 0.29 + 2.2),
                0.5 * h + 0.24 * h * math.cos(t * 0.36 + 1.1),
                span * 0.36,
                orb,
                0.20 * prm.white_light * self._roll_mix,
            )
        ]
        painter.save()
        if dark:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        painter.setPen(Qt.PenStyle.NoPen)
        factor = (0.55 if not dark else 1.0) * (0.55 + 0.45 * self._roll_mix)
        for x, y, radius, color, alpha in blobs:
            a = alpha * energy * factor
            if a <= 0.004:
                continue
            grad = QRadialGradient(x, y, radius)
            grad.setColorAt(0.0, with_alpha(color, _clamp(a)))
            grad.setColorAt(0.40, with_alpha(color, _clamp(a * 0.42)))
            grad.setColorAt(1.0, with_alpha(color, 0.0))
            painter.setBrush(QBrush(grad))
            painter.drawEllipse(QPointF(x, y), radius, radius)
        painter.restore()

    def _pop_env(self) -> float:
        if self._pop_t0 is None or self._pop_amount <= 0.0:
            return 0.0
        e = (self._now - self._pop_t0) / self._pop_dur
        if e < 0.0 or e >= 1.0:
            return 0.0
        return (1.0 - e) ** 2

    def _paint_border(self, painter: QPainter, rect: QRectF, radius: float) -> None:
        energy = max(self._roll_mix, self._pop_env())
        energy = _clamp(energy)
        border = blend(QColor(self._palette["border"]), self._accent, 0.28 + 0.5 * energy)
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if energy > 0.02:
            inner = rect.adjusted(1.5, 1.5, -1.5, -1.5)
            for width, factor in ((8.0, 0.10), (4.5, 0.18), (2.4, 0.26)):
                alpha = energy * factor * (0.7 + 0.3 * self._params.aura)
                painter.setPen(QPen(with_alpha(self._accent, alpha), width))
                painter.drawRoundedRect(inner, radius - 1.5, radius - 1.5)
        painter.setPen(QPen(border, 1.3))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius - 0.5, radius - 0.5)
        painter.restore()

    def _paint_particles(self, painter: QPainter) -> None:
        if not self._sparks:
            return
        additive = self._theme_name != "light"
        for part in self._sparks:
            progress = _clamp(1.0 - part.life / part.max_life)
            if part.kind in ("spark", "ember"):
                if part.kind == "spark":
                    alpha = (1.0 - progress) ** 1.25
                    if progress < 0.12:
                        alpha *= progress / 0.12
                else:
                    alpha = math.sin(math.pi * progress)
                if alpha <= 0.01:
                    continue
                halo = max(1.5, part.size * 3.4)
                if additive:
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
                else:
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                grad = QRadialGradient(part.x, part.y, halo)
                grad.setColorAt(0.0, with_alpha(lighten(part.color, 0.25), alpha * 0.62))
                grad.setColorAt(0.45, with_alpha(part.color, alpha * 0.25))
                grad.setColorAt(1.0, with_alpha(part.color, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawEllipse(QPointF(part.x, part.y), halo, halo)
                painter.setBrush(with_alpha(lighten(part.color, 0.6), alpha))
                core = max(0.7, part.size * 0.55)
                painter.drawEllipse(QPointF(part.x, part.y), core, core)
            elif part.kind == "star":
                alpha = math.sin(math.pi * progress)
                if alpha <= 0.01:
                    continue
                r = part.size * (0.4 + 0.6 * math.sin(math.pi * progress))
                if additive:
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
                else:
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                painter.save()
                painter.translate(part.x, part.y)
                painter.rotate(math.degrees(part.rotation))
                painter.setPen(
                    QPen(
                        with_alpha(lighten(part.color, 0.35), alpha * 0.9),
                        1.3,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                    )
                )
                painter.drawLine(QPointF(-r, 0.0), QPointF(r, 0.0))
                painter.drawLine(QPointF(0.0, -r), QPointF(0.0, r))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(with_alpha(QColor(255, 255, 255), alpha * 0.85))
                dot = max(0.6, r * 0.16)
                painter.drawEllipse(QPointF(0.0, 0.0), dot, dot)
                painter.restore()
        painter.setOpacity(1.0)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)


class FxGlowBar(QWidget):
    """底部按钮条：在按钮外侧绘制随主舞台同步流动的柔和彩色光晕。

    光晕由 :meth:`FxStage.companion_glow` 提供的快照驱动，因此开始、滚动、定格、
    关闭四档强度与浅色/深色主题都会自动保持一致；关闭光效时这个控件什么也不画。
    按钮条只负责彩色光晕（不绘制扩散光环或水波）：白色光晕由按钮点击触发的
    窗口柔光覆盖层绘制。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._stage: FxStage | None = None
        self._buttons: list[QWidget] = []
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 11, 8, 11)
        self._layout.setSpacing(10)

    def layout(self) -> QHBoxLayout:  # type: ignore[override]
        return self._layout

    def set_stage(self, stage: FxStage | None) -> None:
        self._stage = stage
        if stage is not None:
            stage.add_companion(self)
        self.update()

    def add_button(self, button: QWidget) -> None:
        if button not in self._buttons:
            self._buttons.append(button)
        self._layout.addWidget(button, 1)
        self.update()

    def buttons(self) -> list[QWidget]:
        return list(self._buttons)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        stage = self._stage
        if stage is None:
            return
        snap = stage.companion_glow()
        strength = float(snap.get("strength", 0.0))
        if strength <= 0.004:
            return
        t = float(snap.get("phase", 0.0))
        accent = snap.get("accent")
        if not isinstance(accent, QColor):
            accent = QColor(str(accent))
        light = str(snap.get("theme", "dark")) == "light"
        dark = not light
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for index, button in enumerate(self._buttons):
            if not button.isVisible():
                continue
            g = button.geometry()
            if g.width() < 8 or g.height() < 8:
                continue
            r = QRectF(g).adjusted(1.0, 1.0, -1.0, -1.0)
            radius = 9.0
            pulse = 0.72 + 0.28 * math.sin(t * 3.1 + index * 0.9)
            hue = 44.0 * math.sin(t * 0.85 + index * 0.95) + index * 16.0
            color = lighten(rotate_hue(accent, hue), 0.10)
            glow = color
            # 贴着按钮圆角的多层柔和外晕：从亮到淡，像被光照亮
            painter.save()
            if dark:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for grow, width, factor in ((7.0, 4.2, 0.15), (4.5, 3.2, 0.24), (2.2, 2.2, 0.36)):
                alpha = strength * factor * pulse * (0.85 if light else 1.0)
                if alpha <= 0.004:
                    continue
                rr = r.adjusted(-grow, -grow, grow, grow)
                painter.setPen(QPen(with_alpha(glow, _clamp(alpha)), width))
                painter.drawRoundedRect(rr, radius + grow, radius + grow)
            # 彩色亮边：只提亮颜色本身，不混入白色
            edge = lighten(glow, 0.30)
            edge_alpha = strength * 0.62 * pulse * (0.75 if light else 1.0)
            painter.setPen(QPen(with_alpha(edge, _clamp(edge_alpha)), 1.3))
            painter.drawRoundedRect(r.adjusted(-0.6, -0.6, 0.6, 0.6), radius, radius)
            painter.restore()
        painter.end()


class ButtonLightOverlay(QWidget):
    """整窗白色柔光：点击按钮时从按钮位置扩散，缓慢扫过整个窗口后散去。

    它只负责「白色光晕」：没有同心圆、没有硬边、没有频闪。光池中心从被点击
    按钮的中心出发，一边变大一边向窗口上方移动，亮度先柔和升起再缓慢衰减；
    结束后控件隐藏并停止定时器，不留下任何常驻绘制。

    覆盖层挂在主窗口上、鼠标完全穿透。关闭光效档位时 :meth:`start` 直接返回
    ``False``，不会创建定时器，也不会绘制任何像素。
    """

    def __init__(
        self,
        level: int = FX_DEFAULT,
        accent: str = FALLBACK_ACCENT,
        theme_name: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._level = normalize_fx_level(level)
        self._accent = _parse_color(accent)
        self._theme_name = theme_name if theme_name in theme.THEMES else "dark"
        self._origin = QPointF(0.0, 0.0)
        self._now = 0.0
        self._started_at = 0.0
        self._active = False
        self._last_wall = 0.0

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._on_frame)

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()

    # ------------------------------------------------------------ 状态与配置

    @property
    def level(self) -> int:
        return self._level

    @property
    def active(self) -> bool:
        return self._active

    @property
    def sweep_clock(self) -> float:
        return self._now

    @property
    def origin(self) -> QPointF:
        return QPointF(self._origin)

    def params(self) -> WhiteSweepParams:
        return WHITE_SWEEP_PRESETS[self._level]

    def configure(self, level: object, accent: object, theme_name: object) -> None:
        """同步光效档位 / 强调色 / 主题；切到「关闭」会立刻取消正在播放的柔光。"""
        self._level = normalize_fx_level(level)
        self._accent = _parse_color(accent)
        self._theme_name = theme_name if theme_name in theme.THEMES else "dark"
        if self._level <= FX_OFF:
            self.stop_animation()
        elif self._active:
            self._repaint_under()

    # ------------------------------------------------------------ 播放控制

    def start(self, anchor: QPointF | QPoint) -> bool:
        """从窗口坐标 anchor 处开始一次白色柔光扫过；关闭档返回 False。"""
        if self._level <= FX_OFF:
            return False
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self._origin = QPointF(anchor)
        self._started_at = self._now
        self._active = True
        self._last_wall = 0.0
        self.raise_()
        self.show()
        self._repaint_under()
        if not self.timer.isActive():
            self.timer.start()
        return True

    def stop_animation(self) -> None:
        self._active = False
        self.timer.stop()
        self._last_wall = 0.0
        self.hide()
        self._repaint_under()

    def _on_frame(self) -> None:
        now = time.perf_counter()
        dt = now - self._last_wall if self._last_wall else FRAME_MS / 1000.0
        self._last_wall = now
        self.advance(min(max(dt, 0.001), 0.05))

    def advance(self, dt: float) -> None:
        """推进 dt 秒（定时器调用；测试可用固定步长驱动）。"""
        if not self._active or dt <= 0.0:
            return
        dt = min(dt, 0.1)
        self._now += dt
        if self._now - self._started_at >= self.params().duration:
            self._finish()
            return
        self._repaint_under()

    def _finish(self) -> None:
        self._active = False
        self.timer.stop()
        self._last_wall = 0.0
        self.hide()
        self._repaint_under()

    def _repaint_under(self) -> None:
        """让父窗口连同所有子控件重绘，再把半透明柔光叠在最上层。

        不能只调用 ``self.update()``：子控件透明区域会直接覆盖父窗口的
        像素。整窗重绘保证每一帧都先画好界面，再把柔光叠上去。
        """
        parent = self.parentWidget()
        if parent is not None:
            parent.update()

    # ------------------------------------------------------------ 光池几何

    def progress(self) -> float:
        if not self._active:
            return 1.0
        duration = self.params().duration
        if duration <= 0.0:
            return 1.0
        return _clamp((self._now - self._started_at) / duration)

    @staticmethod
    def _envelope(p: float) -> float:
        """前 24% 柔和亮起，30% 处开始缓慢衰减，到 100% 完全消失。"""
        p = _clamp(p)
        attack = _smooth(p / 0.24) if p < 0.24 else 1.0
        fade = 1.0 - _smooth((p - 0.30) / 0.70) if p > 0.30 else 1.0
        return _clamp(attack * fade)

    def sweep_state(self) -> dict[str, object]:
        """当前光池状态（供绘制与测试读取）：中心、半径、强度和进度。"""
        prm = self.params()
        w, h = max(1, self.width()), max(1, self.height())
        origin = QPointF(self._origin)
        if not self._active or prm.duration <= 0.0:
            return {
                "active": False,
                "progress": 1.0,
                "intensity": 0.0,
                "center": origin,
                "radius": 0.0,
                "origin": origin,
                "duration": prm.duration,
            }
        p = self.progress()
        ease = _smooth(p)
        target = QPointF(w * 0.5, h * 0.08)
        center = QPointF(
            origin.x() + (target.x() - origin.x()) * ease,
            origin.y() + (target.y() - origin.y()) * _smooth(p),
        )
        # 先快后慢地铺开：前半程就覆盖大部分窗口，随后继续变软、变淡
        grow = 0.30 + 0.70 * (1.0 - (1.0 - p) ** 2.2)
        radius = max(w, h) * prm.radius * grow
        return {
            "active": True,
            "progress": p,
            "intensity": self._envelope(p),
            "center": center,
            "radius": radius,
            "origin": origin,
            "duration": prm.duration,
        }

    # ------------------------------------------------------------ 绘制

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if not self._active:
            return
        state = self.sweep_state()
        env = float(state["intensity"])
        if env <= 0.002:
            return
        painter = QPainter(self)
        if not painter.isActive():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # 不在这里清屏：父窗口每帧已先重绘，清屏会把下方界面一起擦掉
        painter.setPen(Qt.PenStyle.NoPen)

        p = float(state["progress"])
        center = state["center"]
        radius = float(state["radius"])
        origin = state["origin"]
        prm = self.params()
        light = self._theme_name == "light"
        if light:
            # 浅色窗口上纯白不易辨认：先压一层很淡的冷色阴影，再用克制的白光提亮，
            # 避免整窗泛白导致按钮和文字暂时失去对比度
            veil = QColor(20, 30, 52, int(round(255 * 0.06 * env)))
            painter.fillRect(self.rect(), veil)
            peak = min(0.82, prm.peak * 1.10 + 0.10)
        else:
            peak = prm.peak
        alpha = _clamp(peak * env)
        white = QColor(255, 255, 255)

        # 1) 主光池：竖直方向略微拉长，像从按钮向上铺开的柔和光晕
        painter.save()
        painter.translate(center)
        painter.scale(0.94, 1.14)
        grad = QRadialGradient(0.0, 0.0, radius)
        grad.setColorAt(0.0, with_alpha(white, alpha))
        grad.setColorAt(0.28, with_alpha(white, alpha * 0.86))
        grad.setColorAt(0.55, with_alpha(white, alpha * 0.46))
        grad.setColorAt(0.78, with_alpha(white, alpha * 0.16))
        grad.setColorAt(1.0, with_alpha(white, 0.0))
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QPointF(0.0, 0.0), radius, radius)
        painter.restore()

        # 2) 按钮处最初的柔光：光从按钮扩散出来的起点，随光池升起很快淡出
        source_env = (1.0 - _smooth(p / 0.50)) if p < 0.50 else 0.0
        if source_env > 0.004:
            max_dim = max(1, self.width(), self.height())
            source_r = max(56.0, max_dim * 0.24) * (0.72 + 0.28 * env)
            source_a = _clamp(alpha * source_env * (0.62 if light else 0.50))
            sgrad = QRadialGradient(origin, source_r)
            sgrad.setColorAt(0.0, with_alpha(white, source_a))
            sgrad.setColorAt(0.45, with_alpha(white, source_a * 0.50))
            sgrad.setColorAt(1.0, with_alpha(white, 0.0))
            painter.setBrush(QBrush(sgrad))
            painter.drawEllipse(origin, source_r, source_r)
        painter.end()

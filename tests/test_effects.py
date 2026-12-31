"""光效引擎：档位规整、开始/停止状态机、颜色回落与绘制冒烟。"""
from __future__ import annotations

import unittest

from tests._support import app

from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QGridLayout, QSizePolicy, QWidget

from rng.ui.effects import (
    WHITE_SWEEP_PRESETS,
    ButtonLightOverlay,
    FX_DEFAULT,
    FX_FANCY,
    FX_OFF,
    FX_PRESETS,
    FX_STANDARD,
    FX_SUBTLE,
    FALLBACK_ACCENT,
    FxNumberLabel,
    FxStage,
    normalize_fx_level,
)


class NormalizeTests(unittest.TestCase):
    def test_valid_levels(self) -> None:
        for level in (0, 1, 2, 3):
            self.assertEqual(normalize_fx_level(level), level)
            self.assertEqual(normalize_fx_level(str(level)), level)
            self.assertEqual(normalize_fx_level(float(level)), level)

    def test_invalid_values_fall_back_or_clamp(self) -> None:
        for bad in (None, "abc", "", [], {}, object()):
            self.assertEqual(normalize_fx_level(bad), FX_DEFAULT)
        self.assertEqual(normalize_fx_level(True), FX_DEFAULT)
        self.assertEqual(normalize_fx_level(False), FX_DEFAULT)
        self.assertEqual(normalize_fx_level(-5), FX_OFF)
        self.assertEqual(normalize_fx_level(99), FX_FANCY)
        self.assertEqual(normalize_fx_level(2.9), FX_STANDARD)
        self.assertEqual(normalize_fx_level("7"), FX_FANCY)

    def test_levels_are_monotonically_fancier(self) -> None:
        chain = [FX_PRESETS[FX_OFF], FX_PRESETS[FX_SUBTLE], FX_PRESETS[FX_STANDARD], FX_PRESETS[FX_FANCY]]
        for attr in ("burst", "stop_burst", "white_light", "button_glow",
                     "hue_swing", "gradient_hue", "hue_speed", "glow", "aura",
                     "pop"):
            values = [getattr(p, attr) for p in chain]
            self.assertEqual(values, sorted(values), attr)
            self.assertEqual(len(set(values)), 4, attr)
        for attr in ("embers", "twinkles"):
            values = [getattr(p, attr) for p in chain]
            self.assertEqual(values, sorted(values), attr)
            self.assertEqual(values[FX_OFF], 0.0)
            self.assertGreater(values[FX_FANCY], values[FX_SUBTLE])
        # 礼花、舞台闪光和扫光带已移除；白光改由按钮触发的整窗覆盖层负责
        self.assertFalse(hasattr(chain[FX_FANCY], "confetti"))
        for removed in ("flash", "stop_flash", "flash_time", "sweep_alpha",
                        "wave_count", "ripple_rate", "ripple_strength", "stop_ripples", "ring_width"):
            self.assertFalse(hasattr(chain[FX_FANCY], removed), removed)
        self.assertEqual(chain[FX_FANCY].white_light, max(p.white_light for p in chain))
        self.assertGreater(chain[FX_STANDARD].button_glow, 0.0)
        self.assertEqual(chain[FX_OFF].burst, 0)
        # 白色柔光的分档参数：持续更久、亮度更高、范围更广
        sweeps = [WHITE_SWEEP_PRESETS[level] for level in (FX_OFF, FX_SUBTLE, FX_STANDARD, FX_FANCY)]
        for attr in ("duration", "peak", "radius", "travel"):
            values = [getattr(p, attr) for p in sweeps]
            self.assertEqual(values, sorted(values), attr)
            self.assertEqual(len(set(values)), 4, attr)
        for value in (sweeps[FX_OFF].duration, sweeps[FX_OFF].peak, sweeps[FX_OFF].radius, sweeps[FX_OFF].travel):
            self.assertEqual(value, 0.0)


class StageTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.stages: list[FxStage] = []

    def tearDown(self) -> None:
        for stage in self.stages:
            stage.stop_animation()
            stage.close()
        self.app.processEvents()

    def make_stage(self, level: int = FX_STANDARD, theme: str = "dark", accent: str = "#4f8cff",
                   width: int = 640, height: int = 360):
        stage = FxStage(level=level, accent=accent, theme_name=theme)
        stage.resize(width, height)
        layout = QGridLayout(stage)
        layout.setContentsMargins(20, 16, 20, 16)
        labels: list[FxNumberLabel] = []
        for index, text in enumerate(("12", "34", "56")):
            label = FxNumberLabel(text)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("font-size: 48px; font-weight: 800;")
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            layout.addWidget(label, index // 2, index % 2)
            labels.append(label)
        pair = FxNumberLabel("@")
        pair.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pair.setStyleSheet("font-size: 32px; font-weight: 700;")
        pair.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout.addWidget(pair, 1, 1)
        stage.set_labels(labels, pair)
        stage.show()
        self.app.processEvents()
        self.stages.append(stage)
        return stage, labels, pair

    @staticmethod
    def advance(stage: FxStage, seconds: float, step: float = 1 / 60) -> None:
        frames = max(1, int(round(seconds / step)))
        for _ in range(frames):
            stage.advance(step)

    def test_off_level_has_no_animation(self) -> None:
        stage, labels, pair = self.make_stage(FX_OFF)
        idle = stage.grab().toImage()
        stage.start_effects()
        self.assertTrue(stage.running)
        self.assertFalse(stage.is_animating())
        self.assertEqual(stage.particle_count, 0)
        for label in labels:
            self.assertEqual(label._fx_c1.name(), "#4f8cff")
            self.assertEqual(label._fx_glow, 0.0)
        self.assertEqual(pair._fx_c1.name(), stage._sub.name())
        self.assertEqual(pair._fx_glow, 0.0)
        self.advance(stage, 0.5)
        self.assertEqual(idle, stage.grab().toImage())
        stage.stop_effects()
        self.assertFalse(stage.running)
        self.assertFalse(stage.is_animating())

    def test_standard_start_runs_colors_and_particles(self) -> None:
        stage, labels, pair = self.make_stage(FX_STANDARD)
        stage.start_effects()
        self.assertTrue(stage.running)
        self.assertTrue(stage.is_animating())
        self.assertGreater(stage.particle_count, 0)
        # 有色同心圆水波、舞台闪光和扫光带都已移除；白光改由整窗覆盖层负责
        self.assertFalse(hasattr(stage, "_waves"))
        self.assertFalse(hasattr(stage, "_pulses"))
        self.assertFalse(hasattr(stage, "_sweeps"))
        self.assertFalse(hasattr(stage, "_flash_t0"))

        self.advance(stage, 0.8)
        first = [(l._fx_c1.name(), l._fx_c2.name()) for l in labels]
        for label in labels:
            self.assertNotEqual(label._fx_c1.name(), label._fx_c2.name())
            self.assertGreater(label._fx_glow, 0.0)
        self.advance(stage, 0.25)
        second = [(l._fx_c1.name(), l._fx_c2.name()) for l in labels]
        # 颜色在持续流动，不是静态渐变
        self.assertNotEqual(first, second)
        # 配对符号也被光效覆盖，但光晕更弱
        self.assertGreater(pair._fx_glow, 0.0)
        self.assertLess(pair._fx_glow, labels[0]._fx_glow)

    def test_stop_settles_back_to_accent_and_stops_timer(self) -> None:
        stage, labels, pair = self.make_stage(FX_FANCY)
        stage.start_effects()
        self.advance(stage, 0.7)
        self.assertGreater(stage.particle_count, 0)
        stage.stop_effects()
        self.assertFalse(stage.running)
        self.assertIsNotNone(stage._pop_t0)
        self.assertTrue(stage.is_animating())
        self.advance(stage, 0.1)
        # 定格瞬间数字被放大
        self.assertGreater(labels[0]._fx_scale, 1.0)
        self.advance(stage, 3.0)
        self.assertFalse(stage.is_animating())
        self.assertEqual(stage.particle_count, 0)
        self.assertFalse(stage.timer.isActive())
        for label in [*labels, pair]:
            self.assertEqual(label._fx_c1.rgb(), label._fx_c2.rgb())
            self.assertEqual(label._fx_glow, 0.0)
            self.assertAlmostEqual(label._fx_scale, 1.0, places=4)
        for label in labels:
            self.assertEqual(label._fx_c1.name(), "#4f8cff")
        self.assertEqual(pair._fx_c1.name(), stage._sub.name())  # 配对符号回到次级文字色

    def test_stop_without_start_is_noop(self) -> None:
        stage, _labels, _pair = self.make_stage(FX_STANDARD)
        stage.stop_effects()
        self.assertFalse(stage.running)
        self.assertFalse(stage.is_animating())
        self.assertEqual(stage.particle_count, 0)

    def test_stop_animation_cancels_everything_immediately(self) -> None:
        stage, labels, _pair = self.make_stage(FX_FANCY)
        stage.start_effects()
        self.advance(stage, 0.2)
        stage.stop_animation()
        self.assertFalse(stage.running)
        self.assertFalse(stage.is_animating())
        self.assertEqual(stage.particle_count, 0)
        self.assertFalse(stage.timer.isActive())
        self.assertEqual(stage._roll_mix, 0.0)
        self.assertEqual(labels[0]._fx_c1.name(), "#4f8cff")

    def test_start_resets_previous_transients(self) -> None:
        stage, _labels, _pair = self.make_stage(FX_STANDARD)
        stage.start_effects()
        self.advance(stage, 0.3)
        stage.start_effects()
        # 重复开始不会叠加光点，也不会重新产生几何光环
        self.assertFalse(hasattr(stage, "_sweeps"))
        self.assertFalse(hasattr(stage, "_waves"))
        self.assertEqual(len([p for p in stage._sparks if p.kind == "confetti"]), 0)

    def test_no_colored_concentric_rings_in_stage_or_glow_bar(self) -> None:
        """回归：彩色同心圆水波与底栏扩散光环已移除，只保留柔和光晕。"""
        self.assertFalse(hasattr(FxStage, "_paint_waves"))
        self.assertFalse(hasattr(FxStage, "_spawn_ripple_train"))
        self.assertFalse(hasattr(FxStage, "_wave_energy"))
        stage, labels, _pair = self.make_stage(FX_FANCY)
        stage.start_effects()
        self.advance(stage, 1.2)
        self.assertFalse(hasattr(stage, "_waves"))
        self.assertNotIn("ripple", stage.companion_glow())
        self.assertGreater(stage.particle_count, 0)  # 光点仍然保留
        self.assertGreater(stage.companion_glow().get("strength", 0.0), 0.0)  # 按钮彩色光晕仍然保留
        for label in labels:
            self.assertGreater(label._fx_glow, 0.0)  # 数字光晕仍然保留
        stage.stop_effects()
        self.advance(stage, 0.2)
        self.assertFalse(hasattr(stage, "_waves"))
        self.assertFalse(stage.grab().toImage().isNull())

    def test_set_style_switch_level_and_theme_live(self) -> None:
        stage, labels, _pair = self.make_stage(FX_STANDARD)
        stage.start_effects()
        self.advance(stage, 0.3)
        stage.set_style(FX_FANCY, "#f97316", "light")
        self.assertEqual(stage.level, FX_FANCY)
        self.advance(stage, 0.4)
        self.assertTrue(stage.is_animating())
        h, s, v, _ = labels[0]._fx_c1.getHsv()
        self.assertLessEqual(v, 232)  # 浅色主题限制亮度，保证对比度
        self.assertGreaterEqual(s, 185)
        # 运行中直接关闭：立即清场并回到强调色
        stage.set_style(FX_OFF, "#f97316", "light")
        self.assertFalse(stage.is_animating())
        self.assertEqual(labels[0]._fx_c1.name(), "#f97316")

    def test_invalid_accent_falls_back(self) -> None:
        stage, labels, _pair = self.make_stage(FX_SUBTLE, accent="not-a-color")
        self.assertEqual(labels[0]._fx_c1.name(), FALLBACK_ACCENT.lower())
        stage.start_effects()
        self.advance(stage, 0.3)
        self.assertTrue(stage.is_animating())
        self.assertGreater(stage.grab().size().width(), 0)

    def test_resize_during_animation_is_safe(self) -> None:
        stage, _labels, _pair = self.make_stage(FX_STANDARD)
        stage.start_effects()
        self.advance(stage, 0.25)
        stage.resize(480, 300)
        self.app.processEvents()
        self.advance(stage, 0.4)
        self.assertFalse(stage.grab().toImage().isNull())

    def test_rendering_changes_across_states_for_every_level_and_theme(self) -> None:
        for level in (FX_OFF, FX_SUBTLE, FX_STANDARD, FX_FANCY):
            for theme in ("dark", "light"):
                with self.subTest(level=level, theme=theme):
                    stage, _labels, _pair = self.make_stage(level, theme=theme)
                    idle = stage.grab().toImage()
                    self.assertFalse(idle.isNull())
                    stage.start_effects()
                    stage.advance(0.06)
                    flash = stage.grab().toImage()
                    self.advance(stage, 0.7)
                    running = stage.grab().toImage()
                    stage.stop_effects()
                    stage.advance(0.07)
                    stopping = stage.grab().toImage()
                    if level == FX_OFF:
                        self.assertEqual(idle, flash)
                        self.assertEqual(idle, running)
                        self.assertEqual(idle, stopping)
                    else:
                        self.assertNotEqual(idle, flash, "开始闪光没有渲染出来")
                        self.assertNotEqual(idle, running, "滚动光效没有渲染出来")
                        self.assertNotEqual(running, stopping, "停止定格光效没有渲染出来")
                    self.advance(stage, 3.2)
                    self.assertFalse(stage.is_animating())


class WhiteSweepTests(unittest.TestCase):
    """整窗白色柔光：从按钮出发、缓慢扫过、变淡消失；关闭档完全不播放。"""

    def setUp(self) -> None:
        self.app = app()
        self.hosts: list[QWidget] = []
        self.overlays: list[ButtonLightOverlay] = []

    def tearDown(self) -> None:
        for overlay in self.overlays:
            overlay.stop_animation()
            overlay.close()
        for host in self.hosts:
            host.close()
        self.app.processEvents()

    def make_overlay(self, level: int = FX_STANDARD, theme: str = "dark", accent: str = "#4f8cff",
                     width: int = 900, height: int = 620):
        host = QWidget()
        host.setObjectName("whiteSweepHost")
        background = "#171923" if theme == "dark" else "#eef0f6"
        host.setStyleSheet(f"QWidget#whiteSweepHost {{ background-color: {background}; }}")
        host.resize(width, height)
        host.show()
        overlay = ButtonLightOverlay(level=level, accent=accent, theme_name=theme, parent=host)
        self.hosts.append(host)
        self.overlays.append(overlay)
        self.app.processEvents()
        return host, overlay

    @staticmethod
    def advance(overlay: ButtonLightOverlay, seconds: float, step: float = 1 / 60) -> None:
        for _ in range(max(1, int(round(seconds / step)))):
            overlay.advance(step)

    def test_presets_are_ordered_and_off_level_never_plays(self) -> None:
        host, overlay = self.make_overlay(FX_OFF)
        baseline = host.grab().toImage()
        self.assertFalse(overlay.start(QPointF(120.0, 560.0)))
        self.assertFalse(overlay.active)
        self.assertFalse(overlay.timer.isActive())
        self.assertFalse(overlay.isVisible())
        self.advance(overlay, 1.0)
        self.assertEqual(baseline, host.grab().toImage())
        for level in (FX_SUBTLE, FX_STANDARD, FX_FANCY):
            host, overlay = self.make_overlay(level)
            self.assertEqual(overlay.params(), WHITE_SWEEP_PRESETS[level])
            self.assertTrue(overlay.start(QPointF(120.0, 560.0)))
            self.assertTrue(overlay.active)
            self.assertTrue(overlay.timer.isActive())
            self.assertTrue(overlay.isVisible())
            self.advance(overlay, overlay.params().duration + 0.2)
            self.assertFalse(overlay.active, level)
            self.assertFalse(overlay.timer.isActive(), level)
            self.assertFalse(overlay.isVisible(), level)

    def test_light_starts_at_button_spreads_over_window_and_fades(self) -> None:
        host, overlay = self.make_overlay(FX_STANDARD)
        baseline = host.grab().toImage()
        origin = QPointF(140.0, 540.0)
        self.assertTrue(overlay.start(origin))
        start_state = overlay.sweep_state()
        self.assertEqual(start_state["origin"], origin)
        self.assertAlmostEqual(start_state["center"].x(), origin.x(), places=3)
        self.assertAlmostEqual(start_state["center"].y(), origin.y(), places=3)
        self.assertEqual(start_state["intensity"], 0.0)
        initial_radius = float(start_state["radius"])
        self.assertGreater(initial_radius, 0.0)

        self.advance(overlay, 0.25)
        early = overlay.sweep_state()
        self.assertGreater(float(early["intensity"]), 0.5)
        self.assertGreater(float(early["radius"]), initial_radius)
        # 光池从按钮位置向窗口上方推进，而不是舞台中心的同心圆
        self.assertLess(early["center"].y(), origin.y())

        self.advance(overlay, 0.45)
        mid = overlay.sweep_state()
        self.assertGreater(float(mid["radius"]), float(early["radius"]))
        self.assertGreater(float(mid["radius"]), 700.0)
        self.assertTrue(overlay.active)
        mid_image = host.grab().toImage()
        self.assertFalse(mid_image.isNull())
        self.assertNotEqual(baseline, mid_image)
        cx = max(0, min(host.width() - 1, int(mid["center"].x())))
        cy = max(0, min(host.height() - 1, int(mid["center"].y())))
        self.assertGreater(mid_image.pixelColor(cx, cy).lightness(),
                           baseline.pixelColor(cx, cy).lightness())

        self.advance(overlay, 1.4)
        self.assertFalse(overlay.active)
        self.assertFalse(overlay.timer.isActive())
        self.assertFalse(overlay.isVisible())
        self.app.processEvents()
        self.assertEqual(baseline, host.grab().toImage())

    def test_configure_switches_level_and_off_cancels_active_sweep(self) -> None:
        _host, overlay = self.make_overlay(FX_STANDARD)
        self.assertTrue(overlay.start(QPointF(100.0, 500.0)))
        self.advance(overlay, 0.3)
        overlay.configure(FX_FANCY, "#f97316", "light")
        self.assertEqual(overlay.level, FX_FANCY)
        self.assertEqual(overlay._accent.name(), "#f97316")
        self.assertEqual(overlay._theme_name, "light")
        self.assertTrue(overlay.active)
        overlay.configure(FX_OFF, "#f97316", "light")
        self.assertFalse(overlay.active)
        self.assertFalse(overlay.timer.isActive())
        self.assertFalse(overlay.isVisible())

    def test_rendering_changes_for_both_themes_and_slow_fade(self) -> None:
        for level in (FX_SUBTLE, FX_STANDARD, FX_FANCY):
            for theme_name in ("dark", "light"):
                with self.subTest(level=level, theme=theme_name):
                    host, overlay = self.make_overlay(level, theme=theme_name)
                    baseline = host.grab().toImage()
                    self.assertTrue(overlay.start(QPointF(450.0, 560.0)))
                    self.advance(overlay, 0.2)
                    self.assertNotEqual(baseline, host.grab().toImage())
                    self.advance(overlay, 0.5)
                    self.assertTrue(overlay.active)
                    self.assertNotEqual(baseline, host.grab().toImage())
                    self.advance(overlay, overlay.params().duration)
                    self.assertFalse(overlay.active)
                    self.assertFalse(overlay.timer.isActive())


if __name__ == "__main__":
    unittest.main()

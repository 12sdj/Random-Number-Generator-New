"""主窗口与设置页集成：移除骰子/抛硬币、四档光效切换、配置保存与实时预览。"""
from __future__ import annotations

import importlib.util
import shutil
import unittest
from pathlib import Path

from tests._support import app, make_temp_dir

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from rng.config import Config
from rng.i18n import STRINGS, Translator
from rng.ui.effects import FX_FANCY, FX_OFF, FX_STANDARD, FX_SUBTLE
from rng.ui.main_window import MainWindow
from rng.ui.settings import SettingsDialog


def advance(stage, seconds: float, step: float = 1 / 60) -> None:
    for _ in range(max(1, int(round(seconds / step)))):
        stage.advance(step)


class MainWindowFxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.tmp = make_temp_dir()
        self.cfg = Config(Path(self.tmp) / "config.json")
        self.windows: list[MainWindow] = []

    def tearDown(self) -> None:
        for window in self.windows:
            window.display.stop_animation()
            window.light_overlay.stop_animation()
            window._timer.stop()
            window.config.set("sound_start", False)
            window.config.set("sound_stop", False)
            window.close()
        self.app.processEvents()
        # sound_start 在实例化时可能已恢复默认，不影响临时目录清理
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_window(self, **overrides) -> MainWindow:
        self.cfg.update({"sound_start": False, "sound_stop": False, **overrides})
        window = MainWindow(self.cfg)
        window.resize(900, 620)
        window.show()
        self.app.processEvents()
        self.windows.append(window)
        return window

    def test_dice_and_coin_features_are_gone(self) -> None:
        window = self.make_window()
        for attr in ("dice_btn", "coin_btn", "roll_dice", "flip_coin"):
            self.assertFalse(hasattr(window, attr), attr)
        self.assertIsNone(importlib.util.find_spec("rng.ui.anim3d"))
        buttons = window.findChildren(QPushButton)
        texts = [b.text() for b in buttons]
        for removed in ("骰子", "抛硬币", "Dice", "Coin", "tool_dice", "tool_coin"):
            self.assertNotIn(removed, texts)
        # 底部只保留 开始 / 复制 / 历史 / 统计 四个按钮（另有一个标题栏的“设置”）
        for key in ("btn_start", "btn_copy", "btn_history", "btn_stats"):
            self.assertIn(window.i18n.tr(key), texts)
        self.assertEqual(len(texts), 5)
        # 文案表中也不再保留骰子 / 抛硬币的键
        for lang in ("zh", "en"):
            for removed_key in ("tool_dice", "tool_coin", "coin_window_title", "dice_window_title",
                                "coin_click_hint", "dice_click_hint", "coin_flipping", "dice_rolling",
                                "dice_value", "coin_heads", "coin_tails", "dice_result", "coin_result"):
                self.assertNotIn(removed_key, STRINGS)
            for fx_key in ("menu_effects", "tab_effects", "label_fx_level", "fx_off", "fx_subtle",
                           "fx_standard", "fx_fancy", "fx_desc_off", "fx_desc_subtle",
                           "fx_desc_standard", "fx_desc_fancy", "fx_preview", "fx_preview_stop",
                           "fx_preview_hint"):
                self.assertIn(fx_key, STRINGS)
                self.assertTrue(STRINGS[fx_key].get(lang), fx_key)

    def test_menu_has_four_fx_levels_and_default_is_standard(self) -> None:
        window = self.make_window()
        self.assertEqual(sorted(window.fx_actions), [FX_OFF, FX_SUBTLE, FX_STANDARD, FX_FANCY])
        self.assertEqual(window.display.level, FX_STANDARD)
        self.assertTrue(window.fx_actions[FX_STANDARD].isChecked())
        self.assertEqual(window.menu_fx.title(), window.i18n.tr("menu_effects"))
        self.assertEqual(len(window.fx_group.actions()), 4)
        for level, action in window.fx_actions.items():
            self.assertTrue(action.isCheckable())
            self.assertEqual(action.text(), window.i18n.tr(("fx_off", "fx_subtle", "fx_standard", "fx_fancy")[level]))

    def test_set_fx_level_updates_config_stage_and_menu(self) -> None:
        window = self.make_window()
        for level in (FX_FANCY, FX_SUBTLE, FX_OFF, FX_STANDARD):
            window.set_fx_level(level)
            self.assertEqual(window.config.get("fx_level"), level)
            self.assertEqual(window.display.level, level)
            self.assertTrue(window.fx_actions[level].isChecked())
            self.assertEqual(sum(1 for a in window.fx_actions.values() if a.isChecked()), 1)
        # 越界值被规整；相同值不重复写配置
        window.set_fx_level(99)
        self.assertEqual(window.config.get("fx_level"), FX_FANCY)
        self.assertEqual(window.display.level, FX_FANCY)
        window.set_fx_level(-3)
        self.assertEqual(window.config.get("fx_level"), FX_OFF)
        self.assertEqual(window.display.level, FX_OFF)

    def test_invalid_config_level_is_clamped_on_startup(self) -> None:
        window = self.make_window(fx_level=99)
        self.assertEqual(window.display.level, FX_FANCY)
        window.config.set("fx_level", "abc")
        window.refresh_all()
        self.assertEqual(window.display.level, FX_STANDARD)
        window.config.set("fx_level", -7)
        window.refresh_all()
        self.assertEqual(window.display.level, FX_OFF)

    def test_start_stop_triggers_fx_and_settles(self) -> None:
        window = self.make_window(fx_level=FX_FANCY, interval_ms=10)
        window.start()
        self.assertTrue(window.display.running)
        self.assertTrue(window.display.is_animating())
        self.assertGreater(window.display.particle_count, 0)
        self.assertTrue(window._running)
        # 测试中暂停真实计时器，固定步长推进，结果可复现
        window._timer.stop()
        advance(window.display, 0.5)
        labels = window.display._labels
        self.assertTrue(labels)
        self.assertNotEqual(labels[0]._fx_c1.name(), "#4f8cff")
        self.assertNotEqual(labels[0]._fx_c1.name(), labels[0]._fx_c2.name())
        window.stop()
        self.assertFalse(window.display.running)
        self.assertTrue(window.display.is_animating())
        advance(window.display, 3.2)
        self.assertFalse(window.display.is_animating())
        self.assertFalse(window.display.timer.isActive())
        for label in window.display._labels:
            self.assertEqual(label._fx_c1.name(), "#4f8cff")
            self.assertEqual(label._fx_c2.name(), "#4f8cff")

    def test_window_grab_during_effect(self) -> None:
        window = self.make_window(fx_level=FX_STANDARD)
        idle = window.grab().toImage()
        window.start()
        window.display.advance(0.5)
        self.app.processEvents()
        running = window.grab().toImage()
        self.assertFalse(running.isNull())
        self.assertNotEqual(idle, running)
        window.stop()
        window.display.stop_animation()

    def test_white_light_starts_from_clicked_button(self) -> None:
        window = self.make_window(fx_level=FX_STANDARD)
        overlay = window.light_overlay
        self.assertFalse(overlay.active)

        # 「复制」按钮：真实鼠标点击，白光从按钮中心出发，全程不改变数字
        expected = window.copy_btn.mapTo(window, window.copy_btn.rect().center())
        QTest.mouseClick(window.copy_btn, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertTrue(overlay.active)
        self.assertTrue(overlay.isVisible())
        self.assertTrue(overlay.timer.isActive())
        self.assertEqual(overlay.origin.toPoint(), expected)
        self.assertFalse(window._running)
        self.assertFalse(window.display.running)
        overlay.stop_animation()

        # 「开始」按钮：同样从按钮出发，同时正常进入滚动状态
        expected = window.start_btn.mapTo(window, window.start_btn.rect().center())
        QTest.mouseClick(window.start_btn, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertTrue(window._running)
        self.assertTrue(overlay.active)
        # 按钮文字从「开始」变「停止」可能让布局移动 1px，锚点仍应在按钮中心
        actual = overlay.origin.toPoint()
        self.assertLessEqual(abs(actual.x() - expected.x()) + abs(actual.y() - expected.y()), 2)
        window._timer.stop()
        self.assertTrue(window.display.is_animating())

        # 其余主窗口按钮的锚点也各自对应自己的中心
        for button in (window.history_btn, window.stats_btn, window.settings_btn):
            overlay.stop_animation()
            window._flash_from_button(button)
            self.assertTrue(overlay.active)
            self.assertEqual(
                overlay.origin.toPoint(),
                button.mapTo(window, button.rect().center()),
            )

    def test_white_light_follows_style_resize_and_stops_on_off_or_close(self) -> None:
        window = self.make_window(fx_level=FX_STANDARD)
        overlay = window.light_overlay
        self.assertEqual(overlay.level, FX_STANDARD)
        self.assertEqual(overlay._theme_name, "dark")
        window.set_fx_level(FX_FANCY)
        self.assertEqual(overlay.level, FX_FANCY)
        self.assertEqual(overlay.params().duration, 2.4)

        self.cfg.update({"accent": "#f97316", "theme": "light"})
        window.refresh_all()
        self.assertEqual(overlay.level, FX_FANCY)
        self.assertEqual(overlay._accent.name(), "#f97316")
        self.assertEqual(overlay._theme_name, "light")

        window.resize(820, 560)
        self.app.processEvents()
        self.assertEqual(overlay.geometry(), window.rect())

        QTest.mouseClick(window.copy_btn, Qt.MouseButton.LeftButton)
        self.assertTrue(overlay.active)
        window.set_fx_level(FX_OFF)
        self.assertFalse(overlay.active)
        self.assertFalse(overlay.timer.isActive())
        self.assertFalse(overlay.isVisible())
        # 关闭光效档位后，滚动仍正常进行
        window.start()
        self.assertTrue(window.display.running)
        self.assertFalse(window.display.is_animating())
        window.stop()

        window.set_fx_level(FX_STANDARD)
        QTest.mouseClick(window.copy_btn, Qt.MouseButton.LeftButton)
        self.assertTrue(overlay.active)
        window.close()
        self.assertFalse(overlay.active)
        self.assertFalse(overlay.timer.isActive())

    def test_language_switch_updates_fx_menu(self) -> None:
        window = self.make_window()
        self.cfg.update({"language": "en"})
        window.refresh_all()
        self.assertEqual(window.menu_fx.title(), "Effects")
        self.assertEqual(window.fx_actions[FX_FANCY].text(), Translator("en").tr("fx_fancy"))
        self.cfg.update({"language": "zh"})
        window.refresh_all()
        self.assertEqual(window.menu_fx.title(), Translator("zh").tr("menu_effects"))


class SettingsFxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.tmp = make_temp_dir()
        self.cfg = Config(Path(self.tmp) / "config.json")
        self.cfg.update({"sound_start": False, "sound_stop": False})
        self.main = MainWindow(self.cfg)
        self.main.resize(900, 620)
        self.main.show()
        self.app.processEvents()
        self.dialogs: list[SettingsDialog] = []

    def tearDown(self) -> None:
        for dialog in self.dialogs:
            dialog._cleanup_preview()
            dialog.close()
        self.main.display.stop_animation()
        self.main._timer.stop()
        self.main.close()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_dialog(self, lang: str = "zh") -> SettingsDialog:
        dialog = SettingsDialog(self.cfg, Translator(lang), self.main)
        self.dialogs.append(dialog)
        return dialog

    def test_effects_tab_and_four_levels(self) -> None:
        dialog = self.make_dialog()
        titles = [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())]
        self.assertEqual(
            titles,
            [Translator("zh").tr(k) for k in
             ("tab_interface", "tab_effects", "tab_smart", "tab_output", "tab_notice")],
        )
        levels = [dialog.fx_combo.itemData(i) for i in range(dialog.fx_combo.count())]
        self.assertEqual(levels, [FX_OFF, FX_SUBTLE, FX_STANDARD, FX_FANCY])
        self.assertEqual(dialog.fx_combo.currentData(), self.cfg.get("fx_level"))
        for index, level in enumerate(levels):
            dialog.fx_combo.setCurrentIndex(index)
            self.assertEqual(dialog.fx_preview.level, level)
            self.assertEqual(dialog.fx_desc.text(), Translator("zh").tr({
                FX_OFF: "fx_desc_off", FX_SUBTLE: "fx_desc_subtle",
                FX_STANDARD: "fx_desc_standard", FX_FANCY: "fx_desc_fancy",
            }[level]))
            self.assertEqual(dialog.fx_preview_btn.isEnabled(), level != FX_OFF)

    def test_invalid_config_level_selects_standard(self) -> None:
        self.cfg.set("fx_level", 999)
        dialog = self.make_dialog()
        self.assertEqual(dialog.fx_combo.currentData(), FX_FANCY)
        self.assertEqual(dialog.fx_preview.level, FX_FANCY)

    def test_preview_play_stop_and_cleanup(self) -> None:
        dialog = self.make_dialog()
        dialog.fx_combo.setCurrentIndex(dialog.fx_combo.findData(FX_FANCY))
        dialog._on_preview_clicked()
        self.assertTrue(dialog._preview_rolling)
        self.assertTrue(dialog.fx_preview.running)
        self.assertTrue(dialog.fx_preview.is_animating())
        self.assertTrue(dialog._preview_tick_timer.isActive())
        self.assertTrue(dialog._preview_auto_stop.isActive())
        self.assertEqual(dialog.fx_preview_btn.text(), Translator("zh").tr("fx_preview_stop"))
        dialog._preview_tick()
        for label in dialog.fx_preview_labels:
            self.assertTrue(label.text().isdigit())
            self.assertLessEqual(int(label.text()), 99)
        dialog._on_preview_clicked()  # 再点一次手动停止
        self.assertFalse(dialog._preview_rolling)
        self.assertFalse(dialog.fx_preview.running)
        self.assertFalse(dialog._preview_tick_timer.isActive())
        self.assertFalse(dialog._preview_auto_stop.isActive())
        self.assertEqual(dialog.fx_preview_btn.text(), Translator("zh").tr("fx_preview"))
        advance(dialog.fx_preview, 3.0)
        self.assertFalse(dialog.fx_preview.is_animating())
        # 自动定格走同一个停止入口
        dialog._start_preview_roll()
        self.assertTrue(dialog.fx_preview.running)
        dialog._preview_auto_stop.stop()
        dialog._preview_stop_roll()
        self.assertFalse(dialog.fx_preview.running)
        # 清理后所有预览资源释放
        dialog._cleanup_preview()
        self.assertFalse(dialog.fx_preview.is_animating())
        self.assertFalse(dialog._preview_tick_timer.isActive())
        self.assertFalse(dialog._preview_auto_stop.isActive())
        self.assertFalse(dialog.fx_preview.timer.isActive())

    def test_switching_to_off_stops_running_preview(self) -> None:
        dialog = self.make_dialog()
        dialog._start_preview_roll()
        self.assertTrue(dialog._preview_rolling)
        dialog.fx_combo.setCurrentIndex(dialog.fx_combo.findData(FX_OFF))
        self.assertFalse(dialog._preview_rolling)
        self.assertFalse(dialog.fx_preview.running)
        self.assertFalse(dialog.fx_preview_btn.isEnabled())

    def test_saving_level_and_accent_applies_to_main_window(self) -> None:
        received: list[bool] = []
        dialog = self.make_dialog()
        dialog.config_changed.connect(lambda: received.append(True))
        dialog.config_changed.connect(self.main.refresh_all)
        dialog.tabs.setCurrentIndex(1)
        dialog.fx_combo.setCurrentIndex(dialog.fx_combo.findData(FX_FANCY))
        dialog._set_accent_swatch("#f97316")
        self.assertEqual(dialog.fx_preview.accent.name(), "#f97316")
        dialog._on_save()
        self.assertEqual(self.cfg.get("fx_level"), FX_FANCY)
        self.assertEqual(self.cfg.get("accent"), "#f97316")
        self.assertTrue(received)
        self.assertEqual(self.main.display.level, FX_FANCY)
        self.assertEqual(self.main.display.accent.name(), "#f97316")
        # 保存后对话框结束，预览清理被触发
        self.app.processEvents()
        self.assertFalse(dialog._preview_tick_timer.isActive())
        self.assertFalse(dialog.fx_preview.is_animating())

    def test_theme_and_accent_changes_refresh_preview_immediately(self) -> None:
        dialog = self.make_dialog()
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("light"))
        dialog._set_accent_swatch("#22c55e")
        self.assertEqual(dialog.fx_preview.theme_name, "light")
        self.assertEqual(dialog.fx_preview.accent.name(), "#22c55e")
        # 非法颜色不会把预览弄崩，回退默认强调色
        dialog._set_accent_swatch("oops")
        self.assertEqual(dialog._accent, "#4f8cff")
        self.assertEqual(dialog.accent_btn.text(), "#4f8cff")
        self.assertEqual(dialog.fx_preview.accent.name(), "#4f8cff")


if __name__ == "__main__":
    unittest.main()

"""第二轮功能：图表数据、设置搜索、未出现加权、光标按钮光晕、历史/统计/设置新界面。"""
from __future__ import annotations

import re
import shutil
import unittest
from collections import Counter
from pathlib import Path

from tests._support import app, make_temp_dir

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from rng.config import DEFAULTS, Config
from rng.engine import EngineConfig, NoveltyPolicy, RandomEngine
from rng.i18n import STRINGS, Translator
from rng.settings_search import SETTING_BY_ID, SETTING_INDEX, search_settings
from rng.stats import build_chart_data
from rng.ui.effects import FX_FANCY, FX_OFF, FX_STANDARD, FX_SUBTLE, FxGlowBar, FxStage, FxNumberLabel
from rng.ui.history_dialog import HistoryDialog
from rng.ui.main_window import MainWindow
from rng.ui.settings import SettingsDialog
from rng.ui.stats_dialog import StatsDialog

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def advance(stage: FxStage, seconds: float, step: float = 1 / 60) -> None:
    for _ in range(max(1, int(round(seconds / step)))):
        stage.advance(step)


class StatsDataTests(unittest.TestCase):
    def test_small_counts_use_sorted_value_bars(self) -> None:
        data = build_chart_data({1: 2, 2: 1, 3: 5}, str, other_label="Other")
        self.assertIsNotNone(data)
        self.assertEqual((data.total, data.distinct), (8, 3))
        self.assertEqual(data.mode, "values")
        # 柱状图按数值升序排列，方便观察分布；最常出现的值单独记录在 top_* 中。
        self.assertEqual([b.label for b in data.bars], ["1", "2", "3"])
        self.assertEqual([b.count for b in data.bars], [2, 1, 5])
        self.assertEqual((data.top_label, data.top_count), ("3", 5))
        self.assertAlmostEqual(
            100.0 * sum(s.count for s in data.slices) / data.total, 100.0, places=1
        )

    def test_many_values_are_grouped_into_bins_not_crowded(self) -> None:
        counts = {i: 1 for i in range(1, 61)}
        data = build_chart_data(counts, str, max_bars=8)
        self.assertEqual(data.mode, "bins")
        self.assertLessEqual(len(data.bars), 8)
        self.assertEqual(sum(b.count for b in data.bars), 60)
        self.assertGreater(data.bin_count, 1)
        self.assertLessEqual(data.bin_count, 8)
        for bar in data.bars:
            self.assertIsNotNone(bar.start)
            self.assertIsNotNone(bar.end)

    def test_pie_merges_tail_into_other(self) -> None:
        counts = {i: i for i in range(1, 9)}
        data = build_chart_data(counts, str, max_slices=6, other_label="其他")
        self.assertLessEqual(len(data.slices), 7)
        self.assertTrue(data.slices[-1].is_other)
        self.assertEqual(data.slices[-1].label, "其他")
        self.assertGreater(data.others, 0)
        self.assertEqual(sum(s.count for s in data.slices), data.total)
        self.assertAlmostEqual(
            100.0 * sum(s.count for s in data.slices) / data.total, 100.0, places=1
        )

    def test_float_labels_and_empty_input(self) -> None:
        data = build_chart_data({1.25: 2, 1.5: 3}, lambda v: f"{v:g}")
        self.assertEqual([b.label for b in data.bars], ["1.25", "1.5"])
        self.assertIsNone(build_chart_data({}, str))
        self.assertIsNone(build_chart_data({0: 0, 1: -2}, str))


class SettingsSearchTests(unittest.TestCase):
    def test_registry_ids_are_unique_and_map_to_config_keys(self) -> None:
        ids = [entry.id for entry in SETTING_INDEX]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in SETTING_INDEX:
            self.assertIn(entry.id, DEFAULTS)
            self.assertTrue(entry.label("zh") and entry.label("en"), entry.id)
            self.assertIn(entry.tab, ("interface", "effects", "smart", "output", "notice"))

    def test_natural_language_queries_parse_target_values(self) -> None:
        top = lambda q: search_settings(q)[0]
        match = top("把光效调成柔和")
        self.assertEqual((match.entry.id, match.value), ("fx_level", FX_SUBTLE))
        match = top("关闭自动更改输出")
        self.assertEqual((match.entry.id, match.value), ("smart_unseen_enabled", False))
        match = top("自动定格 5 秒")
        self.assertEqual((match.entry.id, match.value), ("smart_auto_stop_seconds", 5))
        match = top("把计数设成4")
        self.assertEqual((match.entry.id, match.value), ("count", 4))
        match = top("主题 浅色")
        self.assertEqual((match.entry.id, match.value), ("theme", "light"))
        match = top("accent blue")
        self.assertEqual((match.entry.id, match.value), ("accent", "#3b82f6"))
        match = top("透明度 50")
        self.assertEqual((match.entry.id, match.value), ("opacity", 50))
        match = top("数字个数 99")
        self.assertEqual((match.entry.id, match.value), ("count", 8))  # 超出范围时自动收敛

    def test_range_query_sets_both_bounds(self) -> None:
        matches = {m.entry.id: m.value for m in search_settings("范围 10 到 20")}
        self.assertEqual(matches.get("range_min"), 10)
        self.assertEqual(matches.get("range_max"), 20)

    def test_query_without_value_only_navigates(self) -> None:
        match = search_settings("光效")[0]
        self.assertEqual(match.entry.id, "fx_level")
        self.assertIsNone(match.value)
        self.assertEqual(search_settings("zzzz-no-such-setting"), [])
        self.assertEqual(search_settings("   "), [])


class NoveltyTests(unittest.TestCase):
    def test_acceptance_curve(self) -> None:
        policy = NoveltyPolicy(strength=0.6, seen_counts={1: 1, 2: 2, 3: 3, 4: 8})
        self.assertEqual(policy.acceptance(99), 1.0)
        self.assertAlmostEqual(policy.acceptance(1), 0.4, places=6)
        self.assertAlmostEqual(policy.acceptance(2), 0.4 / 1.3, places=6)
        self.assertAlmostEqual(policy.acceptance(3), 0.4 / 1.6, places=6)
        self.assertLess(policy.acceptance(4), policy.acceptance(3))
        self.assertEqual(NoveltyPolicy(strength=0.0, seen_counts={1: 5}).acceptance(1), 1.0)
        self.assertEqual(NoveltyPolicy(strength=1.0, seen_counts={1: 5}).acceptance(1), 0.0)
        self.assertEqual(NoveltyPolicy(enabled=False, seen_counts={1: 5}).acceptance(1), 1.0)

    def test_unique_draw_prefers_unseen_values(self) -> None:
        engine = RandomEngine(EngineConfig(num_type="positive", range_min=1, range_max=10))
        seen = {i: 3 for i in range(1, 9)}
        policy = NoveltyPolicy(strength=1.0, seen_counts=seen)
        self.assertEqual(sorted(engine.draw(2, unique=True, novelty=policy)), [9, 10])

    def test_no_deadlock_when_everything_was_seen(self) -> None:
        engine = RandomEngine(EngineConfig(num_type="positive", range_min=1, range_max=10))
        seen = {i: 4 for i in range(1, 11)}
        policy = NoveltyPolicy(strength=1.0, seen_counts=seen)
        values = engine.draw(5, unique=True, novelty=policy)
        self.assertEqual(len(set(values)), 5)
        self.assertTrue(all(1 <= v <= 10 for v in values))
        repeated = engine.draw(12, unique=False, novelty=policy)
        self.assertEqual(len(repeated), 12)
        self.assertTrue(all(1 <= v <= 10 for v in repeated))

    def test_unseen_boost_statistically_reduces_seen_results(self) -> None:
        engine = RandomEngine(EngineConfig(num_type="positive", range_min=1, range_max=5))
        policy = NoveltyPolicy(strength=0.8, seen_counts={1: 3})
        draws = [engine.draw(1, novelty=policy)[0] for _ in range(600)]
        counts = Counter(draws)
        self.assertEqual(set(counts), {1, 2, 3, 4, 5})
        self.assertLess(counts[1], 60)  # 均匀分布下约为 120
        for other in (2, 3, 4, 5):
            self.assertGreater(counts[other], counts[1])


class HistoryDialogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.tr = Translator("zh")
        self.rows = [
            ("10:00:00", "1  2", [1, 2]),
            ("10:00:01", "2  3", [2, 3]),
            ("10:00:02", "3  3", [3, 3]),
        ]
        self.dialogs: list[HistoryDialog] = []

    def tearDown(self) -> None:
        for dialog in self.dialogs:
            dialog.close()
        self.app.processEvents()

    def make(self, rows=None) -> tuple[HistoryDialog, list[list]]:
        changes: list[list] = []
        dialog = HistoryDialog(self.rows if rows is None else rows, self.tr)
        dialog.rows_changed.connect(lambda r: changes.append([list(x) for x in r]))
        self.dialogs.append(dialog)
        return dialog, changes

    def test_search_filters_and_counts(self) -> None:
        dialog, _changes = self.make()
        self.assertEqual(len(dialog.row_widgets), 3)
        dialog.search_input.setText("3")
        self.assertEqual(len(dialog.row_widgets), 2)
        self.assertIn("2", dialog._summary.text())
        self.assertIn("3", dialog._summary.text())
        dialog.search_input.setText("no-such")
        self.assertEqual(len(dialog.row_widgets), 0)
        from PySide6.QtWidgets import QLabel

        visible_texts = [label.text() for label in dialog.findChildren(QLabel)]
        self.assertTrue(any("没有找到匹配的记录" in text for text in visible_texts))
        dialog.search_input.clear()
        self.assertEqual(len(dialog.row_widgets), 3)

    def test_delete_single_row_and_undo(self) -> None:
        dialog, changes = self.make()
        self.assertTrue(dialog.delete_index(0))
        self.assertEqual([row[0] for row in dialog.rows()], ["10:00:01", "10:00:02"])
        self.assertTrue(dialog.undo_btn.isEnabled())
        self.assertEqual(dialog.undo_btn.text(), self.tr("history_undo"))
        self.assertEqual([row[0] for row in changes[-1]], ["10:00:01", "10:00:02"])
        dialog.undo_btn.click()
        self.assertEqual([row[0] for row in dialog.rows()], ["10:00:00", "10:00:01", "10:00:02"])
        self.assertFalse(dialog.undo_btn.isEnabled())
        self.assertEqual(len(changes[-1]), 3)

    def test_clear_all_and_undo_restore_everything(self) -> None:
        dialog, changes = self.make()
        self.assertTrue(dialog.clear_all())
        self.assertEqual(dialog.rows(), [])
        self.assertEqual(changes[-1], [])
        self.assertEqual(dialog.undo_btn.text(), self.tr("history_undo_clear"))
        dialog.undo_btn.click()
        self.assertEqual(len(dialog.rows()), 3)
        self.assertEqual(len(changes[-1]), 3)

    def test_delete_every_row_can_be_undone(self) -> None:
        dialog, _changes = self.make()
        for _ in range(3):
            dialog.delete_index(0)
        self.assertEqual(dialog.rows(), [])
        dialog.undo()
        # 撤销只恢复最近一次删除的那一条记录。
        self.assertEqual(len(dialog.rows()), 1)
        self.assertEqual(dialog.rows()[0][0], "10:00:02")

    def test_copy_row_and_empty_state(self) -> None:
        dialog, _changes = self.make()
        dialog._copy_row(list(dialog.rows()[1]))
        self.assertIn("2  3", self.app.clipboard().text())
        self.assertIn("已复制", dialog._toast.text())
        empty, _ = self.make(rows=[])
        self.assertEqual(empty.rows(), [])
        self.assertIn("0", empty._summary.text())
        self.assertFalse(empty.clear_btn.isEnabled())
        self.assertFalse(empty.undo_btn.isEnabled())


class StatsDialogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.dialogs: list[StatsDialog] = []

    def tearDown(self) -> None:
        for dialog in self.dialogs:
            dialog.close()
        self.app.processEvents()

    def test_cards_and_charts_render_with_many_fine_grained_results(self) -> None:
        counts = Counter({round(0.01 * i, 2): i for i in range(1, 41)})
        dialog = StatsDialog(
            counts, lambda v: f"{v:.2f}", accent="#4f8cff", theme_name="dark",
            tr=Translator("zh"),
        )
        self.dialogs.append(dialog)
        dialog.resize(880, 760)
        dialog.show()
        self.app.processEvents()
        data = dialog.chart_data
        self.assertEqual(data.mode, "bins")
        self.assertLessEqual(len(data.bars), 8)
        self.assertEqual(data.total, sum(counts.values()))
        self.assertEqual(data.distinct, 40)
        self.assertEqual(dialog.card_total.value.text(), str(sum(counts.values())))
        self.assertEqual(dialog.card_distinct.value.text(), "40")
        self.assertEqual(dialog.card_top.value.text(), "0.40")
        self.assertEqual(dialog.card_avg.value.text(), "20.5")  # 820 / 40
        self.assertEqual(dialog.card_avg.sub.text(), Translator("zh").tr("stats_card_avg_sub"))
        self.assertIn("8", dialog._bar_caption.text())
        self.assertIn("6", dialog._pie_caption.text())
        self.assertFalse(dialog.grab().toImage().isNull())
        self.assertFalse(dialog.bar_chart.grab().toImage().isNull())
        self.assertFalse(dialog.pie_chart.grab().toImage().isNull())

    def test_values_mode_and_empty_state(self) -> None:
        dialog = StatsDialog(Counter({1: 2, 2: 2, 3: 4}), str, tr=Translator("zh"))
        self.dialogs.append(dialog)
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.chart_data.mode, "values")
        self.assertFalse(dialog._empty_hint.isVisible())
        empty = StatsDialog({}, str, tr=Translator("zh"))
        self.dialogs.append(empty)
        empty.show()
        self.app.processEvents()
        self.assertIsNone(empty.chart_data)
        self.assertEqual(empty.card_total.value.text(), "—")
        self.assertTrue(empty._empty_hint.isVisible())
        # 运行中发生新结果时可以在不重建窗口的情况下刷新
        dialog.refresh({5: 1, 6: 5})
        self.assertEqual(dialog.chart_data.total, 6)
        self.assertEqual(dialog.card_top.value.text(), "6")


class FxGlowBarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()

    def test_buttons_glow_only_when_stage_is_active(self) -> None:
        stage = FxStage(level=FX_STANDARD, accent="#4f8cff", theme_name="dark")
        layout = stage._layout if hasattr(stage, "_layout") else None  # noqa: F841
        stage.resize(640, 300)
        stage.show()
        bar = FxGlowBar()
        bar.resize(620, 72)
        bar.show()
        for text in ("开始", "复制", "历史", "统计"):
            button = QPushButton(text)
            button.setFixedHeight(42)
            bar.add_button(button)
        bar.set_stage(stage)
        self.app.processEvents()
        self.assertEqual(len(bar.buttons()), 4)
        idle = bar.grab().toImage()
        self.assertEqual(stage.companion_glow().get("strength", 0.0), 0.0)
        stage.start_effects()
        advance(stage, 0.6)
        snap = stage.companion_glow()
        self.assertGreater(snap["strength"], 0.0)
        self.assertEqual(snap["level"], FX_STANDARD)
        running = bar.grab().toImage()
        self.assertNotEqual(idle, running, "运行时按钮条没有绘制光晕")
        stage.stop_effects()
        advance(stage, 3.2)
        self.assertLessEqual(stage.companion_glow().get("strength", 0.0), 0.002)
        self.assertEqual(idle, bar.grab().toImage())
        stage.stop_animation()
        bar.close()
        stage.close()
        self.app.processEvents()

    def test_off_level_never_draws_on_buttons(self) -> None:
        stage = FxStage(level=FX_OFF, accent="#4f8cff", theme_name="dark")
        stage.resize(640, 300)
        stage.show()
        bar = FxGlowBar()
        bar.resize(620, 72)
        bar.show()
        bar.add_button(QPushButton("开始"))
        bar.set_stage(stage)
        self.app.processEvents()
        idle = bar.grab().toImage()
        stage.start_effects()
        advance(stage, 0.5)
        self.assertEqual(idle, bar.grab().toImage())
        stage.stop_effects()
        bar.close()
        stage.close()
        self.app.processEvents()


class SettingsRound2Tests(unittest.TestCase):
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
        self.main._auto_stop_timer.stop()
        self.main._timer.stop()
        self.main.display.stop_animation()
        self.main.close()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_dialog(self) -> SettingsDialog:
        dialog = SettingsDialog(self.cfg, Translator("zh"), self.main)
        self.dialogs.append(dialog)
        return dialog

    def test_smart_page_controls_and_dynamic_labels(self) -> None:
        dialog = self.make_dialog()
        titles = [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())]
        self.assertIn("智能", titles)
        self.assertFalse(dialog.unseen_check.isChecked())
        self.assertFalse(dialog.unseen_slider.isEnabled())
        self.assertEqual(dialog.unseen_slider.value(), 60)
        self.assertIn("60%", dialog.unseen_value.text())
        dialog.unseen_check.setChecked(True)
        self.assertTrue(dialog.unseen_slider.isEnabled())
        dialog.unseen_slider.setValue(100)
        self.assertIn("100%", dialog.unseen_value.text())
        self.assertIn("4 倍", dialog.unseen_model_label.text())
        self.assertFalse(dialog.auto_stop_check.isChecked())
        self.assertFalse(dialog.auto_stop_spin.isEnabled())
        self.assertEqual(dialog.auto_stop_spin.value(), 3)
        dialog.auto_stop_check.setChecked(True)
        self.assertTrue(dialog.auto_stop_spin.isEnabled())

    def test_search_row_click_applies_suggestion_without_saving(self) -> None:
        dialog = self.make_dialog()
        dialog.search_input.setText("光效调成柔和")
        self.app.processEvents()
        self.assertEqual(dialog.stack.currentIndex(), 1)
        self.assertIn("1", dialog.search_count_label.text())
        rows = [w for w in dialog.search_result_widgets if isinstance(w, QWidget)]
        self.assertTrue(rows)
        go_buttons = rows[0].findChildren(QPushButton)
        self.assertTrue(go_buttons)
        go_buttons[0].click()
        self.app.processEvents()
        self.assertEqual(dialog.stack.currentIndex(), 0)
        self.assertIs(dialog.tabs.currentWidget(), dialog._pages["effects"])
        self.assertEqual(dialog.fx_combo.currentData(), FX_SUBTLE)
        self.assertEqual(dialog.search_input.text(), "")
        self.assertEqual(self.cfg.get("fx_level"), FX_STANDARD)  # 未点保存不生效
        dialog._on_save()
        self.assertEqual(self.cfg.get("fx_level"), FX_SUBTLE)

    def test_search_for_count_and_empty_query(self) -> None:
        dialog = self.make_dialog()
        dialog.search_input.setText("把计数设成4")
        self.app.processEvents()
        rows = [w for w in dialog.search_result_widgets if isinstance(w, QWidget)]
        self.assertTrue(rows)
        rows[0].findChildren(QPushButton)[0].click()
        self.assertEqual(dialog.count_combo.currentData(), 4)
        self.assertIs(dialog.tabs.currentWidget(), dialog._pages["output"])
        dialog.search_input.setText("zzzz-no-such")
        self.app.processEvents()
        self.assertEqual(dialog.stack.currentIndex(), 1)
        labels = [w.text() for w in dialog.search_result_widgets if isinstance(w, QLabel)]
        self.assertTrue(any("没有找到" in text for text in labels))
        dialog.search_input.setText("")
        self.app.processEvents()
        self.assertEqual(dialog.stack.currentIndex(), 0)

    def test_reset_defaults_all_page_and_cancel(self) -> None:
        dialog = self.make_dialog()
        result = dialog.fx_combo.findData(FX_FANCY)
        dialog.fx_combo.setCurrentIndex(result)
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("light"))
        dialog.count_combo.setCurrentIndex(dialog.count_combo.findData(6))
        dialog.unseen_check.setChecked(True)
        dialog.auto_stop_check.setChecked(True)
        dialog.auto_stop_spin.setValue(9)

        dialog.tabs.setCurrentWidget(dialog._pages["interface"])
        dialog._ask_reset_choice = lambda: "page"
        dialog._on_reset_defaults()
        self.assertEqual(dialog.theme_combo.currentData(), DEFAULTS["theme"])
        self.assertEqual(dialog.accent_btn.text(), DEFAULTS["accent"])
        self.assertEqual(dialog.fx_combo.currentData(), FX_FANCY)  # 其它页不动
        self.assertEqual(dialog.count_combo.currentData(), 6)
        self.assertTrue(dialog.unseen_check.isChecked())

        dialog.tabs.setCurrentWidget(dialog._pages["smart"])
        dialog._ask_reset_choice = lambda: "page"
        dialog._on_reset_defaults()
        self.assertFalse(dialog.unseen_check.isChecked())
        self.assertEqual(dialog.unseen_slider.value(), DEFAULTS["smart_unseen_strength"])
        self.assertFalse(dialog.auto_stop_check.isChecked())
        self.assertEqual(dialog.auto_stop_spin.value(), DEFAULTS["smart_auto_stop_seconds"])
        self.assertEqual(dialog.fx_combo.currentData(), FX_FANCY)
        self.assertEqual(dialog.count_combo.currentData(), 6)

        dialog.count_combo.setCurrentIndex(dialog.count_combo.findData(7))
        dialog.tabs.setCurrentWidget(dialog._pages["output"])
        dialog._ask_reset_choice = lambda: "cancel"
        dialog._on_reset_defaults()
        self.assertEqual(dialog.count_combo.currentData(), 7)

        dialog._ask_reset_choice = lambda: "all"
        dialog._on_reset_defaults()
        self.assertEqual(dialog.count_combo.currentData(), DEFAULTS["count"])
        self.assertEqual(dialog.fx_combo.currentData(), DEFAULTS["fx_level"])
        self.assertEqual(dialog.theme_combo.currentData(), DEFAULTS["theme"])
        # 只改表单，保存后才写入配置并通知主窗口
        self.cfg.update({"count": 5, "fx_level": FX_FANCY})
        dialog._on_save()
        self.assertEqual(self.cfg.get("count"), DEFAULTS["count"])
        self.assertEqual(self.cfg.get("fx_level"), DEFAULTS["fx_level"])

    def test_saving_smart_settings_applies_to_main_window(self) -> None:
        received: list[bool] = []
        dialog = self.make_dialog()
        dialog.config_changed.connect(lambda: received.append(True))
        dialog.config_changed.connect(self.main.refresh_all)
        dialog.unseen_check.setChecked(True)
        dialog.unseen_slider.setValue(80)
        dialog.auto_stop_check.setChecked(True)
        dialog.auto_stop_spin.setValue(5)
        dialog._on_save()
        self.assertTrue(received)
        self.assertEqual(self.cfg.get("smart_unseen_enabled"), True)
        self.assertEqual(self.cfg.get("smart_unseen_strength"), 80)
        self.assertEqual(self.cfg.get("smart_auto_stop_enabled"), True)
        self.assertEqual(self.cfg.get("smart_auto_stop_seconds"), 5)
        policy = self.main._novelty_policy()
        self.assertIsNotNone(policy)
        self.assertAlmostEqual(policy.strength, 0.8)
        self.assertEqual(self.main._auto_stop_seconds(), 5)

        self.main.start()
        self.main._timer.stop()  # 测试里不让随机数字滚动抢占结果
        self.assertTrue(self.main._auto_stop_timer.isActive())
        self.assertEqual(self.main._auto_stop_timer.interval(), 5000)
        self.assertIn("5", self.main.status_label.text())
        self.assertEqual(len(self.main._history), 0)
        self.main._auto_stop_due()
        self.assertFalse(self.main._running)
        self.assertFalse(self.main._auto_stop_timer.isActive())
        self.assertEqual(len(self.main._history), 1)
        self.assertEqual(len(self.main._history[0][2]), self.cfg.get("count"))
        self.main.display.stop_animation()

    def test_every_literal_translation_key_in_new_ui_exists(self) -> None:
        sources = [
            PROJECT_ROOT / "rng" / "ui" / "settings.py",
            PROJECT_ROOT / "rng" / "ui" / "history_dialog.py",
            PROJECT_ROOT / "rng" / "ui" / "stats_dialog.py",
            PROJECT_ROOT / "rng" / "ui" / "charts.py",
        ]
        pattern = re.compile(r"""(?:self\.(?:_tr|t)\.tr|(?<![\w.])tr|self\._tr)\(\s*["']([a-z0-9_]+)["']""")
        for path in sources:
            text = path.read_text(encoding="utf-8")
            for key in pattern.findall(text):
                self.assertIn(key, STRINGS, f"{path.name}: {key}")
        new_keys = (
            "tab_smart", "label_smart_unseen", "label_smart_unseen_strength",
            "label_smart_auto_stop", "label_smart_auto_stop_seconds", "smart_unseen_desc",
            "smart_auto_stop_desc", "btn_restore_defaults", "reset_defaults_title",
            "reset_page_defaults", "reset_all_defaults", "settings_search_placeholder",
            "settings_search_count", "settings_search_empty", "stats_dialog_title",
            "chart_bar_title", "chart_pie_title", "stats_source_hint", "history_dialog_title",
            "history_clear", "history_undo", "history_search_placeholder", "btn_delete",
            "status_running_auto",
        )
        for key in new_keys:
            self.assertIn(key, STRINGS, key)
            for language in ("zh", "en"):
                self.assertTrue(STRINGS[key].get(language), f"{key}.{language}")


class MainWindowRound2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = app()
        self.tmp = make_temp_dir()
        self.windows: list[MainWindow] = []

    def tearDown(self) -> None:
        for window in self.windows:
            window._auto_stop_timer.stop()
            window._timer.stop()
            window.display.stop_animation()
            window.close()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_window(self, **overrides) -> MainWindow:
        cfg = Config(Path(self.tmp) / f"config-{len(self.windows)}.json")
        cfg.update({"sound_start": False, "sound_stop": False, **overrides})
        window = MainWindow(cfg)
        window.resize(900, 620)
        window.show()
        self.app.processEvents()
        self.windows.append(window)
        return window

    def test_result_buttons_live_in_glow_bar(self) -> None:
        window = self.make_window()
        self.assertEqual(
            window.fx_bar.buttons(),
            [window.start_btn, window.copy_btn, window.history_btn, window.stats_btn],
        )
        self.assertIs(window.fx_bar._stage, window.display)

    def test_unseen_weighting_receives_session_counts_and_respects_strength(self) -> None:
        window = self.make_window(
            smart_unseen_enabled=True, smart_unseen_strength=70, count=2,
            range_min=1, range_max=10, num_type="positive", unique=False,
        )
        calls: list[dict] = []
        original = window._engine.draw

        def spy(count, *, unique=False, novelty=None):
            calls.append({"count": count, "unique": unique, "novelty": novelty})
            return original(count, unique=unique, novelty=novelty)

        window._engine.draw = spy  # type: ignore[method-assign]
        window.start()
        window._timer.stop()
        window.stop()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["count"], 2)
        self.assertFalse(calls[0]["unique"])
        policy = calls[0]["novelty"]
        self.assertIsNotNone(policy)
        self.assertAlmostEqual(policy.strength, 0.7)
        self.assertEqual(dict(policy.seen_counts), {})
        first_values = set(window._history[0][2])
        self.assertEqual(window._counter, Counter(window._history[0][2]))

        window.start()
        window._timer.stop()
        window.stop()
        second_policy = calls[1]["novelty"]
        self.assertEqual(
            set(second_policy.seen_counts), first_values
        )
        self.assertTrue(all(c == 1 for c in second_policy.seen_counts.values()))

        window.config.set("smart_unseen_enabled", False)
        self.assertIsNone(window._novelty_policy())
        window.config.set("smart_unseen_enabled", True)
        window.config.set("smart_unseen_strength", 0)
        self.assertIsNone(window._novelty_policy())
        window.config.set("smart_unseen_strength", 250)
        self.assertAlmostEqual(window._novelty_policy().strength, 1.0)
        window.config.set("smart_unseen_strength", "bad")
        self.assertAlmostEqual(window._novelty_policy().strength, 0.6)
        window.display.stop_animation()

    def test_auto_stop_seconds_validation(self) -> None:
        window = self.make_window(smart_auto_stop_enabled=False)
        self.assertIsNone(window._auto_stop_seconds())
        window.config.set("smart_auto_stop_enabled", True)
        for raw, expected in ((5, 5), (0, 1), (999, 60), ("abc", 3), (None, 3), (7.8, 7)):
            window.config.set("smart_auto_stop_seconds", raw)
            self.assertEqual(window._auto_stop_seconds(), expected, raw)

    def test_history_changes_rebuild_counter_used_by_next_policy(self) -> None:
        window = self.make_window(smart_unseen_enabled=True)
        window._record([1, 2])
        window._record([2, 3])
        rows = window._history
        window._on_history_changed(rows[1:])
        self.assertEqual(len(window._history), 1)
        self.assertEqual(window._history[0][0], rows[1][0])
        self.assertEqual(window._counter, Counter({2: 1, 3: 1}))
        policy = window._novelty_policy()
        self.assertEqual(dict(policy.seen_counts), {2: 1, 3: 1})
        window._on_history_changed([])
        self.assertEqual(window._counter, Counter())
        self.assertEqual(dict(window._novelty_policy().seen_counts), {})

    def test_starting_with_auto_stop_off_keeps_timer_inactive(self) -> None:
        window = self.make_window(smart_auto_stop_enabled=False)
        window.start()
        window._timer.stop()
        self.assertFalse(window._auto_stop_timer.isActive())
        self.assertEqual(window.status_label.text(), window.i18n.tr("status_running"))
        window.stop()
        window.display.stop_animation()


if __name__ == "__main__":
    unittest.main()

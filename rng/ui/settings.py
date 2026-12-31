"""设置对话框：界面 / 特效 / 智能 / 输出 / 通知 五个标签页 + 设置检索 + 恢复默认。

顶部搜索框可以用关键词或一句简单的自然语言（例如「把光效调成柔和」「关闭自动更改输出」）
找到对应设置，并可携带解析出的目标值直接跳到对应控件；确认后仍需点击「保存」才会生效。
「恢复默认设置」支持恢复全部默认值或仅恢复当前标签页的默认值，同样需要保存才写入配置。
"""

from __future__ import annotations

import random

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from rng.config import DEFAULT_KEYS, DEFAULTS, Config
from rng.i18n import Translator
from rng.settings_search import SETTING_BY_ID, search_settings
from rng.ui.effects import (
    FX_DEFAULT,
    FX_FANCY,
    FX_OFF,
    FX_STANDARD,
    FX_SUBTLE,
    FxNumberLabel,
    FxStage,
    normalize_fx_level,
)

FX_LEVEL_OPTIONS = (
    (FX_OFF, "fx_off"),
    (FX_SUBTLE, "fx_subtle"),
    (FX_STANDARD, "fx_standard"),
    (FX_FANCY, "fx_fancy"),
)
FX_DESCRIPTION_KEYS = {
    FX_OFF: "fx_desc_off",
    FX_SUBTLE: "fx_desc_subtle",
    FX_STANDARD: "fx_desc_standard",
    FX_FANCY: "fx_desc_fancy",
}

TAB_TITLES = (
    ("interface", "tab_interface"),
    ("effects", "tab_effects"),
    ("smart", "tab_smart"),
    ("output", "tab_output"),
    ("notice", "tab_notice"),
)
PAGE_KEYS: dict[str, tuple[str, ...]] = {
    "interface": ("language", "theme", "accent", "opacity", "ui_font_size"),
    "effects": ("fx_level",),
    "smart": (
        "smart_unseen_enabled",
        "smart_unseen_strength",
        "smart_auto_stop_enabled",
        "smart_auto_stop_seconds",
    ),
    "output": (
        "num_type",
        "range_min",
        "range_max",
        "count",
        "result_font_size",
        "pair_symbol",
        "sequential",
        "interval_ms",
        "unique",
        "decimal_places",
        "random_source",
    ),
    "notice": ("sound_launch", "sound_start", "sound_stop"),
}
_BOOL_IDS = (
    "sequential",
    "unique",
    "smart_unseen_enabled",
    "smart_auto_stop_enabled",
    "sound_launch",
    "sound_start",
    "sound_stop",
)
_CHOICE_IDS = (
    "language",
    "theme",
    "num_type",
    "pair_symbol",
    "random_source",
)


class SettingsDialog(QDialog):
    """设置对话框；保存成功后发出 config_changed。"""

    config_changed = Signal()

    def __init__(self, config: Config, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.t = t
        self.setWindowTitle(t.tr("settings_title"))
        self.setMinimumWidth(500)
        self._accent = "#4f8cff"
        self._theme = "dark"
        self._preview_rolling = False
        self._preview_rng = random.Random()
        self._preview_tick_timer = QTimer(self)
        self._preview_tick_timer.setInterval(90)
        self._preview_tick_timer.timeout.connect(self._preview_tick)
        self._preview_auto_stop = QTimer(self)
        self._preview_auto_stop.setSingleShot(True)
        self._preview_auto_stop.setInterval(2000)
        self._preview_auto_stop.timeout.connect(self._preview_stop_roll)

        self._build()
        self._load()
        self._on_type_changed()  # 初始化范围输入框的小数位数
        self._on_fx_changed()
        self._sync_smart_ui()
        self.finished.connect(self._cleanup_preview)

    # ------------------------------------------------------------------ 构建

    def _build(self) -> None:
        self.tabs = QTabWidget()
        self._pages: dict[str, QWidget] = {}
        builders = {
            "interface": self._build_interface,
            "effects": self._build_effects,
            "smart": self._build_smart,
            "output": self._build_output,
            "notice": self._build_notice,
        }
        for key, title_key in TAB_TITLES:
            page = builders[key]()
            self._pages[key] = page
            self.tabs.addTab(page, self.t.tr(title_key))
        self._build_targets()

        # 顶部搜索框 + 设置页 / 搜索结果两个页面
        self.search_input = QLineEdit()
        self.search_input.setObjectName("settingsSearch")
        self.search_input.setPlaceholderText(self.t.tr("settings_search_placeholder"))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)

        search_page = QWidget()
        search_layout = QVBoxLayout(search_page)
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(8)
        self.search_count_label = QLabel("")
        self.search_count_label.setObjectName("status")
        self.search_count_label.setWordWrap(True)
        search_layout.addWidget(self.search_count_label)
        search_scroll = QScrollArea()
        search_scroll.setWidgetResizable(True)
        search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        search_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        search_container = QWidget()
        search_container.setObjectName("searchResults")
        self._search_rows_layout = QVBoxLayout(search_container)
        self._search_rows_layout.setContentsMargins(0, 2, 6, 2)
        self._search_rows_layout.setSpacing(8)
        search_scroll.setWidget(search_container)
        search_layout.addWidget(search_scroll, 1)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.tabs)
        self.stack.addWidget(search_page)
        self.stack.setCurrentIndex(0)
        self.search_result_widgets: list[QWidget] = []

        self._search_hint = QLabel(self.t.tr("settings_search_hint"))
        self._search_hint.setObjectName("status")
        self._search_hint.setWordWrap(True)

        save_btn = QPushButton(self.t.tr("btn_save"))
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._on_save)
        cancel_btn = QPushButton(self.t.tr("btn_cancel"))
        cancel_btn.clicked.connect(self.reject)
        self.reset_btn = QPushButton(self.t.tr("btn_restore_defaults"))
        self.reset_btn.setObjectName("ghostButton")
        self.reset_btn.clicked.connect(self._on_reset_defaults)

        buttons = QHBoxLayout()
        buttons.addWidget(self.reset_btn)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.search_input)
        root.addWidget(self._search_hint)
        root.addWidget(self.stack, 1)
        root.addLayout(buttons)

    def _build_interface(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem(self.t.tr("language_zh"), "zh")
        self.lang_combo.addItem(self.t.tr("language_en"), "en")
        form.addRow(self.t.tr("label_language"), self.lang_combo)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(self.t.tr("theme_dark"), "dark")
        self.theme_combo.addItem(self.t.tr("theme_light"), "light")
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        form.addRow(self.t.tr("label_theme"), self.theme_combo)

        self.accent_btn = QPushButton()
        self.accent_btn.clicked.connect(self._pick_accent)
        form.addRow(self.t.tr("label_accent"), self.accent_btn)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setValue(100)
        self.opacity_label = QLabel()
        row = QHBoxLayout()
        row.addWidget(self.opacity_slider)
        row.addWidget(self.opacity_label)
        form.addRow(self.t.tr("label_opacity"), row)
        self.opacity_slider.valueChanged.connect(
            lambda v: self.opacity_label.setText(f"{v}%")
        )

        self.ui_font_spin = QSpinBox()
        self.ui_font_spin.setRange(10, 24)
        self.ui_font_spin.setSuffix(" px")
        form.addRow(self.t.tr("label_ui_font_size"), self.ui_font_spin)
        return page

    def _build_effects(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.fx_combo = QComboBox()
        for level, key in FX_LEVEL_OPTIONS:
            self.fx_combo.addItem(self.t.tr(key), level)
        self.fx_combo.currentIndexChanged.connect(self._on_fx_changed)
        form.addRow(self.t.tr("label_fx_level"), self.fx_combo)
        root.addLayout(form)

        self.fx_desc = QLabel()
        self.fx_desc.setObjectName("status")
        self.fx_desc.setWordWrap(True)
        self.fx_desc.setMinimumHeight(42)
        root.addWidget(self.fx_desc)

        # 实时预览：与主窗口使用同一个 FxStage，所见即所得
        self.fx_preview = FxStage(level=FX_DEFAULT, accent=self._accent, theme_name=self._theme)
        self.fx_preview.setMinimumHeight(170)
        self.fx_preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        preview_layout = QHBoxLayout(self.fx_preview)
        preview_layout.setContentsMargins(18, 12, 18, 12)
        preview_layout.setSpacing(8)
        self.fx_preview_labels: list[FxNumberLabel] = []
        for sample in ("23", "41", "8"):
            label = FxNumberLabel(sample)
            label.setObjectName("fxPreviewNumber")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            label.setMinimumSize(24, 24)
            # 用标签自己的样式表指定字号，避免被全局 QWidget 规则覆盖
            label.setStyleSheet("font-size: 40px; font-weight: 800;")
            preview_layout.addWidget(label, 1)
            self.fx_preview_labels.append(label)
        self.fx_preview.set_labels(self.fx_preview_labels)
        root.addWidget(self.fx_preview, 1)

        preview_row = QHBoxLayout()
        self.fx_preview_btn = QPushButton(self.t.tr("fx_preview"))
        self.fx_preview_btn.clicked.connect(self._on_preview_clicked)
        preview_row.addWidget(self.fx_preview_btn)
        preview_row.addStretch(1)
        root.addLayout(preview_row)

        hint = QLabel(self.t.tr("fx_preview_hint"))
        hint.setObjectName("status")
        hint.setWordWrap(True)
        root.addWidget(hint)
        return page

    def _build_smart(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(8)

        section = QLabel(self.t.tr("smart_section_unseen"))
        section.setObjectName("sectionTitle")
        root.addWidget(section)
        self.unseen_check = QCheckBox(self.t.tr("label_smart_unseen"))
        root.addWidget(self.unseen_check)
        unseen_desc = QLabel(self.t.tr("smart_unseen_desc"))
        unseen_desc.setObjectName("status")
        unseen_desc.setWordWrap(True)
        root.addWidget(unseen_desc)

        strength_label = QLabel(self.t.tr("label_smart_unseen_strength"))
        strength_label.setObjectName("fieldLabel")
        root.addWidget(strength_label)
        strength_row = QHBoxLayout()
        self.unseen_slider = QSlider(Qt.Orientation.Horizontal)
        self.unseen_slider.setRange(0, 100)
        self.unseen_slider.setSingleStep(5)
        self.unseen_slider.setPageStep(10)
        self.unseen_slider.setValue(60)
        self.unseen_value = QLabel("60%")
        strength_row.addWidget(self.unseen_slider, 1)
        strength_row.addWidget(self.unseen_value)
        root.addLayout(strength_row)
        self.unseen_model_label = QLabel("")
        self.unseen_model_label.setObjectName("status")
        self.unseen_model_label.setWordWrap(True)
        root.addWidget(self.unseen_model_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setObjectName("separator")
        root.addSpacing(4)
        root.addWidget(separator)
        root.addSpacing(4)

        section2 = QLabel(self.t.tr("smart_section_autostop"))
        section2.setObjectName("sectionTitle")
        root.addWidget(section2)
        self.auto_stop_check = QCheckBox(self.t.tr("label_smart_auto_stop"))
        root.addWidget(self.auto_stop_check)
        auto_desc = QLabel(self.t.tr("smart_auto_stop_desc"))
        auto_desc.setObjectName("status")
        auto_desc.setWordWrap(True)
        root.addWidget(auto_desc)
        seconds_row = QHBoxLayout()
        seconds_label = QLabel(self.t.tr("label_smart_auto_stop_seconds"))
        seconds_label.setObjectName("fieldLabel")
        self.auto_stop_spin = QSpinBox()
        self.auto_stop_spin.setRange(1, 60)
        self.auto_stop_spin.setSuffix(f" {self.t.tr('unit_seconds')}")
        self.auto_stop_spin.setMinimumWidth(120)
        seconds_row.addWidget(seconds_label)
        seconds_row.addWidget(self.auto_stop_spin)
        seconds_row.addStretch(1)
        root.addLayout(seconds_row)

        scope_note = QLabel(self.t.tr("smart_scope_note"))
        scope_note.setObjectName("status")
        scope_note.setWordWrap(True)
        root.addSpacing(4)
        root.addWidget(scope_note)
        root.addStretch(1)

        self.unseen_check.toggled.connect(self._sync_smart_ui)
        self.unseen_slider.valueChanged.connect(self._sync_smart_ui)
        self.auto_stop_check.toggled.connect(self._sync_smart_ui)
        return page

    def _build_output(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        self.type_combo = QComboBox()
        self.type_combo.addItem(self.t.tr("type_rational"), "rational")
        self.type_combo.addItem(self.t.tr("type_positive"), "positive")
        self.type_combo.addItem(self.t.tr("type_integer"), "integer")
        self.type_combo.addItem(self.t.tr("type_decimal"), "decimal")
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        form.addRow(self.t.tr("label_num_type"), self.type_combo)

        self.min_spin = QDoubleSpinBox()
        self.min_spin.setRange(-1_000_000_000, 1_000_000_000)
        self.max_spin = QDoubleSpinBox()
        self.max_spin.setRange(-1_000_000_000, 1_000_000_000)
        range_row = QHBoxLayout()
        range_row.addWidget(self.min_spin)
        range_row.addWidget(QLabel("—"))
        range_row.addWidget(self.max_spin)
        form.addRow(self.t.tr("label_range"), range_row)

        self.count_combo = QComboBox()
        for n in range(1, 9):
            self.count_combo.addItem(str(n), n)
        form.addRow(self.t.tr("label_count"), self.count_combo)

        self.result_font_spin = QSpinBox()
        self.result_font_spin.setRange(24, 160)
        self.result_font_spin.setSuffix(" px")
        form.addRow(self.t.tr("label_result_font_size"), self.result_font_spin)

        self.pair_combo = QComboBox()
        self.pair_combo.addItem(self.t.tr("pair_none"), "none")
        self.pair_combo.addItem(self.t.tr("pair_plus"), "plus")
        self.pair_combo.addItem(self.t.tr("pair_times"), "times")
        form.addRow(self.t.tr("label_pair_symbol"), self.pair_combo)

        self.sequential_check = QCheckBox(self.t.tr("label_sequential"))
        form.addRow("", self.sequential_check)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(10, 1000)
        self.interval_spin.setSingleStep(10)
        self.interval_spin.setSuffix(" ms")
        form.addRow(self.t.tr("label_interval"), self.interval_spin)

        self.unique_check = QCheckBox(self.t.tr("label_unique"))
        self.unique_check.setChecked(True)
        form.addRow("", self.unique_check)

        self.places_spin = QSpinBox()
        self.places_spin.setRange(1, 6)
        form.addRow(self.t.tr("label_decimal_places"), self.places_spin)

        self.source_combo = QComboBox()
        self.source_combo.addItem(self.t.tr("source_pseudo"), "pseudo")
        self.source_combo.addItem(self.t.tr("source_crypto"), "crypto")
        form.addRow(self.t.tr("label_random_source"), self.source_combo)
        return page

    def _build_notice(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.launch_check = QCheckBox(self.t.tr("label_sound_launch"))
        self.start_check = QCheckBox(self.t.tr("label_sound_start"))
        self.stop_check = QCheckBox(self.t.tr("label_sound_stop"))
        form.addRow(self.launch_check)
        form.addRow(self.start_check)
        form.addRow(self.stop_check)
        return page

    def _build_targets(self) -> None:
        """设置项 id → 控件，用于搜索结果跳转、当前值展示与默认值写入。"""
        self._targets: dict[str, QWidget] = {
            "language": self.lang_combo,
            "theme": self.theme_combo,
            "accent": self.accent_btn,
            "opacity": self.opacity_slider,
            "ui_font_size": self.ui_font_spin,
            "fx_level": self.fx_combo,
            "smart_unseen_enabled": self.unseen_check,
            "smart_unseen_strength": self.unseen_slider,
            "smart_auto_stop_enabled": self.auto_stop_check,
            "smart_auto_stop_seconds": self.auto_stop_spin,
            "num_type": self.type_combo,
            "range_min": self.min_spin,
            "range_max": self.max_spin,
            "count": self.count_combo,
            "result_font_size": self.result_font_spin,
            "pair_symbol": self.pair_combo,
            "sequential": self.sequential_check,
            "interval_ms": self.interval_spin,
            "unique": self.unique_check,
            "decimal_places": self.places_spin,
            "random_source": self.source_combo,
            "sound_launch": self.launch_check,
            "sound_start": self.start_check,
            "sound_stop": self.stop_check,
        }

    # ------------------------------------------------------------------ 行为

    def _pick_accent(self) -> None:
        current = QColorDialog.getColor(QColor(self._accent), self, self.t.tr("label_accent"))
        if current.isValid():
            self._set_accent_swatch(current.name())

    def _set_accent_swatch(self, color: str) -> None:
        parsed = QColor(str(color))
        name = parsed.name() if parsed.isValid() else "#4f8cff"
        self._accent = name
        self.accent_btn.setText(name)
        self.accent_btn.setStyleSheet(
            f"background: {name}; color: #ffffff; border: none; border-radius: 6px; padding: 8px 16px;"
        )
        self._refresh_preview_style()

    def _on_theme_changed(self, *_args) -> None:
        self._theme = str(self.theme_combo.currentData() or "dark")
        self._refresh_preview_style()

    # ------------------------------------------------------------------ 特效预览

    def _fx_level(self) -> int:
        return normalize_fx_level(self.fx_combo.currentData())

    def _on_fx_changed(self, *_args) -> None:
        level = self._fx_level()
        self.fx_desc.setText(self.t.tr(FX_DESCRIPTION_KEYS[level]))
        if hasattr(self, "fx_preview"):
            self.fx_preview.set_style(level, self._accent, self._theme)
            self.fx_preview_btn.setEnabled(level != FX_OFF)
            if level == FX_OFF and self._preview_rolling:
                self._preview_stop_roll()

    def _refresh_preview_style(self) -> None:
        if hasattr(self, "fx_preview"):
            self.fx_preview.set_style(self._fx_level(), self._accent, self._theme)

    def _on_preview_clicked(self) -> None:
        if self._preview_rolling:
            self._preview_stop_roll()
        else:
            self._start_preview_roll()

    def _start_preview_roll(self) -> None:
        if self._fx_level() == FX_OFF:
            return
        self.fx_preview.start_effects()
        self._preview_rolling = True
        self._preview_tick()
        self._preview_tick_timer.start()
        self._preview_auto_stop.start()
        self.fx_preview_btn.setText(self.t.tr("fx_preview_stop"))

    def _preview_tick(self) -> None:
        if not self._preview_rolling:
            return
        for label in self.fx_preview_labels:
            label.setText(str(self._preview_rng.randint(0, 99)))

    def _preview_stop_roll(self) -> None:
        """手动或自动定格预览：保留最后一组数字并播放停止特效。"""
        self._preview_auto_stop.stop()
        self._preview_tick_timer.stop()
        was_rolling = self._preview_rolling
        self._preview_rolling = False
        if was_rolling:
            self.fx_preview.stop_effects()
        self.fx_preview_btn.setText(self.t.tr("fx_preview"))

    def _cleanup_preview(self, *_args) -> None:
        """对话框关闭后停止全部预览定时器，避免后台空转。"""
        self._preview_auto_stop.stop()
        self._preview_tick_timer.stop()
        self._preview_rolling = False
        self.fx_preview.stop_animation()

    # ------------------------------------------------------------------ 智能

    def _sync_smart_ui(self, *_args) -> None:
        enabled = self.unseen_check.isChecked()
        self.unseen_slider.setEnabled(enabled)
        self.unseen_value.setEnabled(enabled)
        value = self.unseen_slider.value()
        self.unseen_value.setText(f"{value}%")
        factor = 1.0 + 3.0 * value / 100.0
        self.unseen_model_label.setText(
            self.t.tr("smart_unseen_formula").format(ratio=f"{factor:.2f}".rstrip("0").rstrip("."))
        )
        self.auto_stop_spin.setEnabled(self.auto_stop_check.isChecked())

    # ------------------------------------------------------------------ 设置检索

    def _on_search_changed(self, text: str = "") -> None:
        query = text.strip()
        self._search_hint.setVisible(not query)
        if not query:
            self._clear_search_rows()
            self.stack.setCurrentIndex(0)
            return
        self.stack.setCurrentIndex(1)
        self._run_search(query)

    def _clear_search_rows(self) -> None:
        while self._search_rows_layout.count():
            item = self._search_rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.search_result_widgets = []

    def _current_value_text(self, entry_id: str) -> str:
        if entry_id == "accent":
            return self._accent
        if entry_id in _BOOL_IDS:
            checked = bool(self._targets[entry_id].isChecked())
            return self.t.tr("toggle_on" if checked else "toggle_off")
        if entry_id in _CHOICE_IDS:
            combo = self._targets[entry_id]
            assert isinstance(combo, QComboBox)
            return combo.currentText()
        if entry_id == "opacity":
            return f"{self.opacity_slider.value()}%"
        if entry_id in ("ui_font_size", "result_font_size"):
            return f"{self._targets[entry_id].value()} px"
        if entry_id == "interval_ms":
            return f"{self.interval_spin.value()} ms"
        if entry_id == "decimal_places":
            return str(self.places_spin.value())
        if entry_id == "count":
            return self.count_combo.currentText()
        if entry_id == "smart_unseen_strength":
            return f"{self.unseen_slider.value()}%"
        if entry_id == "smart_auto_stop_seconds":
            return f"{self.auto_stop_spin.value()} {self.t.tr('unit_seconds')}"
        if entry_id == "fx_level":
            return self.t.tr(FX_LEVEL_OPTIONS[self._fx_level()][1])
        if entry_id in ("range_min", "range_max"):
            spin = self._targets[entry_id]
            assert isinstance(spin, QDoubleSpinBox)
            value = float(spin.value())
            return str(int(value)) if value.is_integer() else f"{value:g}"
        return ""

    def _suggested_text(self, entry_id: str, value: object) -> str:
        if isinstance(value, bool):
            return self.t.tr("toggle_on" if value else "toggle_off")
        if entry_id == "fx_level":
            return self.t.tr(dict(FX_LEVEL_OPTIONS).get(int(value), "fx_standard"))
        if entry_id == "theme":
            return self.t.tr("theme_light" if value == "light" else "theme_dark")
        if entry_id == "language":
            return self.t.tr("language_en" if value == "en" else "language_zh")
        if entry_id == "num_type":
            return self.t.tr({"rational": "type_rational", "positive": "type_positive",
                              "integer": "type_integer", "decimal": "type_decimal"}.get(str(value), "type_positive"))
        if entry_id == "pair_symbol":
            return self.t.tr({"none": "pair_none", "plus": "pair_plus", "times": "pair_times"}.get(str(value), "pair_none"))
        if entry_id == "random_source":
            return self.t.tr("source_crypto" if value == "crypto" else "source_pseudo")
        if entry_id == "accent":
            return str(value)
        if entry_id in ("opacity", "smart_unseen_strength"):
            return f"{value}%"
        if entry_id == "smart_auto_stop_seconds":
            return f"{value} {self.t.tr('unit_seconds')}"
        if entry_id in ("ui_font_size", "result_font_size"):
            return f"{value} px"
        if entry_id == "interval_ms":
            return f"{value} ms"
        return str(value)

    def _run_search(self, query: str) -> None:
        self._clear_search_rows()
        matches = search_settings(query, language=self.t.language)
        self.search_count_label.setText(self.t.tr("settings_search_count").format(count=len(matches)))
        if not matches:
            empty = QLabel(self.t.tr("settings_search_empty").format(query=query))
            empty.setObjectName("emptyTitle")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            self._search_rows_layout.addSpacing(24)
            self._search_rows_layout.addWidget(empty)
            self._search_rows_layout.addStretch(1)
            self.search_result_widgets.append(empty)
            return
        tab_title_by_key = {key: self.t.tr(title_key) for key, title_key in TAB_TITLES}
        for match in matches:
            entry = match.entry
            row = QFrame()
            row.setObjectName("searchResultRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 9, 12, 9)
            row_layout.setSpacing(10)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            title = QLabel(entry.label(self.t.language))
            title.setObjectName("searchResultTitle")
            path = QLabel(f"{tab_title_by_key.get(entry.tab, entry.tab)} · {entry.id}")
            path.setObjectName("status")
            texts.addWidget(title)
            texts.addWidget(path)
            row_layout.addLayout(texts, 1)

            value_box = QVBoxLayout()
            value_box.setSpacing(2)
            current = QLabel(self.t.tr("settings_search_current").format(value=self._current_value_text(entry.id)))
            current.setObjectName("status")
            current.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value_box.addWidget(current)
            if match.value is not None:
                suggestion = QLabel(
                    self.t.tr("settings_search_suggest").format(value=self._suggested_text(entry.id, match.value))
                )
                suggestion.setObjectName("searchSuggest")
                suggestion.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                value_box.addWidget(suggestion)
            row_layout.addLayout(value_box)

            go_btn = QPushButton(self.t.tr("settings_search_go"))
            go_btn.setObjectName("smallButton")
            go_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            go_btn.clicked.connect(
                lambda _checked=False, eid=entry.id, val=match.value: self._jump_to(eid, val)
            )
            row_layout.addWidget(go_btn, 0, Qt.AlignmentFlag.AlignVCenter)
            self.search_result_widgets.append(row)
            self._search_rows_layout.addWidget(row)
        self._search_rows_layout.addStretch(1)

    def _apply_setting_value(self, entry_id: str, value: object) -> None:
        """把搜索解析出的建议值写进对应控件（只改表单，不保存、不写配置）。"""
        target = self._targets.get(entry_id)
        if target is None or value is None:
            return
        if isinstance(target, QComboBox):
            index = target.findData(value)
            if index >= 0:
                target.setCurrentIndex(index)
        elif isinstance(target, QCheckBox):
            target.setChecked(bool(value))
        elif isinstance(target, QSlider):
            try:
                target.setValue(int(round(float(value))))
            except (TypeError, ValueError):
                pass
        elif isinstance(target, (QSpinBox, QDoubleSpinBox)):
            try:
                target.setValue(float(value))
            except (TypeError, ValueError):
                pass
        elif target is self.accent_btn:
            self._set_accent_swatch(str(value))
        if entry_id in ("smart_unseen_enabled", "smart_unseen_strength", "smart_auto_stop_enabled"):
            self._sync_smart_ui()

    def _jump_to(self, entry_id: str, suggested: object | None = None) -> None:
        entry = SETTING_BY_ID.get(entry_id)
        entry_tab = entry.tab if entry is not None else "interface"
        page = self._pages.get(entry_tab)
        if page is not None:
            self.tabs.setCurrentWidget(page)
        if suggested is not None:
            self._apply_setting_value(entry_id, suggested)
        self.stack.setCurrentIndex(0)
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self._search_hint.setVisible(True)
        self._clear_search_rows()
        target = self._targets.get(entry_id)
        if target is not None:
            target.setFocus(Qt.FocusReason.OtherFocusReason)
            if isinstance(target, QComboBox):
                target.showPopup()
        self._flash_target(target)

    def _flash_target(self, target: QWidget | None) -> None:
        """短暂高亮被跳转到的控件，帮用户一眼找到它。"""
        if target is None or target is self.accent_btn:
            return
        original = target.styleSheet()

        def apply(style: str) -> None:
            try:
                target.setStyleSheet(style)
            except RuntimeError:
                pass

        apply(original + f" outline: 2px solid {self._accent};")
        QTimer.singleShot(900, lambda: apply(original))

    # ------------------------------------------------------------------ 恢复默认值

    def _ask_reset_choice(self) -> str:
        box = QMessageBox(self)
        box.setWindowTitle(self.t.tr("reset_defaults_title"))
        box.setText(self.t.tr("reset_defaults_text"))
        box.setInformativeText(self.t.tr("reset_defaults_info"))
        all_btn = box.addButton(self.t.tr("reset_all_defaults"), QMessageBox.ButtonRole.AcceptRole)
        page_btn = box.addButton(self.t.tr("reset_page_defaults"), QMessageBox.ButtonRole.ActionRole)
        cancel_btn = box.addButton(self.t.tr("btn_cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is all_btn:
            return "all"
        if clicked is page_btn:
            return "page"
        return "cancel"

    def _on_reset_defaults(self) -> None:
        choice = self._ask_reset_choice()
        if choice in ("all", "page"):
            self.apply_defaults(choice)

    def apply_defaults(self, scope: str) -> None:
        """把全部或当前标签页的默认值写入表单（不保存；保存后才应用到主窗口）。"""
        if scope == "all":
            values = {key: DEFAULTS[key] for key in DEFAULT_KEYS}
        elif scope == "page":
            current = self.tabs.currentWidget()
            page_key = next((key for key, page in self._pages.items() if page is current), "interface")
            values = {key: DEFAULTS[key] for key in PAGE_KEYS.get(page_key, ())}
        else:
            return
        self._apply_values(values)

    # ------------------------------------------------------------------ 载入 / 保存

    def _apply_values(self, values: dict) -> None:
        def set_combo(combo: QComboBox, value) -> None:
            index = combo.findData(value)
            combo.setCurrentIndex(index if index >= 0 else 0)

        # 只写入 values 中出现的键：整页恢复默认时，其它标签页的控件保持原样。
        if "language" in values:
            set_combo(self.lang_combo, values["language"])
        if "theme" in values:
            set_combo(self.theme_combo, values["theme"])
        if "accent" in values:
            self._set_accent_swatch(str(values["accent"]))
        if "opacity" in values:
            try:
                opacity = max(30, min(100, int(values["opacity"])))
            except (TypeError, ValueError):
                opacity = DEFAULTS["opacity"]
            self.opacity_slider.setValue(opacity)
            self.opacity_label.setText(f"{opacity}%")
        if "ui_font_size" in values:
            self.ui_font_spin.setValue(int(values["ui_font_size"]))
        if "fx_level" in values:
            set_combo(self.fx_combo, normalize_fx_level(values["fx_level"]))

        if "num_type" in values:
            set_combo(self.type_combo, values["num_type"])
        if "range_min" in values:
            self.min_spin.setValue(float(values["range_min"]))
        if "range_max" in values:
            self.max_spin.setValue(float(values["range_max"]))
        if "count" in values:
            set_combo(self.count_combo, int(values["count"]))
        if "result_font_size" in values:
            self.result_font_spin.setValue(int(values["result_font_size"]))
        if "pair_symbol" in values:
            set_combo(self.pair_combo, values["pair_symbol"])
        if "sequential" in values:
            self.sequential_check.setChecked(bool(values["sequential"]))
        if "interval_ms" in values:
            self.interval_spin.setValue(int(values["interval_ms"]))
        if "unique" in values:
            self.unique_check.setChecked(bool(values["unique"]))
        if "decimal_places" in values:
            self.places_spin.setValue(int(values["decimal_places"]))
        if "random_source" in values:
            set_combo(self.source_combo, values["random_source"])

        if "sound_launch" in values:
            self.launch_check.setChecked(bool(values["sound_launch"]))
        if "sound_start" in values:
            self.start_check.setChecked(bool(values["sound_start"]))
        if "sound_stop" in values:
            self.stop_check.setChecked(bool(values["sound_stop"]))

        if "smart_unseen_enabled" in values:
            self.unseen_check.setChecked(bool(values["smart_unseen_enabled"]))
        if "smart_unseen_strength" in values:
            try:
                strength = max(0, min(100, int(values["smart_unseen_strength"])))
            except (TypeError, ValueError):
                strength = DEFAULTS["smart_unseen_strength"]
            self.unseen_slider.setValue(strength)
        if "smart_auto_stop_enabled" in values:
            self.auto_stop_check.setChecked(bool(values["smart_auto_stop_enabled"]))
        if "smart_auto_stop_seconds" in values:
            try:
                seconds = max(1, min(60, int(values["smart_auto_stop_seconds"])))
            except (TypeError, ValueError):
                seconds = DEFAULTS["smart_auto_stop_seconds"]
            self.auto_stop_spin.setValue(seconds)

        self._on_theme_changed()
        self._on_fx_changed()
        self._sync_smart_ui()

    def _load(self) -> None:
        self._apply_values({**DEFAULTS, **dict(self.config.data)})

    def _on_type_changed(self) -> None:
        """整数类型范围输入框不显示小数位。"""
        kind = self.type_combo.currentData()
        decimals = 2 if kind in ("decimal", "rational") else 0
        self.min_spin.setDecimals(decimals)
        self.max_spin.setDecimals(decimals)
        self.places_spin.setEnabled(kind == "decimal")

    def _on_save(self) -> None:
        if self.min_spin.value() > self.max_spin.value():
            QMessageBox.warning(self, self.t.tr("error_title"), self.t.tr("error_range_order"))
            return

        self.config.update({
            "language": self.lang_combo.currentData(),
            "theme": self.theme_combo.currentData(),
            "accent": self._accent,
            "fx_level": self._fx_level(),
            "smart_unseen_enabled": self.unseen_check.isChecked(),
            "smart_unseen_strength": self.unseen_slider.value(),
            "smart_auto_stop_enabled": self.auto_stop_check.isChecked(),
            "smart_auto_stop_seconds": self.auto_stop_spin.value(),
            "opacity": self.opacity_slider.value(),
            "num_type": self.type_combo.currentData(),
            "range_min": self.min_spin.value(),
            "range_max": self.max_spin.value(),
            "count": self.count_combo.currentData(),
            "result_font_size": self.result_font_spin.value(),
            "pair_symbol": self.pair_combo.currentData(),
            "sequential": self.sequential_check.isChecked(),
            "interval_ms": self.interval_spin.value(),
            "unique": self.unique_check.isChecked(),
            "decimal_places": self.places_spin.value(),
            "random_source": self.source_combo.currentData(),
            "ui_font_size": self.ui_font_spin.value(),
            "sound_launch": self.launch_check.isChecked(),
            "sound_start": self.start_check.isChecked(),
            "sound_stop": self.stop_check.isChecked(),
        })
        self.config_changed.emit()
        self.accept()

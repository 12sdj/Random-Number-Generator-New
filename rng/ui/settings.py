"""设置对话框：界面 / 输出 / 通知 三个标签页。

原程序把同一套设置界面在 `setting()` 主窗口和四个子页里各写了一遍，
这里合并为一个带标签页的对话框，保存时校验并发出 `config_changed` 信号。
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from rng.config import Config
from rng.i18n import Translator


class SettingsDialog(QDialog):
    """设置对话框；保存成功后发出 config_changed。"""

    config_changed = Signal()

    def __init__(self, config: Config, t: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.t = t
        self.setWindowTitle(t.tr("settings_title"))
        self.setMinimumWidth(420)

        self._build()
        self._load()
        self._on_type_changed()  # 初始化范围输入框的小数位数

    # ------------------------------------------------------------------ 构建

    def _build(self) -> None:
        tabs = QTabWidget()
        tabs.addTab(self._build_interface(), self.t.tr("tab_interface"))
        tabs.addTab(self._build_output(), self.t.tr("tab_output"))
        tabs.addTab(self._build_notice(), self.t.tr("tab_notice"))

        save_btn = QPushButton(self.t.tr("btn_save"))
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._on_save)
        cancel_btn = QPushButton(self.t.tr("btn_cancel"))
        cancel_btn.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)

        root = QVBoxLayout(self)
        root.addWidget(tabs)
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

    # ------------------------------------------------------------------ 行为

    def _pick_accent(self) -> None:
        current = QColorDialog.getColor()
        if current.isValid():
            self._set_accent_swatch(current.name())

    def _set_accent_swatch(self, color: str) -> None:
        self.accent_btn.setText(color)
        self.accent_btn.setStyleSheet(
            f"background: {color}; color: #ffffff; border: none; border-radius: 6px; padding: 8px 16px;"
        )

    def _load(self) -> None:
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.config.get("language"))))
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(self.config.get("theme"))))
        self._set_accent_swatch(self.config.get("accent"))
        self.opacity_slider.setValue(int(self.config.get("opacity")))
        self.opacity_label.setText(f"{int(self.config.get('opacity'))}%")
        self.ui_font_spin.setValue(int(self.config.get("ui_font_size")))

        self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(self.config.get("num_type"))))
        self.min_spin.setValue(float(self.config.get("range_min")))
        self.max_spin.setValue(float(self.config.get("range_max")))
        self.count_combo.setCurrentIndex(max(0, self.count_combo.findData(int(self.config.get("count")))))
        self.result_font_spin.setValue(int(self.config.get("result_font_size")))
        self.pair_combo.setCurrentIndex(max(0, self.pair_combo.findData(self.config.get("pair_symbol"))))
        self.sequential_check.setChecked(bool(self.config.get("sequential")))
        self.interval_spin.setValue(int(self.config.get("interval_ms")))
        self.unique_check.setChecked(bool(self.config.get("unique")))
        self.places_spin.setValue(int(self.config.get("decimal_places")))
        self.source_combo.setCurrentIndex(max(0, self.source_combo.findData(self.config.get("random_source"))))

        self.launch_check.setChecked(bool(self.config.get("sound_launch")))
        self.start_check.setChecked(bool(self.config.get("sound_start")))
        self.stop_check.setChecked(bool(self.config.get("sound_stop")))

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
            "accent": self.accent_btn.text(),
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

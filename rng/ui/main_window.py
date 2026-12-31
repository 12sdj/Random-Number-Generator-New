"""主窗口：数字显示、开始/停止控制、菜单、快捷键与历史统计。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QFont, QFontMetrics, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rng import theme
from rng.config import Config
from rng.engine import EngineConfig, NoveltyPolicy, RandomEngine
from rng.i18n import Translator
from rng.ui.effects import (
    FX_FANCY,
    FX_OFF,
    FX_STANDARD,
    FX_SUBTLE,
    ButtonLightOverlay,
    FxGlowBar,
    FxNumberLabel,
    FxStage,
    normalize_fx_level,
)
from rng.ui.history_dialog import HistoryDialog, normalise_row
from rng.ui.settings import SettingsDialog
from rng.ui.stats_dialog import StatsDialog
from rng.ui.tools import CanvasWindow, ClockWindow, PerfWindow

MAX_HISTORY = 100
FX_MENU_LEVELS = (
    (FX_OFF, "fx_off"),
    (FX_SUBTLE, "fx_subtle"),
    (FX_STANDARD, "fx_standard"),
    (FX_FANCY, "fx_fancy"),
)


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.config = config
        self.i18n = Translator(config.get("language"))

        self._running = False
        self._seq = 0
        self._disable_close = False
        self._history: list[tuple[str, str, list[int | float]]] = []
        self._counter: Counter = Counter()
        self._windows: dict[str, QWidget] = {}
        self._last_values: list[int | float] = []
        self._history_dialog: HistoryDialog | None = None

        self._engine = RandomEngine(
            EngineConfig(
                num_type=config.get("num_type"),
                range_min=float(config.get("range_min")),
                range_max=float(config.get("range_max")),
                decimal_places=int(config.get("decimal_places")),
                source=config.get("random_source"),
            )
        )

        self._build_ui()
        self._build_menu()
        self._build_shortcuts()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._auto_stop_timer = QTimer(self)
        self._auto_stop_timer.setSingleShot(True)
        self._auto_stop_timer.timeout.connect(self._auto_stop_due)

        self._apply_engine_config()
        self._apply_theme()
        self._apply_opacity()
        self._refresh_static_texts()
        self._rebuild_number_labels()
        self._apply_fx()

        self.setWindowTitle(self.i18n.tr("app_title"))
        self.resize(720, 480)
        self.setMinimumSize(560, 360)

        if config.get("sound_launch"):
            QApplication.beep()

    # ------------------------------------------------------------------ 构建

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)

        # 整窗白色柔光覆盖层：按钮点击时从按钮位置扩散，覆盖整个主窗口
        self.light_overlay = ButtonLightOverlay(
            level=self._fx_level(),
            accent=self.config.get("accent"),
            theme_name=self.config.get("theme"),
            parent=self,
        )

        # 顶部：标题 + 设置按钮
        top = QHBoxLayout()
        self.title_label = QLabel()
        self.title_label.setObjectName("title")
        top.addWidget(self.title_label)
        top.addStretch(1)
        self.settings_btn = QPushButton()
        self._wire_button_light(self.settings_btn)
        self.settings_btn.clicked.connect(self.open_settings)
        top.addWidget(self.settings_btn)
        root.addLayout(top)

        # 数字显示区（可拉伸）
        self.display = FxStage(
            level=self._fx_level(),
            accent=self.config.get("accent"),
            theme_name=self.config.get("theme"),
        )
        self.display_layout = QGridLayout(self.display)
        self.display_layout.setContentsMargins(20, 16, 20, 16)
        self.display_layout.setSpacing(8)
        self.number_labels: list[FxNumberLabel] = []
        self.pair_label: FxNumberLabel | None = None
        root.addWidget(self.display, 1)

        # 底部：开始/停止 + 快捷工具（按钮条整体作为特效舞台的同步光晕伴侣）
        self.fx_bar = FxGlowBar()
        self.start_btn = QPushButton()
        self.start_btn.setObjectName("primary")
        self._wire_button_light(self.start_btn)
        self.start_btn.clicked.connect(self.toggle)
        self.copy_btn = QPushButton()
        self._wire_button_light(self.copy_btn)
        self.copy_btn.clicked.connect(self.copy_result)
        self.history_btn = QPushButton()
        self._wire_button_light(self.history_btn)
        self.history_btn.clicked.connect(self.show_history)
        self.stats_btn = QPushButton()
        self._wire_button_light(self.stats_btn)
        self.stats_btn.clicked.connect(self.show_stats)
        for button in (self.start_btn, self.copy_btn, self.history_btn, self.stats_btn):
            self.fx_bar.add_button(button)
        self.fx_bar.set_stage(self.display)
        root.addWidget(self.fx_bar)

        # 状态栏
        self.status_label = QLabel()
        self.status_label.setObjectName("status")
        root.addWidget(self.status_label)

    def _wire_button_light(self, button: QPushButton) -> None:
        """在按钮自身的功能之前连接白色柔光，保证打开对话框的按钮也先生成光效。"""
        button.clicked.connect(
            lambda _checked=False, source=button: self._flash_from_button(source)
        )

    def _flash_from_button(self, button: QPushButton) -> None:
        """从按钮中心向整窗扩散一束柔和白光。"""
        overlay = getattr(self, "light_overlay", None)
        if overlay is None:
            return
        anchor = button.mapTo(self, button.rect().center())
        overlay.start(anchor)

    def _build_menu(self) -> None:
        menubar = self.menuBar()

        self.menu_program = menubar.addMenu(self.i18n.tr("menu_program"))
        self.act_settings = QAction(self.i18n.tr("menu_settings"), self)
        self.act_settings.triggered.connect(self.open_settings)
        self.menu_program.addAction(self.act_settings)
        self.menu_program.addSeparator()
        self.act_about = QAction(self.i18n.tr("menu_about"), self)
        self.act_about.triggered.connect(self.show_about)
        self.menu_program.addAction(self.act_about)
        self.act_license = QAction(self.i18n.tr("menu_license"), self)
        self.act_license.triggered.connect(self.show_license)
        self.menu_program.addAction(self.act_license)
        self.menu_program.addSeparator()
        self.act_exit = QAction(self.i18n.tr("menu_exit"), self)
        self.act_exit.triggered.connect(self.close)
        self.menu_program.addAction(self.act_exit)

        self.menu_window = menubar.addMenu(self.i18n.tr("menu_window"))
        self.act_top = QAction(self.i18n.tr("action_always_on_top"), self)
        self.act_top.setCheckable(True)
        self.act_top.toggled.connect(self.toggle_always_on_top)
        self.menu_window.addAction(self.act_top)
        self.act_disable_close = QAction(self.i18n.tr("action_disable_close"), self)
        self.act_disable_close.setCheckable(True)
        self.act_disable_close.toggled.connect(self.toggle_disable_close)
        self.menu_window.addAction(self.act_disable_close)
        self.act_lock = QAction(self.i18n.tr("action_lock_size"), self)
        self.act_lock.setCheckable(True)
        self.act_lock.toggled.connect(self.toggle_lock_size)
        self.menu_window.addAction(self.act_lock)
        self.act_fullscreen = QAction(self.i18n.tr("action_fullscreen"), self)
        self.act_fullscreen.setCheckable(True)
        self.act_fullscreen.toggled.connect(self.toggle_fullscreen)
        self.menu_window.addAction(self.act_fullscreen)

        self.menu_tools = menubar.addMenu(self.i18n.tr("menu_tools"))
        self.act_clock = QAction(self.i18n.tr("tool_clock"), self)
        self.act_clock.triggered.connect(self.open_clock)
        self.menu_tools.addAction(self.act_clock)
        self.act_canvas = QAction(self.i18n.tr("tool_canvas"), self)
        self.act_canvas.triggered.connect(self.open_canvas)
        self.menu_tools.addAction(self.act_canvas)
        self.act_perf = QAction(self.i18n.tr("tool_perf"), self)
        self.act_perf.triggered.connect(self.open_perf)
        self.menu_tools.addAction(self.act_perf)

        # 菜单栏快捷切换光效强度（与设置页「特效」共用 fx_level 配置）
        self.menu_fx = menubar.addMenu(self.i18n.tr("menu_effects"))
        self.fx_group = QActionGroup(self)
        self.fx_group.setExclusive(True)
        self.fx_actions: dict[int, QAction] = {}
        for level, key in FX_MENU_LEVELS:
            action = QAction(self.i18n.tr(key), self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, lvl=level: self.set_fx_level(lvl))
            self.fx_group.addAction(action)
            self.menu_fx.addAction(action)
            self.fx_actions[level] = action
        self._sync_fx_actions()

    def _build_shortcuts(self) -> None:
        start = QShortcut(QKeySequence("B"), self)
        start.activated.connect(self.start)
        stop = QShortcut(QKeySequence("E"), self)
        stop.activated.connect(self.stop)

    # -------------------------------------------------------------- 数字标签

    def _rebuild_number_labels(self) -> None:
        """按「结果数量」与「配对符号」重建数字标签布局（支持 1-8 个）。"""
        self._clear_layout(self.display_layout)
        self.number_labels = []
        self.pair_label = None

        count = int(self.config.get("count"))
        pair = self.config.get("pair_symbol") if count == 2 else "none"
        with_pair = count == 2 and pair in ("plus", "times")

        if count == 1:
            cols, rows = 1, 1
        elif with_pair:
            cols, rows = 3, 1
        elif count == 2:
            cols, rows = 2, 1
        elif count in (3, 4):
            cols, rows = 2, 2
        else:
            cols = 3 if count <= 6 else 4
            rows = (count + cols - 1) // cols

        self._grid_cols = cols
        self._grid_rows = rows

        for c in range(cols):
            self.display_layout.setColumnStretch(c, 1)
        for r in range(rows):
            self.display_layout.setRowStretch(r, 1)

        if count == 1:
            self._add_number_label(0, 0, 1, 1)
        elif with_pair:
            self._add_number_label(0, 0, 1, 1)
            symbol = "×" if pair == "times" else "+"
            self.pair_label = FxNumberLabel(symbol)
            self.pair_label.setObjectName("pair")
            self.pair_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.pair_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            self.pair_label.setMinimumSize(24, 24)
            self.display_layout.addWidget(self.pair_label, 0, 1, 1, 1)
            self._add_number_label(0, 2, 1, 1)
        elif count == 2:
            self._add_number_label(0, 0, 1, 1)
            self._add_number_label(0, 1, 1, 1)
        elif count == 3:
            self._add_number_label(0, 0, 1, 1)
            self._add_number_label(0, 1, 1, 1)
            self._add_number_label(1, 0, 1, 2)
        elif count == 4:
            self._add_number_label(0, 0, 1, 1)
            self._add_number_label(0, 1, 1, 1)
            self._add_number_label(1, 0, 1, 1)
            self._add_number_label(1, 1, 1, 1)
        else:
            for i in range(count):
                r, c = divmod(i, cols)
                self._add_number_label(r, c, 1, 1)

        self.display.set_labels(self.number_labels, self.pair_label)
        QTimer.singleShot(0, self._fit_number_font)

    def _fit_number_font(self) -> None:
        """按当前显示区大小与网格把数字字号缩放到刚好放得下（不超过用户设定值）。"""
        labels = self.number_labels
        if not labels:
            return
        cols = max(1, getattr(self, "_grid_cols", 1))
        rows = max(1, getattr(self, "_grid_rows", 1))
        max_px = int(self.config.get("result_font_size"))
        margins = self.display_layout.contentsMargins()
        spacing = self.display_layout.spacing()
        avail_w = self.display.width() - margins.left() - margins.right() - spacing * (cols - 1)
        avail_h = self.display.height() - margins.top() - margins.bottom() - spacing * (rows - 1)
        cell_w = max(1.0, avail_w / cols)
        cell_h = max(1.0, avail_h / rows)

        probe = QFont(self.font())
        probe.setPixelSize(100)
        metrics = QFontMetrics(probe)
        sample = self._sample_text()
        text_w = max(1, metrics.horizontalAdvance(sample))
        text_h = max(1, metrics.height())
        fit_px = min(100.0 * cell_w * 0.9 / text_w, 100.0 * cell_h * 0.85 / text_h)
        px = max(10, int(min(max_px, fit_px)))

        style = f"font-size: {px}px"
        for label in labels:
            label.setStyleSheet(style)
        if self.pair_label is not None:
            self.pair_label.setStyleSheet(f"font-size: {max(10, int(px * 0.75))}px")

    def _sample_text(self) -> str:
        """用于估算宽度的样本串，尽量接近当前类型可能出现的最大长度。"""
        try:
            magnitude = max(
                abs(float(self.config.get("range_min"))),
                abs(float(self.config.get("range_max"))),
            )
        except (TypeError, ValueError):
            return "0"
        kind = self.config.get("num_type")
        if kind == "decimal":
            return f"{magnitude:.{int(self.config.get('decimal_places'))}f}"
        if kind == "rational":
            return f"{magnitude:.10f}".rstrip("0").rstrip(".")
        return str(int(magnitude))

    def _add_number_label(self, row: int, col: int, rspan: int, cspan: int) -> None:
        label = FxNumberLabel("—")
        label.setObjectName("number")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # 尺寸交给网格决定，字号由 _fit_number_font 自适应，避免大字号撑爆布局
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        label.setMinimumSize(24, 24)
        self.number_labels.append(label)
        self.display_layout.addWidget(label, row, col, rspan, cspan)

    def _clear_layout(self, layout: QGridLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    # ------------------------------------------------------------------ 生成

    def _apply_engine_config(self) -> None:
        """把 Config 同步到引擎快照，并更新定时器间隔。"""
        c = self._engine.config
        c.num_type = self.config.get("num_type")
        c.range_min = float(self.config.get("range_min"))
        c.range_max = float(self.config.get("range_max"))
        c.decimal_places = int(self.config.get("decimal_places"))
        c.source = self.config.get("random_source")
        self._timer.setInterval(int(self.config.get("interval_ms")))

    def _tick(self) -> None:
        count = int(self.config.get("count"))
        if (
            self.config.get("sequential")
            and count == 1
            and self._engine.config.num_type in ("positive", "integer")
        ):
            values = [self._engine.sequential_value(self._seq)]
            self._seq += 1
        else:
            values = [self._engine.next_value() for _ in range(count)]
        self._display_values(values)

    def _format(self, value: int | float) -> str:
        if isinstance(value, int):
            return str(value)
        if self._engine.config.num_type == "decimal":
            return f"{value:.{self._engine.config.decimal_places}f}"
        return f"{value:.10f}".rstrip("0").rstrip(".")

    def _display_values(self, values: list[int | float]) -> None:
        self._last_values = list(values)
        for i, label in enumerate(self.number_labels):
            if i < len(values):
                label.setText(self._format(values[i]))

    # -------------------------------------------------------------- 开始/停止

    def toggle(self) -> None:
        if self._running:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if self._running:
            return
        self._apply_engine_config()
        self._running = True
        self._seq = 0
        self._timer.start()
        self._auto_stop_timer.stop()
        auto_seconds = self._auto_stop_seconds()
        if auto_seconds is not None:
            self._auto_stop_timer.start(auto_seconds * 1000)
        self.start_btn.setText(self.i18n.tr("btn_stop"))
        if auto_seconds is not None:
            self.status_label.setText(
                self.i18n.tr("status_running_auto").format(seconds=auto_seconds)
            )
        else:
            self.status_label.setText(self.i18n.tr("status_running"))
        self.display.start_effects()
        if self.config.get("sound_start"):
            QApplication.beep()

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        self._timer.stop()
        self._auto_stop_timer.stop()
        count = int(self.config.get("count"))
        novelty = self._novelty_policy()
        values = self._engine.draw(
            count,
            unique=bool(self.config.get("unique")),
            novelty=novelty,
        )
        self._display_values(values)
        self._record(values)
        self.display.stop_effects()
        self.start_btn.setText(self.i18n.tr("btn_start"))
        self.status_label.setText("  ".join(self._format(v) for v in values))
        if self.config.get("sound_stop"):
            QApplication.beep()

    def _auto_stop_seconds(self) -> int | None:
        """当前配置下自动定格的等待秒数；未开启或非法时返回 None。"""
        if not self.config.get("smart_auto_stop_enabled"):
            return None
        try:
            seconds = int(self.config.get("smart_auto_stop_seconds"))
        except (TypeError, ValueError):
            seconds = 3
        return max(1, min(60, seconds))

    def _novelty_policy(self) -> NoveltyPolicy | None:
        """按当前历史的出现次数构造「未出现加权」策略；未开启或强度为 0 时返回 None。"""
        if not self.config.get("smart_unseen_enabled"):
            return None
        try:
            strength = float(self.config.get("smart_unseen_strength")) / 100.0
        except (TypeError, ValueError):
            strength = 0.6
        strength = max(0.0, min(1.0, strength))
        if strength <= 0.001:
            return None
        return NoveltyPolicy(strength=strength, seen_counts=dict(self._counter), enabled=True)

    def _auto_stop_due(self) -> None:
        if self._running:
            self.stop()

    def _record(self, values: list[int | float]) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        text = "  ".join(self._format(v) for v in values)
        self._history.append((stamp, text, list(values)))
        if len(self._history) > MAX_HISTORY:
            self._history = self._history[-MAX_HISTORY:]
        self._counter.update(values)

    # -------------------------------------------------------------- 快捷工具

    def copy_result(self) -> None:
        if not self._last_values:
            self.status_label.setText(self.i18n.tr("status_nothing_to_copy"))
            return
        text = "  ".join(self._format(v) for v in self._last_values)
        QApplication.clipboard().setText(text)
        self.status_label.setText(self.i18n.tr("status_copied"))

    def show_history(self) -> None:
        dialog = HistoryDialog(self._history, self.i18n, self)
        dialog.rows_changed.connect(self._on_history_changed)
        self._history_dialog = dialog
        dialog.exec()
        self._history_dialog = None

    def _on_history_changed(self, rows: list) -> None:
        """历史窗口删除 / 清空 / 撤销后，同步历史与统计（未出现加权立即用新计数）。"""
        self._history = [normalise_row(row) for row in rows]  # type: ignore[list-item]
        self._counter = Counter()
        for _stamp, _text, values in self._history:
            self._counter.update(values)

    def show_stats(self) -> None:
        dialog = StatsDialog(
            self._counter,
            self._format,
            accent=self.config.get("accent"),
            theme_name=self.config.get("theme"),
            tr=self.i18n,
            parent=self,
        )
        dialog.exec()

    # ------------------------------------------------------------------ 设置

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.config, self.i18n, self)
        dialog.config_changed.connect(self.refresh_all)
        dialog.exec()

    def refresh_all(self) -> None:
        """设置保存后刷新语言、主题、布局与文案。"""
        self.i18n.set_language(self.config.get("language"))
        self._apply_engine_config()
        self._rebuild_number_labels()
        self._refresh_static_texts()
        self._apply_theme()
        self._apply_fx()
        self._apply_opacity()
        self.setWindowTitle(self.i18n.tr("app_title"))

    def _refresh_static_texts(self) -> None:
        self.title_label.setText(self.i18n.tr("app_title"))
        self.settings_btn.setText(self.i18n.tr("menu_settings"))
        self.start_btn.setText(self.i18n.tr("btn_stop" if self._running else "btn_start"))
        self.copy_btn.setText(self.i18n.tr("btn_copy"))
        self.history_btn.setText(self.i18n.tr("btn_history"))
        self.stats_btn.setText(self.i18n.tr("btn_stats"))

        self.menu_program.setTitle(self.i18n.tr("menu_program"))
        self.menu_window.setTitle(self.i18n.tr("menu_window"))
        self.menu_tools.setTitle(self.i18n.tr("menu_tools"))
        self.menu_fx.setTitle(self.i18n.tr("menu_effects"))
        for level, key in FX_MENU_LEVELS:
            self.fx_actions[level].setText(self.i18n.tr(key))
        self.act_settings.setText(self.i18n.tr("menu_settings"))
        self.act_about.setText(self.i18n.tr("menu_about"))
        self.act_license.setText(self.i18n.tr("menu_license"))
        self.act_exit.setText(self.i18n.tr("menu_exit"))
        self.act_top.setText(self.i18n.tr("action_always_on_top"))
        self.act_disable_close.setText(self.i18n.tr("action_disable_close"))
        self.act_lock.setText(self.i18n.tr("action_lock_size"))
        self.act_fullscreen.setText(self.i18n.tr("action_fullscreen"))
        self.act_clock.setText(self.i18n.tr("tool_clock"))
        self.act_canvas.setText(self.i18n.tr("tool_canvas"))
        self.act_perf.setText(self.i18n.tr("tool_perf"))

        if not self._running:
            self.status_label.setText(self.i18n.tr("status_ready"))

    # ------------------------------------------------------------------ 窗口

    def _fx_level(self) -> int:
        """读取并规整光效档位；配置缺失或非法时回退到默认「标准」。"""
        return normalize_fx_level(self.config.get("fx_level"))

    def _sync_fx_actions(self) -> None:
        level = self._fx_level()
        for value, action in self.fx_actions.items():
            action.blockSignals(True)
            action.setChecked(value == level)
            action.blockSignals(False)

    def _apply_fx(self) -> None:
        """把配置里的档位 / 强调色 / 主题同步到特效舞台（滚动中也可切换）。"""
        self.display.set_style(
            self._fx_level(),
            self.config.get("accent"),
            self.config.get("theme"),
        )
        self.light_overlay.configure(
            self._fx_level(),
            self.config.get("accent"),
            self.config.get("theme"),
        )
        self._sync_fx_actions()

    def set_fx_level(self, level: int) -> None:
        """菜单栏快捷切换光效强度，与设置页「特效」共用同一配置项。"""
        level = normalize_fx_level(level)
        if level != self.config.get("fx_level"):
            self.config.set("fx_level", level)
        self._apply_fx()

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            theme.build_stylesheet(
                self.config.get("theme"),
                self.config.get("accent"),
                int(self.config.get("ui_font_size")),
                int(self.config.get("result_font_size")),
            )
        )

    def _apply_opacity(self) -> None:
        self.setWindowOpacity(int(self.config.get("opacity")) / 100.0)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        super().resizeEvent(event)
        self._fit_number_font()
        overlay = getattr(self, "light_overlay", None)
        if overlay is not None:
            overlay.setGeometry(self.rect())
            if overlay.active:
                overlay.raise_()

    def toggle_always_on_top(self, checked: bool) -> None:
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, checked)
        self.show()

    def toggle_disable_close(self, checked: bool) -> None:
        self._disable_close = checked

    def toggle_lock_size(self, checked: bool) -> None:
        if checked:
            self._saved_size = self.size()
            self.setFixedSize(self.size())
        else:
            self.setMinimumSize(560, 360)
            self.setMaximumSize(16777215, 16777215)
            if hasattr(self, "_saved_size"):
                self.resize(self._saved_size)

    def toggle_fullscreen(self, checked: bool) -> None:
        if checked:
            self.showFullScreen()
        else:
            self.showNormal()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 命名约定
        if self._disable_close:
            event.ignore()
        else:
            self._auto_stop_timer.stop()
            self.display.stop_animation()
            self.light_overlay.stop_animation()
            event.accept()

    # ------------------------------------------------------------------ 工具

    def _open_tool(self, key: str, factory) -> None:
        win = self._windows.get(key)
        if win is not None and win.isVisible():
            win.raise_()
            win.activateWindow()
            return
        win = factory()
        win.setStyleSheet(self.styleSheet())
        self._windows[key] = win
        win.show()

    def open_clock(self) -> None:
        self._open_tool("clock", lambda: ClockWindow(self.i18n))

    def open_canvas(self) -> None:
        self._open_tool("canvas", lambda: CanvasWindow(self.i18n))

    def open_perf(self) -> None:
        self._open_tool("perf", lambda: PerfWindow(self.i18n))

    def show_about(self) -> None:
        QMessageBox.about(self, self.i18n.tr("menu_about"), self.i18n.tr("about_text"))

    def show_license(self) -> None:
        QMessageBox.about(self, self.i18n.tr("menu_license"), self.i18n.tr("license_text"))

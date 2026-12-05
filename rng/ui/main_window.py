"""主窗口：数字显示、开始/停止控制、菜单、快捷键与历史统计。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QFont, QFontMetrics, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rng import theme
from rng.config import Config
from rng.engine import EngineConfig, RandomEngine
from rng.i18n import Translator
from rng.ui.settings import SettingsDialog
from rng.ui.tools import CanvasWindow, ClockWindow, PerfWindow
from rng.ui.anim3d import CoinWindow, DiceWindow

MAX_HISTORY = 100


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.config = config
        self.i18n = Translator(config.get("language"))

        self._running = False
        self._seq = 0
        self._disable_close = False
        self._history: list[tuple[str, str]] = []
        self._counter: Counter = Counter()
        self._windows: dict[str, QWidget] = {}
        self._last_values: list[int | float] = []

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

        self._apply_engine_config()
        self._apply_theme()
        self._apply_opacity()
        self._refresh_static_texts()
        self._rebuild_number_labels()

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

        # 顶部：标题 + 设置按钮
        top = QHBoxLayout()
        self.title_label = QLabel()
        self.title_label.setObjectName("title")
        top.addWidget(self.title_label)
        top.addStretch(1)
        self.settings_btn = QPushButton()
        self.settings_btn.clicked.connect(self.open_settings)
        top.addWidget(self.settings_btn)
        root.addLayout(top)

        # 数字显示区（可拉伸）
        self.display = QWidget()
        self.display_layout = QGridLayout(self.display)
        self.display_layout.setContentsMargins(0, 0, 0, 0)
        self.display_layout.setSpacing(8)
        self.number_labels: list[QLabel] = []
        self.pair_label: QLabel | None = None
        root.addWidget(self.display, 1)

        # 底部：开始/停止 + 快捷工具
        bottom = QHBoxLayout()
        self.start_btn = QPushButton()
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.toggle)
        bottom.addWidget(self.start_btn)
        self.copy_btn = QPushButton()
        self.copy_btn.clicked.connect(self.copy_result)
        bottom.addWidget(self.copy_btn)
        self.history_btn = QPushButton()
        self.history_btn.clicked.connect(self.show_history)
        bottom.addWidget(self.history_btn)
        self.stats_btn = QPushButton()
        self.stats_btn.clicked.connect(self.show_stats)
        bottom.addWidget(self.stats_btn)
        self.dice_btn = QPushButton()
        self.dice_btn.clicked.connect(self.roll_dice)
        bottom.addWidget(self.dice_btn)
        self.coin_btn = QPushButton()
        self.coin_btn.clicked.connect(self.flip_coin)
        bottom.addWidget(self.coin_btn)
        root.addLayout(bottom)

        # 状态栏
        self.status_label = QLabel()
        self.status_label.setObjectName("status")
        root.addWidget(self.status_label)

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
            self.pair_label = QLabel(symbol)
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
        label = QLabel("—")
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
        self.start_btn.setText(self.i18n.tr("btn_stop"))
        self.status_label.setText(self.i18n.tr("status_running"))
        if self.config.get("sound_start"):
            QApplication.beep()

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        self._timer.stop()
        count = int(self.config.get("count"))
        if self.config.get("unique"):
            values = self._engine.sample_unique(count)
        else:
            values = [self._engine.next_value() for _ in range(count)]
        self._display_values(values)
        self._record(values)
        self.start_btn.setText(self.i18n.tr("btn_start"))
        self.status_label.setText("  ".join(self._format(v) for v in values))
        if self.config.get("sound_stop"):
            QApplication.beep()

    def _record(self, values: list[int | float]) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        text = "  ".join(self._format(v) for v in values)
        self._history.append((stamp, text))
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

    def roll_dice(self) -> None:
        self._open_tool("dice", lambda: DiceWindow(self.i18n))

    def flip_coin(self) -> None:
        self._open_tool("coin", lambda: CoinWindow(self.i18n))

    def show_history(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(self.i18n.tr("history_title"))
        dialog.resize(320, 420)
        layout = QVBoxLayout(dialog)

        if not self._history:
            empty = QLabel(self.i18n.tr("history_empty"))
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(empty)
        else:
            lst = QListWidget()
            for stamp, text in reversed(self._history):
                QListWidgetItem(f"{stamp}  {text}", lst)
            lst.itemDoubleClicked.connect(self._copy_history_item)
            layout.addWidget(lst)
            hint = QLabel(self.i18n.tr("history_hint"))
            hint.setObjectName("status")
            layout.addWidget(hint)

        close_btn = QPushButton(self.i18n.tr("btn_close"))
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec()

    def _copy_history_item(self, item: QListWidgetItem) -> None:
        text = item.text().split("  ", 1)[-1]
        QApplication.clipboard().setText(text)
        self.status_label.setText(self.i18n.tr("status_copied"))

    def show_stats(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(self.i18n.tr("stats_title"))
        dialog.resize(320, 440)
        layout = QVBoxLayout(dialog)

        if not self._counter:
            empty = QLabel(self.i18n.tr("stats_none"))
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(empty)
        else:
            total = sum(self._counter.values())
            head = QLabel(f"{self.i18n.tr('stats_total')} {total} {self.i18n.tr('stats_times')}")
            head.setObjectName("status")
            layout.addWidget(head)
            lst = QListWidget()
            for value, freq in self._counter.most_common():
                QListWidgetItem(f"{self._format(value)}   ×   {freq}", lst)
            layout.addWidget(lst)

        close_btn = QPushButton(self.i18n.tr("btn_close"))
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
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
        self._apply_opacity()
        self.setWindowTitle(self.i18n.tr("app_title"))

    def _refresh_static_texts(self) -> None:
        self.title_label.setText(self.i18n.tr("app_title"))
        self.settings_btn.setText(self.i18n.tr("menu_settings"))
        self.start_btn.setText(self.i18n.tr("btn_stop" if self._running else "btn_start"))
        self.copy_btn.setText(self.i18n.tr("btn_copy"))
        self.history_btn.setText(self.i18n.tr("btn_history"))
        self.stats_btn.setText(self.i18n.tr("btn_stats"))
        self.dice_btn.setText(self.i18n.tr("tool_dice"))
        self.coin_btn.setText(self.i18n.tr("tool_coin"))

        self.menu_program.setTitle(self.i18n.tr("menu_program"))
        self.menu_window.setTitle(self.i18n.tr("menu_window"))
        self.menu_tools.setTitle(self.i18n.tr("menu_tools"))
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

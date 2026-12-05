"""中英文文案统一管理，替代原程序里满屏的内联 `"..." if lan == 1 else "..."`。"""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    # ---- 应用与菜单 ----
    "app_title": {"zh": "随机数生成器", "en": "Random Number Generator"},
    "version": {"zh": "版本 5.0", "en": "Version 5.0"},
    "menu_program": {"zh": "程序", "en": "Program"},
    "menu_about": {"zh": "关于", "en": "About"},
    "menu_license": {"zh": "许可协议", "en": "License"},
    "menu_settings": {"zh": "设置", "en": "Settings"},
    "menu_window": {"zh": "窗口", "en": "Window"},
    "menu_tools": {"zh": "工具", "en": "Tools"},
    "menu_exit": {"zh": "退出", "en": "Exit"},
    "action_always_on_top": {"zh": "窗口置顶", "en": "Always on Top"},
    "action_disable_close": {"zh": "禁止关闭", "en": "Disable Close"},
    "action_lock_size": {"zh": "锁定窗口大小", "en": "Lock Window Size"},
    "action_fullscreen": {"zh": "全屏", "en": "Fullscreen"},
    "tool_clock": {"zh": "时钟", "en": "Clock"},
    "tool_canvas": {"zh": "画布", "en": "Canvas"},
    "tool_perf": {"zh": "性能监视器", "en": "Performance Monitor"},
    "tool_dice": {"zh": "骰子", "en": "Dice"},
    "tool_coin": {"zh": "抛硬币", "en": "Coin"},
    "coin_window_title": {"zh": "抛硬币", "en": "Coin Flip"},
    "dice_window_title": {"zh": "掷骰子", "en": "Dice"},
    "coin_click_hint": {"zh": "点击硬币抛出", "en": "Click the coin to flip"},
    "dice_click_hint": {"zh": "点击骰子掷出", "en": "Click the die to roll"},
    "coin_flipping": {"zh": "抛出中…", "en": "Flipping…"},
    "dice_rolling": {"zh": "掷出中…", "en": "Rolling…"},
    "dice_value": {"zh": "点数：{n}", "en": "Value: {n}"},

    # ---- 按钮与状态 ----
    "btn_start": {"zh": "开始", "en": "Start"},
    "btn_stop": {"zh": "停止", "en": "Stop"},
    "btn_copy": {"zh": "复制", "en": "Copy"},
    "btn_history": {"zh": "历史", "en": "History"},
    "btn_stats": {"zh": "统计", "en": "Stats"},
    "btn_close": {"zh": "关闭", "en": "Close"},
    "btn_clear": {"zh": "清空", "en": "Clear"},
    "btn_save": {"zh": "保存", "en": "Save"},
    "btn_cancel": {"zh": "取消", "en": "Cancel"},
    "status_ready": {"zh": "按「开始」或 B 键生成随机数", "en": "Press Start or B to roll"},
    "status_running": {"zh": "正在滚动… 按「停止」或 E 键定格", "en": "Rolling… press Stop or E to settle"},
    "status_copied": {"zh": "已复制到剪贴板", "en": "Copied to clipboard"},
    "status_nothing_to_copy": {"zh": "还没有可复制的结果", "en": "Nothing to copy yet"},
    "coin_heads": {"zh": "正面", "en": "Heads"},
    "coin_tails": {"zh": "反面", "en": "Tails"},
    "dice_result": {"zh": "骰子点数：{n}", "en": "Dice: {n}"},
    "coin_result": {"zh": "硬币：{face}", "en": "Coin: {face}"},

    # ---- 历史 / 统计 ----
    "history_title": {"zh": "生成历史", "en": "Generation History"},
    "history_empty": {"zh": "还没有生成记录", "en": "No records yet"},
    "history_hint": {"zh": "双击一条记录复制", "en": "Double-click to copy"},
    "stats_title": {"zh": "会话统计", "en": "Session Statistics"},
    "stats_total": {"zh": "共生成", "en": "Total"},
    "stats_times": {"zh": "次", "en": "times"},
    "stats_frequency": {"zh": "出现频率", "en": "Frequency"},
    "stats_none": {"zh": "暂无统计数据", "en": "No data yet"},

    # ---- 设置：通用 ----
    "settings_title": {"zh": "设置", "en": "Settings"},
    "tab_interface": {"zh": "界面", "en": "Interface"},
    "tab_output": {"zh": "输出", "en": "Output"},
    "tab_notice": {"zh": "通知", "en": "Notice"},
    "label_language": {"zh": "语言", "en": "Language"},
    "language_zh": {"zh": "中文", "en": "Chinese"},
    "language_en": {"zh": "English", "en": "English"},
    "label_theme": {"zh": "主题", "en": "Theme"},
    "theme_dark": {"zh": "深色", "en": "Dark"},
    "theme_light": {"zh": "浅色", "en": "Light"},
    "label_accent": {"zh": "强调色", "en": "Accent Color"},
    "label_opacity": {"zh": "窗口透明度", "en": "Opacity"},
    "label_ui_font_size": {"zh": "界面字体大小", "en": "UI Font Size"},
    "label_result_font_size": {"zh": "结果字体大小", "en": "Result Font Size"},

    # ---- 设置：输出 ----
    "label_num_type": {"zh": "数字类型", "en": "Number Type"},
    "type_rational": {"zh": "有理数（任意精度小数）", "en": "Rational (full precision)"},
    "type_positive": {"zh": "正整数", "en": "Positive Integer"},
    "type_integer": {"zh": "整数（含负数）", "en": "Integer (with negatives)"},
    "type_decimal": {"zh": "小数（固定位数）", "en": "Decimal (fixed places)"},
    "label_range": {"zh": "范围", "en": "Range"},
    "label_range_min": {"zh": "最小值", "en": "Minimum"},
    "label_range_max": {"zh": "最大值", "en": "Maximum"},
    "label_count": {"zh": "数字个数", "en": "Number Count"},
    "label_pair_symbol": {"zh": "配对符号", "en": "Pair Symbol"},
    "pair_none": {"zh": "无", "en": "None"},
    "pair_plus": {"zh": "加号 +", "en": "Plus +"},
    "pair_times": {"zh": "乘号 ×", "en": "Times ×"},
    "label_sequential": {"zh": "轮播模式（顺序递增）", "en": "Sequential (cycle)"},
    "label_interval": {"zh": "变换速度（越小越快）", "en": "Refresh Speed (smaller = faster)"},
    "label_unique": {"zh": "停止时去重", "en": "Unique on stop"},
    "label_decimal_places": {"zh": "小数位数", "en": "Decimal Places"},
    "label_random_source": {"zh": "随机源", "en": "Random Source"},
    "source_pseudo": {"zh": "伪随机（快）", "en": "Pseudo (fast)"},
    "source_crypto": {"zh": "真随机（加密级）", "en": "Crypto (secure)"},
    "interval_unit": {"zh": "毫秒", "en": "ms"},

    # ---- 设置：通知 ----
    "label_sound_launch": {"zh": "启动声音", "en": "Launch Sound"},
    "label_sound_start": {"zh": "开始声音", "en": "Start Sound"},
    "label_sound_stop": {"zh": "停止声音", "en": "Stop Sound"},

    # ---- 设置：校验 ----
    "error_title": {"zh": "设置无效", "en": "Invalid Settings"},
    "error_range_order": {"zh": "最小值不能大于最大值。", "en": "Minimum cannot be greater than maximum."},
    "error_unique_range": {
        "zh": "当前范围与去重设置无法生成 {count} 个互不相同的数，已自动允许重复。",
        "en": "Range too small for {count} unique values; duplicates allowed.",
    },

    # ---- 工具 ----
    "clock_title": {"zh": "时钟", "en": "Clock"},
    "canvas_title": {"zh": "画布", "en": "Canvas"},
    "perf_title": {"zh": "性能监视器", "en": "Performance Monitor"},
    "canvas_color": {"zh": "画笔颜色", "en": "Pen Color"},
    "canvas_clear": {"zh": "清空画布", "en": "Clear Canvas"},
    "perf_cpu": {"zh": "CPU 使用率", "en": "CPU Usage"},
    "perf_mem": {"zh": "内存使用率", "en": "Memory Usage"},
    "perf_disk": {"zh": "磁盘使用率", "en": "Disk Usage"},
    "perf_cores": {"zh": "逻辑核心", "en": "Logical Cores"},
    "perf_freq": {"zh": "CPU 频率", "en": "CPU Frequency"},
    "perf_unavailable": {"zh": "未安装 psutil，无法显示性能数据。\n请运行：pip install psutil", "en": "psutil not installed. Run: pip install psutil"},

    # ---- 关于 / 协议 ----
    "about_text": {
        "zh": "随机数生成器 5.0\n\n基于原 tkinter 版本重写，迁移到 PySide6。\n\n功能：多模式随机数滚动、去重、轮播、真随机、\n历史记录、会话统计、骰子与抛硬币等。",
        "en": "Random Number Generator 5.0\n\nRewritten in PySide6 from the original tkinter version.\n\nFeatures: multi-mode rolling, unique sampling, sequential\ncycle, cryptographic randomness, history, statistics, dice and coin.",
    },
    "license_text": {
        "zh": "MIT License\n\nCopyright (c) 2026\n\n特此免费授予任何获得本软件及相关文档副本的人\n不受限制地处理本软件的权利，包括但不限于使用、\n复制、修改、合并、发布、分发、再许可及/或出售副本，\n并允许获得本软件的人这样做，但须满足以下条件：\n\n上述版权声明和本许可声明应包含在本软件的所有\n副本或主要部分中。\n\n本软件按「原样」提供，不附带任何明示或暗示的保证。",
        "en": "MIT License\n\nCopyright (c) 2026\n\nPermission is hereby granted, free of charge, to any person\nobtaining a copy of this software and associated documentation\nfiles, to deal in the Software without restriction, including\nwithout limitation the rights to use, copy, modify, merge,\npublish, distribute, sublicense, and/or sell copies of the\nSoftware, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be\nincluded in all copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND.",
    },
}


class Translator:
    """轻量翻译器：按当前语言查字典，缺失时回退到中文，再回退到 key 本身。"""

    def __init__(self, language: str = "zh") -> None:
        self.language = language

    def set_language(self, language: str) -> None:
        self.language = language

    def tr(self, key: str) -> str:
        entry = STRINGS.get(key)
        if entry is None:
            return key
        return entry.get(self.language) or entry.get("zh", key)

"""中英文文案统一管理，替代原程序里满屏的内联 `"..." if lan == 1 else "..."`。"""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    # ---- 应用与菜单 ----
    "app_title": {"zh": "随机数生成器", "en": "Random Number Generator"},
    "version": {"zh": "版本 6.0", "en": "Version 6.0"},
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
    "menu_effects": {"zh": "特效", "en": "Effects"},

    # ---- 按钮与状态 ----
    "btn_start": {"zh": "开始", "en": "Start"},
    "btn_stop": {"zh": "停止", "en": "Stop"},
    "btn_copy": {"zh": "复制", "en": "Copy"},
    "btn_delete": {"zh": "删除", "en": "Delete"},
    "btn_history": {"zh": "历史", "en": "History"},
    "btn_stats": {"zh": "统计", "en": "Stats"},
    "btn_close": {"zh": "关闭", "en": "Close"},
    "btn_clear": {"zh": "清空", "en": "Clear"},
    "btn_save": {"zh": "保存", "en": "Save"},
    "btn_cancel": {"zh": "取消", "en": "Cancel"},
    "btn_edit": {"zh": "修改", "en": "Edit"},
    "btn_restore_defaults": {"zh": "恢复默认设置", "en": "Restore Defaults"},
    "toggle_on": {"zh": "开启", "en": "On"},
    "toggle_off": {"zh": "关闭", "en": "Off"},
    "unit_seconds": {"zh": "秒", "en": "s"},
    "status_ready": {"zh": "按「开始」或 B 键生成随机数", "en": "Press Start or B to roll"},
    "status_running": {"zh": "正在滚动… 按「停止」或 E 键定格", "en": "Rolling… press Stop or E to settle"},
    "status_running_auto": {
        "zh": "正在滚动… {seconds} 秒后自动定格，按「停止」或 E 键可提前定格",
        "en": "Rolling… auto stop in {seconds}s. Press Stop or E to settle early.",
    },
    "status_copied": {"zh": "已复制到剪贴板", "en": "Copied to clipboard"},
    "status_nothing_to_copy": {"zh": "还没有可复制的结果", "en": "Nothing to copy yet"},
    # ---- 历史 / 统计 ----
    "history_title": {"zh": "生成历史", "en": "Generation History"},
    "history_empty": {"zh": "还没有生成记录", "en": "No records yet"},
    "history_hint": {"zh": "点击复制按钮或双击复制，点「删除」移除单条记录", "en": "Click Copy or double-click to copy; click Delete to remove a record"},
    "stats_title": {"zh": "会话统计", "en": "Session Statistics"},
    "stats_total": {"zh": "共生成", "en": "Total"},
    "stats_times": {"zh": "次", "en": "times"},
    "stats_frequency": {"zh": "出现频率", "en": "Frequency"},
    "stats_none": {"zh": "暂无统计数据", "en": "No data yet"},

    # ---- 设置：通用 ----
    "settings_title": {"zh": "设置", "en": "Settings"},
    "tab_interface": {"zh": "界面", "en": "Interface"},
    "tab_effects": {"zh": "特效", "en": "Effects"},
    "tab_smart": {"zh": "智能", "en": "Smart"},
    "tab_output": {"zh": "输出", "en": "Output"},
    "tab_notice": {"zh": "通知", "en": "Notice"},
    "settings_search_placeholder": {
        "zh": "搜索设置，例如：把光效调成柔和 / 关闭自动更改输出 / 自动定格 5 秒",
        "en": "Search settings, e.g. set effects to subtle / turn off unseen boost / auto stop in 5 seconds",
    },
    "settings_search_hint": {
        "zh": "可以输入关键词或一句简单的话来查找设置；找到后点击「前往」，值会先填入控件，点「保存」后才生效。",
        "en": "Type keywords or a simple sentence to find a setting. Click Go to fill the suggested value into its control; it takes effect only after you click Save.",
    },
    "settings_search_count": {
        "zh": "找到 {count} 个相关设置，点击「前往」跳转到对应控件。",
        "en": "{count} matching settings. Click Go to jump to the control.",
    },
    "settings_search_empty": {
        "zh": "没有找到和「{query}」相关的设置，试试更短的关键词。",
        "en": "No settings match “{query}”. Try a shorter keyword.",
    },
    "settings_search_current": {"zh": "当前：{value}", "en": "Current: {value}"},
    "settings_search_suggest": {"zh": "建议：{value}", "en": "Suggested: {value}"},
    "settings_search_go": {"zh": "前往", "en": "Go"},
    "reset_defaults_title": {"zh": "恢复默认设置", "en": "Restore Defaults"},
    "reset_defaults_text": {"zh": "要把设置恢复为默认值吗？", "en": "Restore settings to their defaults?"},
    "reset_defaults_info": {
        "zh": "只会修改下方表单中的值，点击「保存」后才会生效。\n「全部恢复默认」重置所有标签页；「仅恢复当前页」只重置当前标签页。",
        "en": "Only the values in this form change; click Save to apply them.\nAll pages resets every tab; Current page resets only the active tab.",
    },
    "reset_all_defaults": {"zh": "全部恢复默认", "en": "All Pages"},
    "reset_page_defaults": {"zh": "仅恢复当前页", "en": "Current Page Only"},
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

    # ---- 设置：特效 ----
    "label_fx_level": {"zh": "光效强度", "en": "Effect Intensity"},
    "fx_off": {"zh": "关闭", "en": "Off"},
    "fx_subtle": {"zh": "柔和", "en": "Subtle"},
    "fx_standard": {"zh": "标准", "en": "Standard"},
    "fx_fancy": {"zh": "华丽", "en": "Fancy"},
    "fx_desc_off": {
        "zh": "关闭全部动画与光效：数字保持单色，界面最简洁，滚动照常进行。",
        "en": "Turns off every animation and glow. Numbers stay a single color and rolling works as usual.",
    },
    "fx_desc_subtle": {
        "zh": "柔和的彩色光晕、星点与颜色过渡；点击按钮时，一束淡淡的白光从按钮位置扩散、缓缓扫过整个窗口，安静不抢眼。",
        "en": "Gentle colored glows, light motes and smooth color transitions; clicking a button sends a faint white light spreading from the button slowly across the window, calm and unobtrusive.",
    },
    "fx_desc_standard": {
        "zh": "彩色光晕、流光与星点在数字、边框和底部控制条间缓缓流动，停止时数字轻轻回弹定格；点击按钮时，柔和的白色光波从按钮位置扩散并照亮整个窗口。",
        "en": "Colored glows, flowing light and motes drift across the numbers, panel border and bottom controls, and the numbers bounce gently on stop; clicking a button sends a soft white light spreading from the button across the whole window.",
    },
    "fx_desc_fancy": {
        "zh": "更鲜活的彩色光晕、流光与星点，数字和底部控制条的光色更明显；点击按钮时，白色光波从按钮位置扩散、缓慢扫过整个窗口，亮度更高、范围更广。",
        "en": "Livelier color transitions with stronger colored glows, flowing light and motes on the numbers and bottom controls; clicking a button sends a brighter, wider white light spreading slowly from the button across the whole window.",
    },
    "fx_preview": {"zh": "播放预览", "en": "Play Preview"},
    "fx_preview_stop": {"zh": "停止预览", "en": "Stop Preview"},
    "fx_preview_hint": {
        "zh": "预览约 2 秒后自动定格；点击「保存」后才会应用到主窗口。",
        "en": "The preview settles automatically after about 2 seconds. Click Save to apply it to the main window.",
    },

    # ---- 设置：智能 ----
    "smart_section_unseen": {"zh": "自动更改输出 · 未出现加权", "en": "Adaptive Output · Unseen Boost"},
    "label_smart_unseen": {"zh": "给还没出现过的结果增加权重", "en": "Boost results that have not appeared yet"},
    "smart_unseen_desc": {
        "zh": "开启后，定格时会偏向本次会话里还没出现过的结果；出现次数越多，权重越低。只影响定格结果，滚动动画和随机源本身不会改变。",
        "en": "When enabled, settled results favor values that have not appeared in this session; the more often a value appeared, the lower its weight. Only settled results are affected; the rolling animation and the random source stay unchanged.",
    },
    "label_smart_unseen_strength": {"zh": "加权强度", "en": "Boost Strength"},
    "smart_unseen_formula": {
        "zh": "当前：未出现的结果，权重约为已出现结果的 {ratio} 倍（强度为 0 时完全等概率）。",
        "en": "Now: an unseen result weighs about {ratio}× a seen result (at 0, everything is equally likely).",
    },
    "smart_section_autostop": {"zh": "自动定格", "en": "Auto Stop"},
    "label_smart_auto_stop": {"zh": "开始后自动停止", "en": "Stop automatically after rolling"},
    "smart_auto_stop_desc": {
        "zh": "开启后，点击「开始」滚动指定秒数会自动定格并记入历史；想提前结束，再点一次「开始」即可。",
        "en": "When enabled, Start rolls for the chosen number of seconds, then settles and records automatically. Click Start again to stop earlier.",
    },
    "label_smart_auto_stop_seconds": {"zh": "自动定格等待", "en": "Delay Before Auto Stop"},
    "smart_scope_note": {
        "zh": "「出现过 / 没出现过」依据本次运行保留的历史记录（最多 100 条）。在历史里删除或清空记录后，对应结果的权重会立即重新计算。",
        "en": "Seen and unseen come from the history kept in this run (up to 100 records). Deleting or clearing records recalculates the weights immediately.",
    },

    # ---- 历史窗口 ----
    "history_dialog_title": {"zh": "生成历史", "en": "Generation History"},
    "history_search_placeholder": {"zh": "搜索记录：输入数字或时间，支持多个关键词", "en": "Search records: numbers or time, multiple keywords supported"},
    "history_count": {"zh": "共 {count} 条记录", "en": "{count} records"},
    "history_filtered": {"zh": "显示 {shown} 条，共 {total} 条", "en": "Showing {shown} of {total}"},
    "history_no_match": {"zh": "没有找到匹配的记录", "en": "No matching records"},
    "history_no_match_hint": {"zh": "换一个关键词试试，或清空搜索框查看全部记录。", "en": "Try another keyword, or clear the search box to see all records."},
    "history_latest": {"zh": "最新", "en": "Latest"},
    "history_copied": {"zh": "已复制到剪贴板", "en": "Copied to clipboard"},
    "history_undo": {"zh": "撤销删除", "en": "Undo Delete"},
    "history_undo_clear": {"zh": "撤销清空", "en": "Undo Clear"},
    "history_clear": {"zh": "清空历史", "en": "Clear History"},
    "history_clear_title": {"zh": "清空历史", "en": "Clear History"},
    "history_clear_text": {
        "zh": "确定要清空全部 {count} 条历史记录吗？\n清空后可以立即撤销一次。",
        "en": "Clear all {count} history records?\nYou can undo once right after clearing.",
    },

    # ---- 统计窗口 ----
    "stats_dialog_title": {"zh": "会话统计", "en": "Session Statistics"},
    "stats_subtitle": {"zh": "把本次运行的结果分布画成图表，数值越多越容易看出规律。", "en": "A visual look at this session's distribution: patterns stand out as data grows."},
    "stats_card_total": {"zh": "生成总数", "en": "Total Generated"},
    "stats_card_distinct": {"zh": "不同结果", "en": "Distinct Values"},
    "stats_card_top": {"zh": "出现最多", "en": "Most Frequent"},
    "stats_card_avg": {"zh": "平均次数", "en": "Average per Value"},
    "stats_card_top_sub": {"zh": "出现 {count} 次", "en": "{count} times"},
    "stats_card_avg_sub": {"zh": "每个不同结果平均出现的次数", "en": "Occurrences per distinct value"},
    "chart_bar_title": {"zh": "出现次数 · 柱状图", "en": "Occurrences · Bar Chart"},
    "chart_bar_caption_values": {"zh": "按单个结果逐一展示（最多 8 根柱子）；鼠标悬停可看次数与占比。", "en": "One bar per value (up to 8 bars); hover for count and share."},
    "chart_bar_caption_bins": {"zh": "不同结果超过 {max_bars} 个，已按数值范围自动分成最多 {bins} 组区间；柱顶是每组的出现次数，鼠标悬停可看区间起止值。", "en": "More than {max_bars} distinct values: grouped into {bins} numeric ranges. Bar height shows occurrences; hover for exact bounds."},
    "chart_pie_title": {"zh": "结果占比 · 环形图", "en": "Share of Results · Donut Chart"},
    "chart_pie_caption": {"zh": "展示占比最高的 6 个结果；其余合并为「其他」，鼠标悬停查看明细。", "en": "Top 6 values by share; the rest are grouped as Other. Hover for details."},
    "chart_pie_caption_all": {"zh": "展示全部 {count} 个不同结果的占比。", "en": "Shows the share of all {count} distinct values."},
    "stats_pie_center": {"zh": "总次数", "en": "Total"},
    "stats_other_label": {"zh": "其他", "en": "Other"},
    "stats_empty_hint": {"zh": "开始生成后，这里会显示次数最多的结果和分布图。", "en": "Generate some numbers and the most frequent results and charts will appear here."},
    "stats_source_hint": {"zh": "数据来自本次运行保留的历史记录（最多 100 条）。", "en": "Based on the history kept in this run (up to 100 records)."},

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
        "zh": "随机数生成器 6.0\n\n基于原 tkinter 版本重写，迁移到 PySide6。\n\n功能：多模式随机数滚动、去重、轮播、真随机；\n四档可调的彩色光晕、流光与星点，数字、边框和底部\n控制条同步流转（无圆环遮挡），点击按钮时还有整窗\n柔和白光扫过；柱状图与环形图统计；可搜索、可撤销、\n可删除的美化历史；未出现加权、自动定格、设置搜索与\n一键恢复默认等智能功能。",
        "en": "Random Number Generator 6.0\n\nRewritten in PySide6 from the original tkinter version.\n\nFeatures: multi-mode rolling, unique sampling, sequential\ncycle and cryptographic randomness; four adjustable levels\nof colored glows, flowing light and motes on numbers, the\npanel border and bottom controls, plus a soft window-wide\nwhite light from the clicked button; bar and donut charts;\na searchable, undoable history; unseen-value boosting,\nauto stop, setting search and one-click default restore.",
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

    def __call__(self, key: str) -> str:
        """允许把翻译器本身当作 ``tr(key)`` 函数传入界面组件。"""
        return self.tr(key)

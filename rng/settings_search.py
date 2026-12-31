"""设置检索：用关键词或一句简单的自然语言找设置，并尽量解析出要设置的值。

这不是大模型，而是可预测的规则匹配：
- 用中英文标签、别名、常见说法给每个设置项打分；
- 支持「把光效调成柔和」「主题 浅色」「数字个数 5」「关闭自动更改输出」
  「强调色改成红色」「自动定格 5 秒」这类常见说法；
- 只返回匹配到的设置项和解析出的值，不会直接修改任何东西。
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Option:
    value: Any
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class SettingEntry:
    id: str
    labels: dict[str, str]
    tab: str                      # interface / effects / smart / output / notice
    kind: str                     # choice / bool / int / number / percent / color
    keywords: dict[str, tuple[str, ...]]
    options: tuple[Option, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    suffix: str = ""

    def label(self, language: str) -> str:
        return self.labels.get(language) or self.labels.get("zh") or self.id

    def terms(self, language: str) -> tuple[str, ...]:
        result = [self.id, self.labels.get("zh", ""), self.labels.get("en", "")]
        result.extend(self.keywords.get("zh", ()))
        result.extend(self.keywords.get("en", ()))
        result.extend(self.keywords.get(language, ()))
        return tuple(term for term in result if term)


@dataclass(frozen=True)
class SearchMatch:
    entry: SettingEntry
    score: float
    value: Any | None = None


def _opt(value: Any, *aliases: str) -> Option:
    return Option(value, tuple(aliases))


SETTING_INDEX: tuple[SettingEntry, ...] = (
    # ── 界面 ────────────────────────────────────────────────────────────
    SettingEntry(
        "language", {"zh": "语言", "en": "Language"}, "interface", "choice",
        {
            "zh": ("界面语言", "语言文字", "中文", "英文", "英语"),
            "en": ("ui language", "chinese", "english"),
        },
        (
            _opt("zh", "中文", "汉语", "简体中文", "简体", "chinese", "zh"),
            _opt("en", "英文", "英语", "english", "en"),
        ),
    ),
    SettingEntry(
        "theme", {"zh": "主题", "en": "Theme"}, "interface", "choice",
        {
            "zh": ("配色", "外观", "主题色", "深色", "浅色", "暗色", "亮色"),
            "en": ("appearance", "dark", "light", "color scheme"),
        },
        (
            _opt("dark", "深色", "暗色", "黑色", "暗黑", "dark"),
            _opt("light", "浅色", "亮色", "白色", "明亮", "light"),
        ),
    ),
    SettingEntry(
        "accent", {"zh": "强调色", "en": "Accent Color"}, "interface", "color",
        {
            "zh": ("主色", "颜色", "主题色", "配色"),
            "en": ("accent", "color", "colour", "highlight"),
        },
        (
            _opt("#ef4444", "红色", "红", "red"),
            _opt("#f97316", "橙色", "橙", "orange"),
            _opt("#eab308", "黄色", "黄", "yellow"),
            _opt("#22c55e", "绿色", "绿", "green"),
            _opt("#14b8a6", "青色", "青", "teal", "cyan"),
            _opt("#3b82f6", "蓝色", "蓝", "blue"),
            _opt("#8b5cf6", "紫色", "紫", "purple", "violet"),
            _opt("#ec4899", "粉色", "粉", "pink"),
            _opt("#f4f4f5", "白色", "白", "white"),
            _opt("#94a3b8", "灰色", "灰", "gray", "grey"),
        ),
    ),
    SettingEntry(
        "opacity", {"zh": "窗口透明度", "en": "Window Opacity"}, "interface", "percent",
        {
            "zh": ("透明度", "不透明度", "透明", "窗口透明"),
            "en": ("opacity", "transparent", "transparency"),
        },
        minimum=30, maximum=100, suffix="%",
    ),
    SettingEntry(
        "ui_font_size", {"zh": "界面字体大小", "en": "UI Font Size"}, "interface", "int",
        {
            "zh": ("界面字体", "界面字号", "字体大小", "字号", "界面文字大小"),
            "en": ("ui font", "font size", "interface font"),
        },
        minimum=10, maximum=24, suffix="px",
    ),
    # ── 特效 ────────────────────────────────────────────────────────────
    SettingEntry(
        "fx_level", {"zh": "光效强度", "en": "Effects Intensity"}, "effects", "choice",
        {
            "zh": ("光效", "特效", "动画", "光晕", "流光", "星点", "效果", "光效等级", "特效强度", "档位"),
            "en": ("fx", "effects", "animation", "glow", "aurora", "motes", "intensity"),
        },
        (
            _opt(0, "关闭", "关掉", "关", "无特效", "不要特效", "off", "none"),
            _opt(1, "柔和", "轻微", "轻柔", "低", "subtle", "gentle", "low"),
            _opt(2, "标准", "默认", "适中", "standard", "normal", "medium"),
            _opt(3, "华丽", "炫彩", "花哨", "最高", "强", "fancy", "extravagant", "high"),
        ),
    ),
    # ── 智能 ────────────────────────────────────────────────────────────
    SettingEntry(
        "smart_unseen_enabled", {"zh": "自动更改输出", "en": "Adaptive Output"}, "smart", "bool",
        {
            "zh": ("自动改变输出", "未出现加权", "未出现结果加权", "新结果加权", "未输出过", "自适应输出", "智能输出", "自动调整输出"),
            "en": ("adaptive output", "unseen", "novelty", "new result boost", "auto change output"),
        },
    ),
    SettingEntry(
        "smart_unseen_strength", {"zh": "加权强度", "en": "Boost Strength"}, "smart", "percent",
        {
            "zh": ("权重强度", "权重", "加权", "强度", "加权力度", "未出现权重"),
            "en": ("strength", "boost", "weight"),
        },
        minimum=0, maximum=100, suffix="%",
    ),
    SettingEntry(
        "smart_auto_stop_enabled", {"zh": "自动定格", "en": "Auto Stop"}, "smart", "bool",
        {
            "zh": ("自动停止", "定时停止", "自动停", "自动结束", "自动锁结果"),
            "en": ("auto stop", "autostop", "auto-stop"),
        },
    ),
    SettingEntry(
        "smart_auto_stop_seconds", {"zh": "自动定格时间", "en": "Auto Stop Delay"}, "smart", "int",
        {
            "zh": ("定格时间", "等待时间", "时长", "秒数", "秒", "自动定格秒数"),
            "en": ("auto stop seconds", "auto stop delay", "delay", "seconds", "duration"),
        },
        minimum=1, maximum=60, suffix="秒",
    ),
    # ── 输出 ────────────────────────────────────────────────────────────
    SettingEntry(
        "num_type", {"zh": "数字类型", "en": "Number Type"}, "output", "choice",
        {
            "zh": ("类型", "结果类型", "数型", "数据格式", "生成什么数"),
            "en": ("number type", "num type", "result type", "data type"),
        },
        (
            _opt("rational", "有理数", "分数", "rational", "fraction"),
            _opt("positive", "正整数", "正数", "positive integer", "positive"),
            _opt("integer", "整数", "整型", "integer", "int"),
            _opt("decimal", "小数", "浮点数", "浮点", "decimal", "float"),
        ),
    ),
    SettingEntry(
        "range_min", {"zh": "最小值", "en": "Minimum"}, "output", "number",
        {
            "zh": ("最小", "下限", "范围下限", "范围最小值", "范围", "起始值", "从哪里开始"),
            "en": ("min", "minimum", "range min", "lower bound", "start", "from"),
        },
        minimum=-1e9, maximum=1e9,
    ),
    SettingEntry(
        "range_max", {"zh": "最大值", "en": "Maximum"}, "output", "number",
        {
            "zh": ("最大", "上限", "范围上限", "范围最大值", "范围", "结束值"),
            "en": ("max", "maximum", "range max", "upper bound", "end", "to"),
        },
        minimum=-1e9, maximum=1e9,
    ),
    SettingEntry(
        "count", {"zh": "数字个数", "en": "Result Count"}, "output", "int",
        {
            "zh": ("结果个数", "结果数量", "数量", "个数", "计数", "几个", "生成个数", "输出个数", "要几个", "条数"),
            "en": ("count", "number of results", "result count", "results", "how many"),
        },
        minimum=1, maximum=8,
    ),
    SettingEntry(
        "result_font_size", {"zh": "结果字体大小", "en": "Result Font Size"}, "output", "int",
        {
            "zh": ("结果字体", "结果字号", "数字大小", "数字字号", "字体大小", "大字"),
            "en": ("result font", "result size", "number size", "digit size"),
        },
        minimum=24, maximum=160, suffix="px",
    ),
    SettingEntry(
        "pair_symbol", {"zh": "配对符号", "en": "Pair Symbol"}, "output", "choice",
        {
            "zh": ("符号", "连接符", "配对", "连接符号", "中间符号"),
            "en": ("pair", "pair symbol", "separator", "join symbol"),
        },
        (
            _opt("none", "无", "不要", "none", "nothing"),
            _opt("plus", "加号", "加", "plus", "+"),
            _opt("times", "乘号", "乘", "times", "×", "x"),
        ),
    ),
    SettingEntry(
        "sequential", {"zh": "轮播模式", "en": "Sequential Rolling"}, "output", "bool",
        {
            "zh": ("顺序递增", "顺序", "轮播", "递增", "顺序模式"),
            "en": ("sequential", "rolling", "sequence", "increment"),
        },
    ),
    SettingEntry(
        "interval_ms", {"zh": "变换速度", "en": "Change Speed"}, "output", "int",
        {
            "zh": ("滚动速度", "切换速度", "速度", "间隔", "毫秒", "刷新间隔"),
            "en": ("interval", "speed", "change speed", "ms", "milliseconds"),
        },
        minimum=10, maximum=1000, suffix="ms",
    ),
    SettingEntry(
        "unique", {"zh": "停止时去重", "en": "Unique Results"}, "output", "bool",
        {
            "zh": ("去重", "不重复", "结果去重", "互不相同", "不出现重复", "重复"),
            "en": ("unique", "dedupe", "distinct", "no duplicates", "duplicate"),
        },
    ),
    SettingEntry(
        "decimal_places", {"zh": "小数位数", "en": "Decimal Places"}, "output", "int",
        {
            "zh": ("保留小数", "小数位", "精度", "小数点后"),
            "en": ("decimals", "decimal places", "precision", "decimal digits"),
        },
        minimum=1, maximum=6,
    ),
    SettingEntry(
        "random_source", {"zh": "随机源", "en": "Random Source"}, "output", "choice",
        {
            "zh": ("随机数来源", "随机方式", "随机模式", "真随机", "伪随机"),
            "en": ("random source", "source", "rng", "true random", "pseudo random"),
        },
        (
            _opt("pseudo", "伪随机", "伪随机数", "快速", "pseudo", "fast"),
            _opt("crypto", "加密级真随机", "真随机", "加密随机", "加密级", "crypto", "true random", "secure"),
        ),
    ),
    # ── 通知 ────────────────────────────────────────────────────────────
    SettingEntry(
        "sound_launch", {"zh": "启动音", "en": "Launch Sound"}, "notice", "bool",
        {
            "zh": ("启动声音", "启动提示音", "开启提示音", "打开程序的声音"),
            "en": ("launch sound", "startup sound", "open sound"),
        },
    ),
    SettingEntry(
        "sound_start", {"zh": "开始音", "en": "Start Sound"}, "notice", "bool",
        {
            "zh": ("开始声音", "滚动音", "开始提示音", "开始滚动的声音"),
            "en": ("start sound", "rolling sound", "start beep"),
        },
    ),
    SettingEntry(
        "sound_stop", {"zh": "停止音", "en": "Stop Sound"}, "notice", "bool",
        {
            "zh": ("停止声音", "停止提示音", "结束音", "定格的声音"),
            "en": ("stop sound", "end sound", "stop beep"),
        },
    ),
)

SETTING_BY_ID: dict[str, SettingEntry] = {entry.id: entry for entry in SETTING_INDEX}

_ON_ALIASES = ("开启", "打开", "启用", "on", "enable", "enabled", "true")
_OFF_ALIASES = ("关闭", "关掉", "禁用", "停用", "off", "disable", "disabled", "false", "不要")
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
_HEX_RE = re.compile(r"#[0-9a-f]{6}\b")


def _normalize(text: str) -> str:
    raw = unicodedata.normalize("NFKC", str(text)).strip().lower()
    return re.sub(r"\s+", " ", raw)


def _compact(text: str) -> str:
    return re.sub(r"[\s,，。.;；:：、!！?？\"'“”]+", "", text)


def _has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text))


def _term_hit(term: str, q: str, compact_q: str) -> float:
    """返回某个检索词与查询的匹配得分；0 表示未命中。"""
    term = _normalize(term)
    if not term:
        return 0.0
    if term == q:
        return 100.0 + len(term)
    if _has_cjk(term):
        if term in q:
            return 20.0 + len(term) * 3.0
        compact_term = _compact(term)
        if compact_term and compact_term in compact_q:
            return 10.0 + len(compact_term) * 2.0
        return 0.0
    # 纯 ASCII 检索词按词边界匹配，避免 int 命中 interval 这类误伤
    pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
    if re.search(pattern, q):
        return 20.0 + len(term) * 3.0
    return 0.0


def _alias_hit(alias: str, q: str, compact_q: str) -> bool:
    alias = _normalize(alias)
    if not alias:
        return False
    if _has_cjk(alias) or not re.search(r"[a-z0-9]", alias):
        return _compact(alias) in compact_q
    pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
    return bool(re.search(pattern, q))


def _best_alias(q: str, compact_q: str, options: tuple[Option, ...]) -> Any | None:
    """在选项别名中找最长命中，返回对应值。"""
    best_value: Any | None = None
    best_length = 0
    for option in options:
        for alias in option.aliases:
            if _alias_hit(alias, q, compact_q):
                length = len(_compact(alias))
                if length > best_length:
                    best_length = length
                    best_value = option.value
    return best_value


def _clamp(value: float, entry: SettingEntry) -> float:
    if entry.minimum is not None:
        value = max(value, float(entry.minimum))
    if entry.maximum is not None:
        value = min(value, float(entry.maximum))
    return value


def _parse_value(entry: SettingEntry, raw: str, q: str, compact_q: str) -> Any | None:
    """从句子里解析用户想设置的值；没提到具体值就返回 None。"""
    if entry.kind == "choice":
        return _best_alias(q, compact_q, entry.options)
    if entry.kind == "bool":
        return _best_alias(
            q, compact_q,
            (
                Option(False, _OFF_ALIASES),
                Option(True, _ON_ALIASES),
            ),
        )
    if entry.kind == "color":
        match = _HEX_RE.search(raw)
        if match:
            return match.group(0)
        alias_value = _best_alias(q, compact_q, entry.options)
        if isinstance(alias_value, str) and alias_value.startswith("#"):
            return alias_value
        return None
    if entry.kind in ("int", "number", "percent"):
        numbers = _NUMBER_RE.findall(q)
        if not numbers:
            return None
        number_text = numbers[0]
        # 范围类设置：支持「范围 1 到 10 / 从 1 到 10」两个数字
        if entry.kind == "number" and entry.id in ("range_min", "range_max") and len(numbers) >= 2:
            has_range_words = any(word in q for word in ("到", "至", "~", "范围", "from", "to", "-"))
            if has_range_words:
                number_text = numbers[0] if entry.id == "range_min" else numbers[1]
        value = float(number_text)
        value = _clamp(value, entry)
        if entry.kind == "int":
            return int(round(value))
        if entry.kind == "percent":
            return int(round(value))
        if value.is_integer() and entry.id in ("range_min", "range_max"):
            return int(value)
        return value
    return None


def search_settings(query: str, language: str = "zh", limit: int = 8) -> list[SearchMatch]:
    """按查询给所有设置项打分，返回最相关的若干项（含解析出的目标值）。"""
    raw = _normalize(query)
    if not raw:
        return []
    q = raw
    compact_q = _compact(raw)
    matches: list[tuple[float, int, SearchMatch]] = []
    for order, entry in enumerate(SETTING_INDEX):
        term_score = 0.0
        for term in entry.terms(language):
            term_score = max(term_score, _term_hit(term, q, compact_q))
        if term_score <= 0.0:
            continue
        value = _parse_value(entry, raw, q, compact_q)
        score = term_score + (15.0 if value is not None else 0.0)
        matches.append((score, order, SearchMatch(entry=entry, score=score, value=value)))
    matches.sort(key=lambda item: (-item[0], item[1]))
    result = [match for _, _, match in matches[: max(0, int(limit))]]
    return result

"""会话统计的数据整理（不依赖 Qt，便于单元测试）。

统计窗口需要的不是一堆原始数字，而是：
- 柱状图：类别少时逐个结果展示；结果很细/很多时自动按数值范围分箱，
  避免几十上百根柱子挤在一起；
- 饼图：最多展示出现次数最多的若干项，其余合并为「其它」；
- 摘要：总数、不同结果数、出现最多、平均值、中位数。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

Number = int | float
Formatter = Callable[[Number], str]


@dataclass(frozen=True)
class BarDatum:
    """柱状图的一根柱子。label_lines 供界面按两行绘制区间标签。"""

    label: str
    count: int
    label_lines: tuple[str, ...] = ()
    start: float | None = None
    end: float | None = None


@dataclass(frozen=True)
class SliceDatum:
    """饼图的一块；is_other 表示这是合并后的「其它」。"""

    label: str
    count: int
    is_other: bool = False


@dataclass(frozen=True)
class ChartData:
    total: int
    distinct: int
    max_count: int
    top_label: str
    top_count: int
    mean: float
    median: float
    mode: str                 # "values" 逐值柱状图 / "bins" 数值区间分布
    bars: tuple[BarDatum, ...]
    slices: tuple[SliceDatum, ...]
    others: int               # 被合并进「其它」的不同结果数量
    bin_count: int
    min_value: float
    max_value: float


def _value_at(sorted_items: list[tuple[Number, int]], position: int) -> float:
    """返回按次数展开后第 position（从 1 开始）个位置上的数值。"""
    cumulative = 0
    for value, count in sorted_items:
        cumulative += count
        if cumulative >= position:
            return float(value)
    return float(sorted_items[-1][0])


def build_chart_data(
    counts: Mapping[Number, int],
    format_value: Formatter,
    *,
    max_bars: int = 8,
    max_slices: int = 6,
    other_label: str = "其它",
    max_bins: int | None = None,
) -> ChartData | None:
    """把结果频次映射整理为图表数据；没有数据时返回 None。"""
    items: list[tuple[Number, int]] = []
    for value, count in counts.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        count = int(count)
        if count > 0:
            items.append((value, count))
    if not items:
        return None

    total = sum(count for _, count in items)
    distinct = len(items)
    by_count = sorted(items, key=lambda pair: (-pair[1], float(pair[0])))
    max_count = by_count[0][1]
    top_value, top_count = by_count[0]

    # 数值升序（按次数排序时同频值已按数值升序，这里再显式排序一次）
    numeric = sorted(items, key=lambda pair: float(pair[0]))
    min_value = float(numeric[0][0])
    max_value = float(numeric[-1][0])
    mean = sum(float(value) * count for value, count in items) / total
    if total % 2 == 1:
        median = _value_at(numeric, (total + 1) // 2)
    else:
        median = (_value_at(numeric, total // 2) + _value_at(numeric, total // 2 + 1)) / 2.0

    # 饼图：Top-N + 其它
    top = by_count[:max_slices]
    slices = [SliceDatum(format_value(value), count) for value, count in top]
    others = distinct - len(top)
    if others > 0:
        other_count = sum(count for _, count in by_count[max_slices:])
        slices.append(SliceDatum(other_label, other_count, True))

    # 柱状图：少量结果逐值显示；结果太细太多时按数值范围等宽分箱
    mode = "values"
    bars: list[BarDatum] = []
    bin_count = 0
    if distinct <= max(1, int(max_bars)) or max_value <= min_value:
        for value, count in numeric:
            label = format_value(value)
            bars.append(BarDatum(label=label, count=count, label_lines=(label,)))
    else:
        mode = "bins"
        bin_count = min(int(max_bins or max_bars), distinct)
        bin_count = max(1, bin_count)
        width = (max_value - min_value) / bin_count
        buckets = [0] * bin_count
        for value, count in items:
            index = int((float(value) - min_value) / width)
            index = max(0, min(bin_count - 1, index))
            buckets[index] += count
        for index, count in enumerate(buckets):
            start = min_value + width * index
            end = max_value if index == bin_count - 1 else min_value + width * (index + 1)
            start_text = format_value(start)
            end_text = format_value(end)
            bars.append(
                BarDatum(
                    label=f"{start_text} – {end_text}",
                    count=count,
                    label_lines=(start_text, f"– {end_text}"),
                    start=start,
                    end=end,
                )
            )

    return ChartData(
        total=total,
        distinct=distinct,
        max_count=max_count,
        top_label=format_value(top_value),
        top_count=top_count,
        mean=mean,
        median=median,
        mode=mode,
        bars=tuple(bars),
        slices=tuple(slices),
        others=others,
        bin_count=bin_count,
        min_value=min_value,
        max_value=max_value,
    )

"""随机数生成核心逻辑，与界面完全解耦，可独立单元测试。

原程序用 10 个线程各自调用 random 并直接操作 Tk 控件；
这里把「生成」抽成纯函数，界面只负责展示。
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass
class EngineConfig:
    """一次生成所需的全部参数快照。"""

    num_type: str = "positive"   # positive / integer / decimal / rational
    range_min: float = 1.0
    range_max: float = 50.0
    decimal_places: int = 2
    source: str = "pseudo"       # pseudo 伪随机 / crypto 加密级真随机


@dataclass(frozen=True)
class NoveltyPolicy:
    """「自动更改输出」的未出现结果加权策略（只影响定格时的结果，不影响滚动展示）。

    seen_counts 记录本次会话里每个数值已经出现过的次数。未出现过的数值权重为 1；
    出现过的数值按次数衰减：强度 0 时不衰减（等同均匀随机），强度 1 时
    已出现过的数值在采样中会被直接跳过（没有可选的新值时才回退）。
    """

    strength: float = 0.6
    seen_counts: Mapping[int | float, int] = field(default_factory=dict)
    enabled: bool = True

    def acceptance(self, value: int | float) -> float:
        """返回已出现数值的相对权重（拒绝采样时的接受概率）；新数值始终为 1。"""
        if not self.enabled:
            return 1.0
        strength = max(0.0, min(1.0, float(self.strength)))
        if strength <= 0.0:
            return 1.0
        count = int(self.seen_counts.get(value, 0) or 0)
        if count <= 0:
            return 1.0
        # 出现 1 次时接受概率为 1-strength；出现越多，权重继续下降
        return max(0.0, 1.0 - strength) / (1.0 + 0.5 * strength * (count - 1))


class RandomEngine:
    """按配置生成随机数，支持单个、批量、去重与顺序轮播。"""

    def __init__(self, config: EngineConfig) -> None:
        self.config = config

    # ------------------------------------------------------------------ 内部

    def _rng(self) -> random.Random:
        """返回随机源：crypto 用 os.urandom 驱动的 SystemRandom。"""
        if self.config.source == "crypto":
            return random.SystemRandom()
        return random

    def _int_bounds(self) -> tuple[int, int]:
        """返回整数类型的 [下界, 上界]，自动校正顺序。"""
        lo = int(self.config.range_min)
        hi = int(self.config.range_max)
        if lo > hi:
            lo, hi = hi, lo
        return lo, hi

    def _base_bounds(self) -> tuple[int, int]:
        """整数类型实际可取的闭区间（正整数类型会把下界抬到 1，并保证 hi>=lo）。"""
        lo, hi = self._int_bounds()
        if self.config.num_type == "positive":
            lo = max(1, lo)
            hi = max(lo, hi)
        return lo, hi

    # ------------------------------------------------------------------ 对外

    def next_value(self) -> int | float:
        """生成单个值（不去重）。"""
        rng = self._rng()
        kind = self.config.num_type

        if kind == "positive":
            lo = max(1, int(self.config.range_min))
            hi = max(lo, int(self.config.range_max))
            return rng.randint(lo, hi)
        if kind == "integer":
            lo, hi = self._int_bounds()
            return rng.randint(lo, hi)

        value = rng.uniform(self.config.range_min, self.config.range_max)
        if kind == "decimal":
            return round(value, self.config.decimal_places)
        return value  # rational：保留完整精度

    def sample_unique(self, count: int) -> list[int | float]:
        """生成 count 个互不相同的值；范围不够时降级为允许重复，绝不卡死。"""
        return self._sample_unique_weighted(max(0, int(count)), None)

    def draw(
        self,
        count: int,
        *,
        unique: bool = False,
        novelty: NoveltyPolicy | None = None,
    ) -> list[int | float]:
        """按是否去重与新颖度策略生成一组结果。

        novelty 为空或关闭时与原逻辑完全一致；开启时对「没有输出过」的结果
        提高权重，强度由 NoveltyPolicy.strength（0-1）控制，并保证在可用
        数值充足时不会死循环，也不会破坏「结果互不相同」的约束。
        """
        count = max(0, int(count))
        if count == 0:
            return []
        active = novelty is not None and novelty.enabled and float(novelty.strength) > 0.0
        policy = novelty if active else None
        if unique:
            return self._sample_unique_weighted(count, policy)
        if policy is None:
            return [self.next_value() for _ in range(count)]

        rng = self._rng()
        result: list[int | float] = []
        budget = max(count * 600, 200)
        while len(result) < count and budget > 0:
            budget -= 1
            value = self.next_value()
            if self._accept(rng, value, policy):
                result.append(value)
        # 所有可选值都出现过（或强度极高导致连续拒绝）时回退为均匀随机
        while len(result) < count:
            result.append(self.next_value())
        return result

    def _accept(self, rng, value: int | float, policy: NoveltyPolicy | None) -> bool:
        if policy is None:
            return True
        probability = policy.acceptance(value)
        if probability >= 1.0:
            return True
        if probability <= 0.0:
            return False
        return rng.random() < probability

    def _sample_unique_weighted(
        self,
        count: int,
        policy: NoveltyPolicy | None,
    ) -> list[int | float]:
        """去重采样；policy 不为空时对已出现过的数值做拒绝采样（加权）。"""
        rng = self._rng()
        kind = self.config.num_type
        active = policy is not None

        # 不加权时保持原有快速路径：整数类型用 random.sample 一次到位
        if not active and kind in ("positive", "integer"):
            lo, hi = self._base_bounds()
            if hi - lo + 1 >= count:
                return rng.sample(range(lo, hi + 1), count)

        # 小数、范围不足或启用加权时：拒绝采样（批内去重 + 可选的新颖度过滤）
        result: list[int | float] = []
        picked: set[int | float] = set()
        budget = count * 600 if active else count * 500
        while len(result) < count and budget > 0:
            budget -= 1
            value = self.next_value()
            if value in picked:
                continue
            if active and not self._accept(rng, value, policy):
                continue
            picked.add(value)
            result.append(value)

        # 启用加权且预算耗尽（例如所有可选值都已出现过）：先从剩余可选值补齐，
        # 整数范围特别大或小数类型则继续随机抽取，仍保持批内尽量互异。
        if active and len(result) < count and kind in ("positive", "integer"):
            lo, hi = self._base_bounds()
            if hi - lo + 1 <= 200_000:
                remaining = [value for value in range(lo, hi + 1) if value not in picked]
                rng.shuffle(remaining)
                for value in remaining[: count - len(result)]:
                    picked.add(value)
                    result.append(value)

        # 实在凑不齐（例如范围只有 2 个数却要 4 个去重值）时用随机值补齐
        while len(result) < count:
            result.append(self.next_value())
        return result

    def sequential_value(self, counter: int) -> int:
        """顺序轮播：返回第 counter 个值（仅正整数/整数类型有意义）。"""
        lo, hi = self._int_bounds()
        if self.config.num_type == "positive":
            lo = max(1, lo)
        size = hi - lo + 1
        return lo + (counter % size) if size > 0 else lo

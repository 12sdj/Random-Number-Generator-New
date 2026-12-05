"""随机数生成核心逻辑，与界面完全解耦，可独立单元测试。

原程序用 10 个线程各自调用 random 并直接操作 Tk 控件；
这里把「生成」抽成纯函数，界面只负责展示。
"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class EngineConfig:
    """一次生成所需的全部参数快照。"""

    num_type: str = "positive"   # positive / integer / decimal / rational
    range_min: float = 1.0
    range_max: float = 50.0
    decimal_places: int = 2
    source: str = "pseudo"       # pseudo 伪随机 / crypto 加密级真随机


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
        rng = self._rng()
        kind = self.config.num_type

        # 整数类型直接用 random.sample，一次到位且保证去重
        if kind in ("positive", "integer"):
            lo, hi = self._int_bounds()
            if kind == "positive":
                lo = max(1, lo)
            pool = list(range(lo, hi + 1))
            if len(pool) >= count:
                return rng.sample(pool, count)

        # 小数或范围不足时：拒绝采样（记录已出现的值）
        result: list[int | float] = []
        seen: set[int | float] = set()
        budget = count * 500
        while len(result) < count and budget > 0:
            value = self.next_value()
            budget -= 1
            if value not in seen:
                seen.add(value)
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

"""配置管理：读写 %APPDATA%/RandomNumberGenerator/config.json。

原程序把语言、主题、三路声音、快捷页分散在 6 个 txt 文件里，
这里统一为一个 JSON 文件，缺项自动用默认值补齐。
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

APP_DIR_NAME = "RandomNumberGenerator"

# 所有配置项及其默认值（新增项只要加在这里即可，旧配置缺失时自动补默认）
DEFAULTS: dict[str, Any] = {
    "language": "zh",           # zh 中文 / en English
    "theme": "dark",            # dark 深色 / light 浅色
    "accent": "#4f8cff",        # 强调色（十六进制）
    "opacity": 100,             # 窗口透明度 30-100
    "num_type": "positive",     # positive 正整数 / integer 整数 / decimal 小数 / rational 有理数
    "range_min": 1,
    "range_max": 50,
    "count": 3,                 # 同时输出的结果数量 1-8
    "pair_symbol": "none",      # none 无 / plus 加号 / times 乘号
    "sequential": False,        # 轮播模式（顺序递增而非随机）
    "interval_ms": 30,          # 滚动间隔（毫秒，越小越快）
    "unique": True,             # 停止时结果去重
    "decimal_places": 2,        # 小数位数 1-6
    "random_source": "pseudo",  # pseudo 伪随机 / crypto 加密级真随机
    "sound_launch": True,
    "sound_start": True,
    "sound_stop": True,
    "ui_font_size": 13,         # 界面整体字体大小（px）
    "result_font_size": 72,     # 结果数字字体大小（px，单独设置）
    "fx_level": 2,              # 光效强度 0 关闭 / 1 柔和 / 2 标准 / 3 华丽
    "smart_unseen_enabled": False,   # 自动更改输出：给没出现过的结果加权
    "smart_unseen_strength": 60,     # 未出现结果加权强度 0-100
    "smart_auto_stop_enabled": False,  # 自动定格
    "smart_auto_stop_seconds": 3,      # 自动定格等待秒数 1-60
}

DEFAULT_KEYS = tuple(DEFAULTS.keys())


def app_dir() -> Path:
    """返回配置目录（Windows 下为 %APPDATA%/RandomNumberGenerator）。"""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home())
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    directory = Path(base) / APP_DIR_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory


class Config:
    """应用配置：启动时从 JSON 加载，`set`/`update` 后立即落盘。"""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else app_dir() / "config.json"
        self.data: dict[str, Any] = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        """读取配置文件，只合并已知键，未知键忽略。"""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(raw, dict):
            for key, value in raw.items():
                if key in DEFAULTS:
                    self.data[key] = value

    def save(self) -> None:
        """把当前配置写入 JSON 文件（UTF-8、缩进便于人工查看）。"""
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()

    def update(self, mapping: dict[str, Any]) -> None:
        self.data.update(mapping)
        self.save()

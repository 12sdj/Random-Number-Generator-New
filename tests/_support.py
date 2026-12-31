"""测试公共工具：离屏 Qt 平台与字体设置。"""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

# 必须在导入 PySide6 之前设置
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    _fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    if os.path.isdir(_fonts):
        os.environ.setdefault("QT_QPA_FONTDIR", _fonts)

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    """返回进程内唯一的 QApplication。"""
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def make_temp_dir() -> str:
    """创建测试用临时目录。

    默认使用系统临时目录；如果环境变量 RNG_TEST_TMPDIR 已设置则放在该目录下
    （用于系统临时目录不可写、但某个工作目录可写的受控环境）。
    """
    base = os.environ.get("RNG_TEST_TMPDIR") or tempfile.gettempdir()
    root = Path(base)
    root.mkdir(parents=True, exist_ok=True)
    while True:
        directory = root / f"rng_test_{uuid.uuid4().hex[:12]}"
        try:
            directory.mkdir()
        except FileExistsError:
            continue
        return str(directory)

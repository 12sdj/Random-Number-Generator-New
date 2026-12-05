"""随机数生成器（PySide6 版）程序入口。"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from rng.config import Config
from rng.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RandomNumberGenerator")

    config = Config()
    window = MainWindow(config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

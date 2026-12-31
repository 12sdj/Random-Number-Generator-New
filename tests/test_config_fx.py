"""配置中光效档位的默认值、旧配置兼容与持久化。"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from tests._support import make_temp_dir

from rng.config import Config


class FxConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = make_temp_dir()
        self.path = Path(self.tmp) / "config.json"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_fx_level_is_standard(self) -> None:
        cfg = Config(self.path)
        self.assertEqual(cfg.get("fx_level"), 2)

    def test_old_config_without_fx_level_gets_default(self) -> None:
        self.path.write_text(json.dumps({"theme": "light", "accent": "#ff8800"}), encoding="utf-8")
        cfg = Config(self.path)
        self.assertEqual(cfg.get("fx_level"), 2)
        self.assertEqual(cfg.get("theme"), "light")
        self.assertEqual(cfg.get("accent"), "#ff8800")

    def test_fx_level_persists(self) -> None:
        cfg = Config(self.path)
        for level in (0, 1, 2, 3):
            cfg.set("fx_level", level)
            self.assertEqual(Config(self.path).get("fx_level"), level)
            self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["fx_level"], level)

    def test_invalid_saved_value_survives_load_and_is_clamped_elsewhere(self) -> None:
        # Config 本身是原始键值存储；非法值由 normalize_fx_level / 窗口层兜底
        self.path.write_text(json.dumps({"fx_level": 99}), encoding="utf-8")
        self.assertEqual(Config(self.path).get("fx_level"), 99)


if __name__ == "__main__":
    unittest.main()

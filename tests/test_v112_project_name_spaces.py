import importlib.util
import json
import re
import sys
import time
import types
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILTIN = ROOT / "app" / "plugins" / "builtin"
RULES = json.loads((BUILTIN / "rules.json").read_text(encoding="utf-8-sig"))


def _load_module(name: str):
    spec = importlib.util.spec_from_file_location(f"spaced_{name}", BUILTIN / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ProjectNameSpaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._saved = {
            name: sys.modules.get(name)
            for name in ("plugin_runtime", "plugin_registry", "redis_store")
        }
        loaded = {}

        def load_plugin_module(name):
            if name not in loaded:
                loaded[name] = _load_module(name)
            return loaded[name]

        fake_runtime = types.ModuleType("plugin_runtime")
        fake_runtime.load_plugin_module = load_plugin_module

        fake_registry = types.ModuleType("plugin_registry")
        fake_registry.active_plugin_id = lambda: "builtin"
        fake_registry.active_rules = lambda: RULES
        fake_registry.builtin_section = lambda name, default=None: (
            RULES.get(name, default) if isinstance(default, dict) else default
        )

        fake_store = types.ModuleType("redis_store")
        fake_store.get_json = lambda key, default=None: default
        fake_store.set_json = lambda *args, **kwargs: None
        fake_store.get = lambda key, default=None: default
        fake_store.smembers = lambda *args, **kwargs: set()

        sys.modules["plugin_runtime"] = fake_runtime
        sys.modules["plugin_registry"] = fake_registry
        sys.modules["redis_store"] = fake_store

        cls.patterns = _load_module("register_code_patterns")
        cls.storage = _load_module("storage_impl")
        cls.code = _load_module("code_rules_impl")
        cls.code.reload_builtins()

    @classmethod
    def tearDownClass(cls):
        for name, module in cls._saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def test_trigger_rule_matches_spaced_project_name(self):
        rule = re.compile(self.storage.SAFE_PURE_CODE_TRIGGER_RULE, re.I | re.M)
        for text in (
            "光影Ultra hd movie server-30-Register_2dtLTJxvYL",
            "公告\n光影Ultra hd movie server-30-Register_2dtLTJxvYL\n",
            "1. 光影Ultra hd movie server-30-Register_2dtLTJxvYL",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(rule.search(text))

    def test_trigger_rule_keeps_rejecting_noise(self):
        rule = re.compile(self.storage.SAFE_PURE_CODE_TRIGGER_RULE, re.I | re.M)
        for text in (
            "🎁 奖品内容：光影Ultra hd movie server-30-Register_2dtLTJxvYL 注册码使用一次",
            "光影Ultra hd movie server-30-Register_2dtLTJxvYL 有效期7天",
            "已为您生成了 光影Ultra hd movie server-30-Register_",
            "光影Ultra hd movie server -30-Register_2dtLTJxvYL",
        ):
            with self.subTest(text=text):
                self.assertIsNone(rule.search(text))

    def test_old_trigger_rule_is_migrated(self):
        migrations = self.storage.KNOWN_REGEX_RULE_MIGRATIONS
        self.assertEqual(
            migrations[self.storage.LEGACY_PURE_CODE_TRIGGER_RULE_NO_PROJECT_SPACES],
            self.storage.SAFE_PURE_CODE_TRIGGER_RULE,
        )

    def test_extraction_returns_complete_spaced_code(self):
        text = "光影Ultra hd movie server-30-Register_2dtLTJxvYL"
        self.assertEqual(self.code._extract_markdown_register_renew_code(text), text)
        detail = self.code.extract_code_detail(text)
        self.assertEqual(detail.get("code"), text)
        self.assertEqual(
            detail.get("identity"),
            "strong_register_renew:光影Ultrahdmovieserver-30-Register_2dtLTJxvYL",
        )
        self.assertTrue(detail.get("safe"))

    def test_identity_is_stable_across_spacing(self):
        one = self.code.extract_code_detail(
            "光影Ultra hd movie server-30-Register_2dtLTJxvYL"
        )
        two = self.code.extract_code_detail(
            "光影Ultra  hd  movie  server-30-Register_2dtLTJxvYL"
        )
        self.assertEqual(one.get("identity"), two.get("identity"))

    def test_extraction_does_not_glue_trailing_text(self):
        for text in (
            "光影Ultra hd movie server-30-Register_2dtLTJxvYL 有效期7天",
            "光影Ultra hd movie server-30-Register_2dtLTJxvYL有效期7天",
        ):
            with self.subTest(text=text):
                detail = self.code.extract_code_detail(text)
                self.assertNotIn("有效期", str(detail.get("code") or ""))

    def test_compact_symbol_suffix_keeps_old_boundary(self):
        text = "帝服-30-Register_mK@nxdnuwU，艾特符号猜一个数字"
        self.assertEqual(
            self.code._extract_markdown_register_renew_code(text),
            "帝服-30-Register_mK@nxdnuwU",
        )

    def test_existing_compact_codes_unchanged(self):
        detail = self.code.extract_code_detail("NONAY-30-Register_abcd1234")
        self.assertEqual(detail.get("code"), "NONAY-30-Register_abcd1234")
        self.assertEqual(
            detail.get("identity"), "strong_register_renew:NONAY-30-Register_abcd1234"
        )

    def test_pathological_inputs_stay_fast(self):
        rule = re.compile(self.storage.SAFE_PURE_CODE_TRIGGER_RULE, re.I | re.M)
        line = re.compile(self.patterns.SPACED_REGISTER_RENEW_LINE_PATTERN, re.I | re.M)
        for sample in ("a" * 8000, "a " * 4000, ("a-" * 2000) + "30-", "光 影 " * 2000):
            for name, pattern in (("trigger", rule), ("line", line)):
                started = time.perf_counter()
                pattern.search(sample)
                elapsed = (time.perf_counter() - started) * 1000
                with self.subTest(pattern=name, size=len(sample)):
                    self.assertLess(elapsed, 50.0)


if __name__ == "__main__":
    unittest.main()

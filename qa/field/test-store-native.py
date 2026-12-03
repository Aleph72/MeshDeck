"""Verify the explicitly allowlisted native repeater capability."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("store_tool", ROOT / "bin/meshdeck-store.py")
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)


class NativeStore(unittest.TestCase):
    def test_legacy_catalog_remains_offline_only(self):
        root = ROOT / "store"
        legacy = store.verified((root / "catalog.json").read_bytes(), root / "public-key.pem")
        current = store.verified((root / "catalog-v2.json").read_bytes(), root / "public-key.pem")
        self.assertTrue(all(e["api"] == 1 and e["permissions"] == [] for e in legacy["apps"]))
        self.assertEqual([e for e in current["apps"] if e["api"] == 1], legacy["apps"])
        native = next(e for e in current["apps"] if e["id"] == "repeaters")
        self.assertEqual(native["permissions"], ["repeater-directory"])
        self.assertEqual(native["api"], 2)
        self.assertEqual(store.verified_app((root / "packages/repeaters.json").read_bytes(), root / "public-key.pem"), native)

    def test_capability_is_not_arbitrary(self):
        meta = json.loads((ROOT / "store/apps/repeaters/app.json").read_bytes())
        for override in ({"id": "other"}, {"api": 1}, {"permissions": []}, {"permissions": ["network"]},
                         {"permissions": ["repeater-directory", "gps"]}):
            with self.assertRaises(ValueError):
                store.validate_meta(dict(meta, **override))
        with self.assertRaisesRegex(ValueError, "native capability marker"):
            store.package_entry(meta, b"while true do end")

    def test_reference_install_remove(self):
        root = ROOT / "store"
        with tempfile.TemporaryDirectory() as temp:
            card = Path(temp)
            dest = store.install(root, root / "public-key.pem", card, "repeaters")
            self.assertEqual(store.verified_app(dest.read_bytes(), root / "public-key.pem")["api"], 2)
            store.uninstall(card, "repeaters")
            self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()

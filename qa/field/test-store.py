#!/usr/bin/env python3
"""Host checks for signed catalog, package integrity and source app."""
import base64
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("store_tool", ROOT / "bin/meshdeck-store.py")
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)


class SignedStore(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo" / "store"
        shutil.copytree(ROOT / "store", self.root)
        self.public = self.root / "public-key.pem"
        self.catalog = self.root / "catalog.json"
        self.package = self.root / "packages/stopwatch.json"

    def test_valid(self):
        self.assertEqual(store.check(self.root, self.public), 1)

    def tamper(self, path, callback):
        env = json.loads(path.read_bytes())
        payload = json.loads(base64.b64decode(env["payload"]))
        callback(payload)
        env["payload"] = base64.b64encode(store.canonical(payload)).decode()
        path.write_bytes(store.canonical(env))
        with self.assertRaisesRegex(ValueError, "signature rejected"):
            store.check(self.root, self.public)

    def test_catalog_tamper(self):
        self.tamper(self.catalog, lambda p: p["apps"][0].update(name="Fake"))

    def test_script_tamper(self):
        self.tamper(self.package, lambda p: p.update(script=store.b64(b"print('modified')")))

    def test_path_traversal(self):
        self.tamper(self.catalog, lambda p: p["apps"][0].update(id="../private"))
        meta = json.loads((self.root / "apps/stopwatch/app.json").read_bytes())
        meta["id"] = "../private"
        with self.assertRaisesRegex(ValueError, "invalid id"):
            store.validate_meta(meta)

    def test_permissions_denied(self):
        meta = json.loads((self.root / "apps/stopwatch/app.json").read_bytes())
        meta["permissions"] = ["network"]
        with self.assertRaisesRegex(ValueError, "unsupported"):
            store.validate_meta(meta)

    def test_truncated_download(self):
        self.package.write_bytes(self.package.read_bytes()[:-20])
        with self.assertRaises(ValueError):
            store.check(self.root, self.public)

    def test_wrong_signature(self):
        env = json.loads(self.package.read_bytes())
        sig = bytearray(base64.b64decode(env["signature"]))
        sig[-1] ^= 1
        env["signature"] = store.b64(sig)
        self.package.write_bytes(store.canonical(env))
        with self.assertRaisesRegex(ValueError, "signature rejected"):
            store.check(self.root, self.public)

    def test_install_remove(self):
        card = self.root / "test-card"
        dest = store.install(self.root, self.public, card, "stopwatch")
        self.assertEqual(store.verified_app(dest.read_bytes(), self.public)["id"], "stopwatch")
        self.assertEqual(store.install(self.root, self.public, card, "stopwatch"), dest)
        original = dest.read_bytes()
        self.package.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            store.install(self.root, self.public, card, "stopwatch")
        self.assertEqual(dest.read_bytes(), original)
        store.uninstall(card, "stopwatch")
        self.assertFalse(dest.exists())

    def test_upgrade_and_downgrade(self):
        card = Path(self.temp.name) / "card"
        key = Path(self.temp.name) / "test-key.pem"
        subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(key)], check=True)
        subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-out", str(self.public)], check=True)
        store.build(self.root, key)
        old_catalog, old_package = self.catalog.read_bytes(), self.package.read_bytes()
        dest = store.install(self.root, self.public, card, "stopwatch")
        meta_path = self.root / "apps/stopwatch/app.json"
        meta = json.loads(meta_path.read_bytes())
        next_version = meta["version"] + 1
        meta["version"] = next_version
        meta_path.write_text(json.dumps(meta))
        store.build(self.root, key)
        store.install(self.root, self.public, card, "stopwatch")
        self.assertEqual(store.verified_app(dest.read_bytes(), self.public)["version"], next_version)
        self.catalog.write_bytes(old_catalog)
        self.package.write_bytes(old_package)
        with self.assertRaisesRegex(ValueError, "downgrade refused"):
            store.install(self.root, self.public, card, "stopwatch")
        self.assertEqual(store.verified_app(dest.read_bytes(), self.public)["version"], next_version)

    def test_source_matches_signed_payload(self):
        pkg = store.verified(self.package.read_bytes(), self.public)
        self.assertEqual(store.decode(pkg["script"]), (self.root / "apps/stopwatch/main.lua").read_bytes())


if __name__ == "__main__":
    unittest.main()

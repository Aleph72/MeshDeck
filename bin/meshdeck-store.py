#!/usr/bin/env python3
"""Build and check signed MeshDeck Store packages (no private keys in repository)."""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "store"
MAX_SCRIPT = 8192
MAX_APPS = 24
MAX_ENVELOPE = 65536
DOMAIN = b"MeshDeck Store v1\n"
NATIVE_REPEATER_MARKER = b"-- MeshDeck native repeater directory v1\n"


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def b64(value):
    return base64.b64encode(value).decode("ascii")


def decode(value):
    return base64.b64decode(value, validate=True)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_meta(m):
    require(set(m) == {"id", "name", "version", "description", "permissions", "api"}, "metadata fields")
    require(isinstance(m["id"], str) and re.fullmatch(r"[a-z][a-z0-9-]{0,22}", m["id"]), "invalid id")
    for field, limit in (("name", 23), ("description", 95)):
        require(isinstance(m[field], str) and 0 < len(m[field]) <= limit and
                all(32 <= ord(c) < 127 for c in m[field]), "invalid " + field)
    require(type(m["version"]) is int and 1 <= m["version"] <= 2147483647, "invalid version")
    require(type(m["api"]) is int and (
        (m["api"] == 1 and m["id"] != "repeaters" and m["permissions"] == []) or
        (m["api"] == 2 and m["id"] == "repeaters" and m["permissions"] == ["repeater-directory"])
    ), "unsupported API or permissions")


def signed(payload, key):
    raw = canonical(payload)
    sig = subprocess.check_output(["openssl", "dgst", "-sha256", "-sign", str(key)], input=DOMAIN + raw)
    result = canonical({"payload": b64(raw), "signature": b64(sig)}) + b"\n"
    require(len(result) <= MAX_ENVELOPE, "envelope too large")
    return result


def verified(blob, public):
    require(len(blob) <= MAX_ENVELOPE, "envelope too large")
    env = json.loads(blob)
    require(set(env) == {"payload", "signature"}, "invalid envelope")
    raw, sig = decode(env["payload"]), decode(env["signature"])
    require(0 < len(sig) <= 80, "invalid signature length")
    with tempfile.NamedTemporaryFile() as f:
        f.write(sig)
        f.flush()
        rc = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(public),
                             "-signature", f.name], input=DOMAIN + raw,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    require(rc == 0, "signature rejected")
    payload = json.loads(raw)
    require(canonical(payload) == raw, "noncanonical payload")
    return payload


def package_entry(meta, script):
    validate_meta(meta)
    require(0 < len(script) <= MAX_SCRIPT and b"\x00" not in script, "invalid script")
    script.decode("utf-8")
    require(meta["api"] != 2 or script == NATIVE_REPEATER_MARKER, "invalid native capability marker")
    return dict(meta, bytes=len(script), sha256=hashlib.sha256(script).hexdigest())


def build(root, key):
    require(not key.resolve().is_relative_to(root.parent.resolve()), "private key must be outside repository")
    packages = root / "packages"
    packages.mkdir(exist_ok=True)
    entries = []
    for app in sorted((root / "apps").iterdir()):
        if not app.is_dir():
            continue
        meta = json.loads((app / "app.json").read_bytes())
        script = (app / "main.lua").read_bytes()
        entry = package_entry(meta, script)
        require(app.name == entry["id"], "directory/id mismatch")
        blob = signed({"type": "app", "entry": entry, "script": b64(script)}, key)
        path = packages / (entry["id"] + ".json")
        path.write_bytes(blob)
        entries.append(entry)
    require(0 < len(entries) <= MAX_APPS, "catalog size")
    legacy = [e for e in entries if e["api"] == 1]
    require(legacy, "API 1 catalog must not be empty")
    (root / "catalog.json").write_bytes(signed({"type": "catalog", "apps": legacy}, key))
    (root / "catalog-v2.json").write_bytes(signed({"type": "catalog", "apps": entries}, key))


def check(root, public):
    catalog = verified((root / "catalog.json").read_bytes(), public)
    require(set(catalog) == {"type", "apps"} and catalog["type"] == "catalog", "invalid catalog")
    entries = catalog["apps"]
    require(isinstance(entries, list) and 0 < len(entries) <= MAX_APPS, "catalog size")
    seen = set()
    for entry in entries:
        meta = {k: v for k, v in entry.items() if k not in ("bytes", "sha256")}
        validate_meta(meta)
        require(entry["id"] not in seen, "duplicate id")
        seen.add(entry["id"])
        package = verified((root / "packages" / (entry["id"] + ".json")).read_bytes(), public)
        require(set(package) == {"type", "entry", "script"} and package["type"] == "app", "invalid package")
        require(package["entry"] == entry, "catalog/package mismatch")
        require(package_entry(meta, decode(package["script"])) == entry, "script integrity mismatch")
    current = root / "catalog-v2.json"
    if current.exists():
        newer = verified(current.read_bytes(), public)
        require(newer.get("type") == "catalog" and isinstance(newer.get("apps"), list)
                and 0 < len(newer["apps"]) <= MAX_APPS, "invalid API 2 catalog")
        require([e for e in newer["apps"] if e.get("api") == 1] == entries, "legacy catalog mismatch")
        ids = set()
        for e in newer["apps"]:
            require(e["id"] not in ids, "duplicate id")
            ids.add(e["id"])
            require(verified_app((root / "packages" / (e["id"] + ".json")).read_bytes(), public) == e,
                    "catalog/package mismatch")
    return len(entries)


def verified_app(blob, public):
    package = verified(blob, public)
    require(set(package) == {"type", "entry", "script"} and package["type"] == "app", "invalid package")
    entry = package["entry"]
    meta = {k: v for k, v in entry.items() if k not in ("bytes", "sha256")}
    require(package_entry(meta, decode(package["script"])) == entry, "script integrity mismatch")
    return entry


def install(root, public, card, app_id):
    """Reference card layout: one signed file, validate before replacing it."""
    require(re.fullmatch(r"[a-z][a-z0-9-]{0,22}", app_id), "invalid id")
    catalog = verified((root / ("catalog-v2.json" if app_id == "repeaters" else "catalog.json")).read_bytes(), public)
    require(catalog.get("type") == "catalog", "invalid catalog")
    entries = [e for e in catalog["apps"] if e["id"] == app_id]
    require(len(entries) == 1, "app not in catalog")
    blob = (root / "packages" / (app_id + ".json")).read_bytes()
    entry = verified_app(blob, public)
    require(entry == entries[0], "catalog/package mismatch")
    directory = card / "meshdeck-store"
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / (app_id + ".json")
    if dest.exists():
        current = verified_app(dest.read_bytes(), public)
        require(current["id"] == app_id, "installed id mismatch")
        require(entry["version"] >= current["version"], "downgrade refused")
        if entry["version"] == current["version"]:
            require(entry == current, "version must change when content changes")
            return dest
    with tempfile.NamedTemporaryFile(dir=directory, prefix=".pending-", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            require(verified_app(tmp.read_bytes(), public) == entry, "write verification failed")
            os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
    return dest


def uninstall(card, app_id):
    require(re.fullmatch(r"[a-z][a-z0-9-]{0,22}", app_id), "invalid id")
    (card / "meshdeck-store" / (app_id + ".json")).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "check"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--key", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        parser.error("--key required for build") if args.key is None else None
        build(args.root, args.key)
    public = args.root / "public-key.pem"
    legacy = check(args.root, public)
    current = args.root / "catalog-v2.json"
    if current.exists():
        count = len(verified(current.read_bytes(), public)["apps"])
        print(f"Verified {legacy} API 1 app(s), {count} current app(s)")
    else:
        print(f"Verified {legacy} app(s)")


if __name__ == "__main__":
    main()

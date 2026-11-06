from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from helpers import make_adb

from hgms_lib.errors import HGMSError
from hgms_lib.recovery import BACKUP_SCHEMA, create_backup, rollback, rollback_plan
from hgms_lib.util import sha256_file


class RollbackSafetyTests(unittest.TestCase):
    def test_default_rollback_is_plan_only(self):
        plan = rollback()
        self.assertFalse(plan["executed"])
        self.assertIn("默认不连接设备", plan["guarantees"])
        detailed = rollback_plan()
        self.assertFalse(detailed["apply"])

    def test_apply_without_double_confirmation_cannot_touch_adb(self):
        adb, runner = make_adb(versions={})
        with self.assertRaises(HGMSError) as context:
            rollback(apply=True, confirm=False, manifest_path="unused.json", adb=adb)
        self.assertEqual(context.exception.code, "ROLLBACK_CONFIRMATION_REQUIRED")
        with self.assertRaises(HGMSError):
            rollback(apply=False, confirm=True, adb=adb)
        self.assertEqual(runner.calls, [])

    def make_manifest(self, root: Path) -> tuple[Path, Path]:
        apk = root / "base.apk"
        apk.write_bytes(b"original backup")
        manifest = {
            "schema": BACKUP_SCHEMA,
            "device": {"model": "ADY-AL10"},
            "packages": {
                "com.google.android.gsf": {
                    "apks": [{"file": "base.apk", "sha256": sha256_file(apk)}]
                }
            },
        }
        path = root / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return path, apk

    def test_confirmed_rollback_restores_and_enables_gsf(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest, apk = self.make_manifest(Path(temporary))
            adb, runner = make_adb(versions={})
            runner.extra_responses[("install", "-r", str(apk))] = (0, "Success", "")
            runner.extra_responses[("shell", "pm", "enable", "--user", "0", "com.google.android.gsf")] = (0, "enabled", "")
            result = rollback(apply=True, confirm=True, manifest_path=manifest, adb=adb)

            self.assertTrue(result["executed"])
            self.assertFalse(result["data_cleared"])
            self.assertIn(["install", "-r", str(apk)], runner.calls)
            self.assertIn(["shell", "pm", "enable", "--user", "0", "com.google.android.gsf"], runner.calls)
            self.assertFalse(any(call and call[0] == "uninstall" for call in runner.calls))
            self.assertFalse(any("clear" in call for call in runner.calls))

    def test_changed_backup_hash_blocks_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest, apk = self.make_manifest(Path(temporary))
            apk.write_bytes(b"tampered")
            adb, runner = make_adb(versions={})
            with self.assertRaises(HGMSError) as context:
                rollback(apply=True, confirm=True, manifest_path=manifest, adb=adb)
            self.assertEqual(context.exception.code, "BACKUP_HASH_MISMATCH")
            self.assertFalse(any(call and call[0].startswith("install") for call in runner.calls))


class BackupTests(unittest.TestCase):
    def test_explicit_backup_writes_manifest_but_never_uninstalls(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "chosen-backup"
            adb, runner = make_adb(versions={"com.google.android.gsf": ("12", "7567768")})
            result = create_backup(adb, output)

            self.assertEqual(result["status"], "completed")
            self.assertFalse(result["device_writes_performed"])
            self.assertTrue((output / "manifest.json").is_file())
            self.assertTrue((output / "apks" / "com.google.android.gsf" / "base.apk").is_file())
            self.assertFalse(any("uninstall" in call for call in runner.calls))
            self.assertFalse(any("clear" in call for call in runner.calls))


if __name__ == "__main__":
    unittest.main()

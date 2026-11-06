from __future__ import annotations

import json
import unittest

from helpers import DEFAULT_PROPS, DEFAULT_VERSIONS, make_adb

from hgms_lib.device import doctor, parse_netstat_5228, require_compatible_device, verify_device
from hgms_lib.errors import HGMSError
from hgms_lib.packages import load_lock
from hgms_lib.util import redact_data, redact_text


class DoctorTests(unittest.TestCase):
    def test_doctor_parses_device_google_and_microg_without_serial(self):
        adb, runner = make_adb(microg=("com.mgoogle.android.gms",))
        report = doctor(adb)

        self.assertEqual(report["device"]["model"], "ADY-AL10")
        self.assertEqual(report["device"]["harmonyos"], "4.2.0.245")
        self.assertEqual(report["device"]["android"], "12")
        self.assertEqual(report["device"]["sdk"], 31)
        self.assertEqual(report["device"]["abi"], "arm64-v8a")
        self.assertTrue(report["device"]["within_tested_scope"])
        self.assertEqual(report["packages"]["com.google.android.gms"]["version_name"], "23.36.14 (100400-567131450)")
        self.assertEqual(report["microg_detected"], ["com.mgoogle.android.gms"])
        serialized = json.dumps(report)
        self.assertNotIn("FAKE-SERIAL", serialized)
        self.assertFalse(any(call[:3] == ["shell", "dumpsys", "account"] for call in runner.calls))
        self.assertFalse(any("ro.serialno" in call for call in runner.calls))

    def test_harmony_next_is_refused(self):
        props = dict(DEFAULT_PROPS)
        props["ro.build.version.emui"] = "HarmonyOS NEXT"
        adb, runner = make_adb(props=props)
        report = doctor(adb)
        self.assertTrue(report["device"]["is_harmony_next"])
        self.assertFalse(report["device"]["compatible"])

        other, _ = make_adb(props=props)
        with self.assertRaises(HGMSError) as context:
            require_compatible_device(other)
        self.assertEqual(context.exception.code, "HARMONY_NEXT_UNSUPPORTED")

    def test_only_one_ready_device_is_accepted(self):
        adb, _ = make_adb(devices="List of devices attached\nONE\tdevice\nTWO\tdevice\n")
        with self.assertRaises(HGMSError) as context:
            doctor(adb)
        self.assertEqual(context.exception.code, "MULTIPLE_DEVICES")


class PrivacyAndLockTests(unittest.TestCase):
    def test_log_redaction_covers_serial_imei_and_account(self):
        raw = (
            "adb -s DEVICE123 shell getprop; DEVICE123 device\n"
            "imei=123456789012345 serialno: ABC123 user@example.com"
        )
        redacted = redact_text(raw)
        for secret in ("DEVICE123", "123456789012345", "ABC123", "user@example.com"):
            self.assertNotIn(secret, redacted)
        data = redact_data({"serial": "SERIAL", "nested": ["email=person@example.org"]})
        self.assertEqual(data["serial"], "<已脱敏>")
        self.assertNotIn("person@example.org", data["nested"][0])

    def test_package_lock_has_four_exact_components_and_google_certs(self):
        lock = load_lock()
        self.assertEqual(len(lock.specs), 4)
        by_name = {spec.package: spec for spec in lock.specs}
        self.assertEqual(by_name["com.google.android.gsf.login"].version_name, "7.1.2")
        self.assertEqual(by_name["com.google.android.gsf"].version_code, "31")
        self.assertEqual(by_name["com.google.android.gsf"].min_api, 31)
        self.assertEqual(by_name["com.google.android.gms"].variant, "100400-567131450")
        self.assertEqual(by_name["com.google.android.gms"].format, "apkm")
        self.assertEqual(by_name["com.android.vending"].min_api, 31)
        self.assertIn("f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83", lock.certificate_sha256)
        self.assertIn("7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053", lock.certificate_sha256)
        for spec in lock.specs:
            self.assertTrue(spec.release_url.startswith("https://www.apkmirror.com/"))
            self.assertTrue(spec.variant_url.startswith("https://www.apkmirror.com/"))


class VerifyTests(unittest.TestCase):
    def test_verify_enabled_gsf_warns_even_with_established_fcm(self):
        adb, runner = make_adb()
        report = verify_device(adb)
        self.assertEqual(report["status"], "warning")
        self.assertEqual(report["gsf"]["status"], "enabled")
        self.assertEqual(report["fcm_5228"]["status"], "connected")
        self.assertTrue(report["play_store_present"])
        self.assertTrue(all(item["status"] == "ok" for item in report["components"].values()))
        self.assertIn(["shell", "netstat", "-an"], runner.calls)

    def test_verify_accepts_disabled_user_gsf_as_final_state(self):
        dump = "versionCode=31\nversionName=12-7567768\ndisabled-user: true\n"
        adb, _ = make_adb(gsf_dump=dump)
        report = verify_device(adb)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["gsf"]["status"], "disabled")
        self.assertTrue(report["gsf"]["disabled_user"])

    def test_verify_marks_play_updates_without_failing(self):
        versions = dict(DEFAULT_VERSIONS)
        versions["com.google.android.gms"] = ("26.43.30 (190400-1006944126)", "264330029")
        dump = "versionCode=31\nversionName=12-7567768\ndisabled-user: true\n"
        adb, _ = make_adb(versions=versions, gsf_dump=dump)
        report = verify_device(adb)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["components"]["com.google.android.gms"]["status"], "updated")

    def test_missing_netstat_is_unknown_not_connected(self):
        adb, _ = make_adb(netstat="")
        report = verify_device(adb)
        self.assertEqual(report["status"], "warning")
        self.assertEqual(report["fcm_5228"]["status"], "unknown")
        self.assertIsNone(report["fcm_5228"]["established"])
        parsed = parse_netstat_5228("sh: netstat: not found")
        self.assertEqual(parsed["status"], "unknown")


if __name__ == "__main__":
    unittest.main()

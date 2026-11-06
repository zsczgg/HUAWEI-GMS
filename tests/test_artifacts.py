from __future__ import annotations

import io
import tempfile
import urllib.error
import unittest
import zipfile
from pathlib import Path

import helpers  # 配置 scripts 导入路径

from hgms_lib.artifacts import ArtifactVerifier, ToolResult, extract_apkm, install_plan
from hgms_lib.errors import HGMSError
from hgms_lib.fetch import APKMirrorClient, fetch_one
from hgms_lib.packages import load_lock

GOOD_CERT = "f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83"


class FakeToolRunner:
    def __init__(self, *, package="com.google.android.gms", version="23.36.14 (100400-567131450)", code="233614028", min_api=28, cert=GOOD_CERT):
        self.package = package
        self.version = version
        self.code = code
        self.min_api = min_api
        self.cert = cert
        self.calls = []

    def __call__(self, command, timeout):
        self.calls.append(command)
        if "apksigner" in Path(command[0]).name:
            return ToolResult(0, f"Signer #1 certificate SHA-256 digest: {self.cert}\n", "")
        if "aapt" in Path(command[0]).name:
            output = (
                f"package: name='{self.package}' versionCode='{self.code}' versionName='{self.version}'\n"
                f"sdkVersion:'{self.min_api}'\n"
            )
            return ToolResult(0, output, "")
        return ToolResult(1, "", "unexpected tool")


class ApkmTests(unittest.TestCase):
    def setUp(self):
        self.lock = load_lock()
        self.gms = self.lock.get("com.google.android.gms")

    def make_apkm(self, directory: Path) -> Path:
        archive = directory / "gms.apkm"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("base.apk", b"fake-base-apk")
            bundle.writestr("split_config.arm64_v8a.apk", b"fake-split-apk")
            bundle.writestr("manifest.json", b"{}")
        return archive

    def test_apkm_unpack_verify_and_install_multiple_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = self.make_apkm(root)
            tools = FakeToolRunner()
            verifier = ArtifactVerifier(self.lock, apksigner="apksigner", aapt="aapt", runner=tools, auto_detect=False)
            result = verifier.verify_artifact(archive, self.gms)

            self.assertEqual(result["format"], "apkm")
            self.assertEqual(result["signature_status"], "verified")
            self.assertEqual(len(result["apks"]), 2)
            apks = extract_apkm(archive, root / "out")
            self.assertEqual(apks[0].name, "base.apk")
            self.assertTrue(all(path.parent == root / "out" for path in apks))
            plan = install_plan(apks)
            self.assertTrue(plan["dry_run"])
            self.assertFalse(plan["executed"])
            self.assertEqual(plan["arguments"][:2], ["adb", "install-multiple"])

    def test_apkm_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "bad.apkm"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escape.apk", b"bad")
            with self.assertRaises(HGMSError) as context:
                extract_apkm(archive, root / "out")
            self.assertEqual(context.exception.code, "UNSAFE_APKM")
            self.assertFalse((root / "escape.apk").exists())

    def test_missing_apksigner_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            apk = Path(temporary) / "base.apk"
            apk.write_bytes(b"not-a-real-apk")
            verifier = ArtifactVerifier(self.lock, auto_detect=False)
            with self.assertRaises(HGMSError) as context:
                verifier.verify_apk(apk, self.gms)
            self.assertEqual(context.exception.code, "APKSIGNER_NOT_FOUND")

    def test_non_google_certificate_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            apk = Path(temporary) / "base.apk"
            apk.write_bytes(b"fake")
            tools = FakeToolRunner(cert="0" * 64)
            verifier = ArtifactVerifier(self.lock, apksigner="apksigner", aapt="aapt", runner=tools, auto_detect=False)
            with self.assertRaises(HGMSError) as context:
                verifier.verify_apk(apk, self.gms)
            self.assertEqual(context.exception.code, "APK_CERTIFICATE_UNTRUSTED")


class OfflineFetchTests(unittest.TestCase):
    def test_offline_incoming_is_verified_without_network(self):
        lock = load_lock()
        spec = lock.get("com.google.android.gsf.login")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            incoming = root / "incoming"
            incoming.mkdir()
            source = incoming / "Google-Account-Manager_7.1.2.apk"
            source.write_bytes(b"fake apk content")
            tools = FakeToolRunner(package=spec.package, version=spec.version_name, code="25", min_api=spec.min_api)
            verifier = ArtifactVerifier(lock, apksigner="apksigner", aapt="aapt", runner=tools, auto_detect=False)
            result = fetch_one(spec, verifier, offline=True, incoming=incoming, output_dir=root / "out")

            self.assertTrue(result["offline"])
            self.assertEqual(result["status"], "verified")
            self.assertTrue(Path(result["file"]).is_file())
            self.assertFalse(result["installation"]["executed"])
            self.assertEqual(result["installation"]["arguments"][1], "install")
            self.assertNotIn(str(root / "out" / ".download"), result["file"])


class FakeResponse(io.BytesIO):
    def __init__(self, body, url, content_type):
        super().__init__(body)
        self.url = url
        self.headers = {"Content-Type": content_type}

    def geturl(self):
        return self.url


class APKMirrorTests(unittest.TestCase):
    def test_variant_page_direct_file_is_downloaded_without_real_network(self):
        lock = load_lock()
        spec = lock.get("com.google.android.gsf.login")
        download_url = "https://download.apkmirror.com/example/login.apk"
        responses = {
            spec.variant_url: FakeResponse(
                f'<html><a href="{download_url}">Download APK</a></html>'.encode(),
                spec.variant_url,
                "text/html",
            ),
            download_url: FakeResponse(b"fake apk", download_url, "application/vnd.android.package-archive"),
        }

        def opener(request, timeout):
            return responses[request.full_url]

        with tempfile.TemporaryDirectory() as temporary:
            tools = FakeToolRunner(package=spec.package, version=spec.version_name, code="25", min_api=spec.min_api)
            verifier = ArtifactVerifier(lock, apksigner="apksigner", aapt="aapt", runner=tools, auto_detect=False)
            result = fetch_one(
                spec,
                verifier,
                output_dir=temporary,
                client=APKMirrorClient(opener=opener),
            )
            self.assertEqual(result["source"], download_url)
            self.assertEqual(result["status"], "verified")

    def test_http_403_has_structured_manual_import_path(self):
        lock = load_lock()
        spec = lock.get("com.google.android.gsf.login")

        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

        with tempfile.TemporaryDirectory() as temporary:
            verifier = ArtifactVerifier(lock, auto_detect=False)
            with self.assertRaises(HGMSError) as context:
                fetch_one(
                    spec,
                    verifier,
                    output_dir=temporary,
                    client=APKMirrorClient(opener=opener),
                )
            self.assertEqual(context.exception.code, "APKMIRROR_HTTP_ERROR")
            self.assertIn("incoming_dir", context.exception.details)
            self.assertEqual(context.exception.details["variant_url"], spec.variant_url)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from helpers import ROOT  # 同时配置 scripts 导入路径

from hgms_lib.cli import build_parser, main


class CliTests(unittest.TestCase):
    def test_global_json_is_not_reset_by_subparser(self):
        args = build_parser().parse_args(["--json", "resources"])
        self.assertTrue(args.json)

    def test_resources_json_after_subcommand(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["resources", "--incoming", temporary, "--json"])
            payload = json.loads(output.getvalue())
            self.assertEqual(code, 0)
            self.assertTrue(payload["ok"])
            self.assertEqual(len(payload["data"]["google_components"]), 4)
            self.assertFalse(payload["data"]["third_party_lzplay"]["auto_download"])

    def test_ui_starts_local_service(self):
        output = io.StringIO()
        with patch("hgms_lib.web.serve") as serve, redirect_stdout(output):
            code = main(["ui", "--no-browser"])
        payload = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["data"]["status"], "stopped")
        self.assertTrue(payload["data"]["service_started"])
        serve.assert_called_once_with(host="127.0.0.1", port=8766, open_browser=False)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""
Unit tests for handling untrusted repo/branch/file names in repo_warden.py.

Run: python3 -m unittest -v test_untrusted_names
Pure functions only: no git, no files written.
"""
import json
import unittest

from repo_warden import parse_status_v2, script_json, tty_safe


class ScriptJsonTest(unittest.TestCase):
    def test_branch_cannot_close_script_tag(self):
        rows = [{"name": "a", "branch": "</script><img/src/onerror=alert(1)>"}]
        out = script_json(rows)
        self.assertNotIn("<", out)
        self.assertNotIn(">", out)
        self.assertNotIn("&", script_json([{"name": "a&b"}]))
        self.assertEqual(json.loads(out), rows)  # still valid JSON / JS literal

    def test_non_ascii_round_trips(self):
        rows = [{"name": "café x"}]
        out = script_json(rows)
        self.assertNotIn(" ", out)
        self.assertEqual(json.loads(out), rows)


class TtySafeTest(unittest.TestCase):
    def test_strips_escapes_and_newlines(self):
        self.assertEqual(tty_safe("ok\x1b]0;x\x07\nname"), "ok?]0;x??name")
        self.assertEqual(tty_safe("plain/name-1.2"), "plain/name-1.2")


class ParseStatusTest(unittest.TestCase):
    def test_branch_with_dots_and_ahead_behind(self):
        s = ("# branch.oid abc\n# branch.head release-1.2\n"
             "# branch.upstream origin/release-1.2\n# branch.ab +3 -1\n"
             "1 .M N... 100644 100644 100644 a b README.md\n? new.txt\n")
        self.assertEqual(parse_status_v2(s), ("release-1.2", 3, 1, 2))

    def test_detached_no_upstream_clean(self):
        s = "# branch.oid abc\n# branch.head (detached)\n"
        self.assertEqual(parse_status_v2(s), ("?", 0, 0, 0))

    def test_empty_output(self):
        self.assertEqual(parse_status_v2(""), ("?", 0, 0, 0))


if __name__ == "__main__":
    unittest.main()

"""내부 상태를 참조하지 않고 실제 진입점의 입출력만 확인한다."""

import re
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def hashes(output):
    return re.findall(r"^commit ([0-9a-f]+) ", output, re.MULTILINE)


class CLITests(unittest.TestCase):
    def run_cli(self, *commands):
        proc = subprocess.run(
            [sys.executable, "-B", "main.py"],
            cwd=ROOT,
            input="\n".join(commands) + "\n",
            capture_output=True,
            encoding="utf-8",
            timeout=8,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertTrue(proc.stdout.startswith("mini-git> "), proc.stdout)
        return [part.rstrip() for part in proc.stdout.split("mini-git> ")[1:]]

    def test_branch_log_paths_and_ancestors(self):
        out = self.run_cli(
            'iNiT "김 하나"', 'commit "첫 기록"', "branch topic",
            'COMMIT "main change"', "SWITCH topic", 'commit "topic change"',
            "log", "path 000002 000003", "path 000003 000002",
            "path 000002 000002", "ancestors 000003", "ancestors 000001",
            "log --sort-by=date", "log --sort-by=author", "QuIt", "commit ignored",
        )
        self.assertEqual(len(out), 15)
        self.assertIn("main", out[0])
        self.assertIn("김 하나", out[0])
        self.assertIn("[main 000001]", out[1])
        self.assertIn("topic", out[2])
        self.assertIn("[main 000002]", out[3])
        self.assertIn("topic", out[4])
        self.assertIn("[topic 000003]", out[5])
        self.assertRegex(out[6], r"commit 000001 \(김 하나, \d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
        for text in ("첫 기록", "main change", "topic change"):
            self.assertIn(text, out[6])
        for pos in (6, 12, 13):
            self.assertEqual(hashes(out[pos]), ["000001", "000002", "000003"])
        self.assertEqual(out[7], "Path: 000002->000001->000003")
        self.assertEqual(out[8], "Path: 000003->000001->000002")
        self.assertEqual(out[9], "Path: 000002")
        self.assertEqual(hashes(out[10]), ["000001"])
        self.assertEqual(out[11], "No ancestors")

    def test_disconnected_roots_and_empty_log(self):
        out = self.run_cli(
            "init user", "log", "branch empty", "commit left", "switch empty",
            "commit right", "path 000001 000002", "log", "exit", "log",
        )
        self.assertEqual(out[1], "No commits")
        self.assertEqual(out[6], "No path")
        self.assertEqual(hashes(out[7]), ["000001", "000002"])
        self.assertEqual(len(out), 9)

    def test_quoted_keyword_and_author(self):
        out = self.run_cli(
            'init "Alice Kim"', 'commit "Add LOGIN login"', 'commit "login add"',
            "commit logins", "search loGIN", 'SEARCH "ADD   login"',
            'SEARCH --author="Alice Kim"', 'search --author="alice kim"',
            "search unknown", "exit",
        )
        self.assertEqual(hashes(out[4]), ["000001", "000002"])
        self.assertEqual(hashes(out[5]), ["000001"])
        self.assertEqual(hashes(out[6]), ["000001", "000002", "000003"])
        self.assertEqual(out[7], "Found 0 commits.")
        self.assertEqual(out[8], "Found 0 commits.")

    def test_quoted_options_are_literal_search_terms(self):
        out = self.run_cli(
            "init Alice", 'commit "fix --debug flag"', "commit --author=Bob",
            'SEARCH "--debug"', "search '--debug flag'", 'search "--author=Bob"',
            'search --author="Bob"', "search --debug", "quit",
        )
        self.assertEqual(hashes(out[3]), ["000001"])
        self.assertEqual(hashes(out[4]), ["000001"])
        self.assertEqual(hashes(out[5]), ["000002"])
        self.assertEqual(out[6], "Found 0 commits.")
        self.assertEqual(out[7], "Invalid args")

    def test_bad_inputs_do_not_mutate_session(self):
        bad = [
            "branch", "commit", 'commit ""', 'commit "   "', 'COMMIT "open',
            "commit unquoted words", "switch a b", "log --sort-by=x",
            "log --sort-by date", "search --author=", "search --foo=Tom",
            "search --author Bob", "path unknown", "ancestors", "exit now",
        ]
        out = self.run_cli(
            "commit before", "init Alice", *bad, "switch missing",
            "path wrong 000001", "ancestors missing", "init Bob",
            "commit valid", "branch main", "log", "quit",
        )
        self.assertEqual(out[0], "Not initialized")
        self.assertEqual(out[2:2 + len(bad)], ["Invalid args"] * len(bad))
        tail = out[2 + len(bad):]
        self.assertEqual(tail[0], "Unknown branch: missing")
        self.assertEqual(tail[1], "Unknown commit: wrong")
        self.assertEqual(tail[2], "Unknown commit: missing")
        self.assertEqual(tail[3], "Already initialized")
        self.assertIn("[main 000001]", tail[4])
        self.assertEqual(tail[5], "Branch exists: main")
        self.assertEqual(hashes(tail[6]), ["000001"])
        self.assertIn("Alice", tail[6])

    def test_eof_and_new_process(self):
        self.run_cli("init Alice", "commit temporary")
        self.assertEqual(self.run_cli("log", "exit")[0], "Not initialized")

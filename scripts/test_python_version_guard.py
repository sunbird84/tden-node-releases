# © 2026 sunbird84
"""Every release-tooling entry script refuses an unsupported Python before doing any work.

An older interpreter imports these scripts but fails later at run time with errors that
do not name the cause, so each script checks sys.version_info right after `import sys`
and exits with code 1 and a message naming the required version.
每个入口脚本在 import sys 之后立即检查版本；旧解释器下以退出码 1 和明确提示结束。
"""

import ast
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
MINIMUM = (3, 12)
MESSAGE = "TDEN release tooling requires Python 3.12+"
# Runs a script as __main__ with sys.version_info replaced, so the guard is exercised on
# any interpreter (the hosted runner has no old Python). Scripts get only --help and run in
# an empty directory, so a missing guard cannot make them write or fetch anything.
SIMULATE = ("import runpy, sys; script = sys.argv[1]; sys.argv = [script, '--help']; "
            "sys.version_info = (3, 9, 6, 'final', 0); runpy.run_path(script, run_name='__main__')")


def production_scripts():
    return sorted(path for path in SCRIPTS.glob("*.py") if not path.name.startswith("test_"))


def old_interpreter():
    """An interpreter older than MINIMUM: TDEN_OLD_PYTHON, else a system python3 if it is old."""
    candidates = [os.environ.get("TDEN_OLD_PYTHON"), "/usr/bin/python3"]
    for candidate in filter(None, candidates):
        if not pathlib.Path(candidate).is_file():
            continue
        probe = subprocess.run([candidate, "-I", "-c", "import sys; print(*sys.version_info[:2])"],
                               capture_output=True, text=True)
        if probe.returncode == 0 and tuple(map(int, probe.stdout.split())) < MINIMUM:
            return candidate
    return None


class PythonVersionGuardTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="tden-version-guard-")
        self.addCleanup(temporary.cleanup)
        self.cwd = temporary.name

    def test_scripts_exist(self):
        self.assertGreaterEqual(len(production_scripts()), 7)

    def test_guard_is_the_first_statement_after_import_sys(self):
        for path in production_scripts():
            with self.subTest(script=path.name):
                body = ast.parse(path.read_text(encoding="utf-8")).body
                if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                    body = body[1:]
                self.assertGreaterEqual(len(body), 2)
                first, guard = body[0], body[1]
                self.assertIsInstance(first, ast.Import)
                self.assertEqual([alias.name for alias in first.names], ["sys"])
                self.assertIsInstance(guard, ast.If)
                self.assertEqual(ast.unparse(guard.test), "sys.version_info < " + repr(MINIMUM))
                self.assertEqual(len(guard.body), 1)
                self.assertIsInstance(guard.body[0], ast.Raise)
                self.assertIn("SystemExit", ast.unparse(guard.body[0]))
                self.assertIn(MESSAGE, ast.unparse(guard.body[0]))
                self.assertEqual(guard.orelse, [])

    def test_simulated_old_interpreter_exits_1_with_a_clear_message(self):
        for path in production_scripts():
            with self.subTest(script=path.name):
                run = subprocess.run([sys.executable, "-I", "-B", "-c", SIMULATE, str(path)],
                                     capture_output=True, text=True, timeout=60, cwd=self.cwd)
                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertIn(MESSAGE, run.stderr)
                self.assertIn("found 3.9.6", run.stderr)
                self.assertNotIn("Traceback", run.stderr)
                self.assertEqual(run.stdout, "")

    def test_real_old_interpreter_exits_1_with_a_clear_message(self):
        interpreter = old_interpreter()
        if interpreter is None:
            self.skipTest("no Python older than 3.12 found (set TDEN_OLD_PYTHON to run this check)")
        for path in production_scripts():
            with self.subTest(script=path.name, interpreter=interpreter):
                run = subprocess.run([interpreter, "-I", "-B", str(path), "--help"],
                                     capture_output=True, text=True, timeout=60, cwd=self.cwd)
                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertIn(MESSAGE, run.stderr)
                self.assertNotIn("Traceback", run.stderr)
                self.assertEqual(run.stdout, "")


if __name__ == "__main__":
    unittest.main()

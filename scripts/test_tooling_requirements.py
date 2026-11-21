# © 2026 sunbird84
"""The documented toolchain must cover the standard-library APIs the scripts use.

The hard floor comes from the APIs: hashlib.file_digest needs Python 3.11, and tarfile
extraction filters (PEP 706) exist in 3.12 and in the 3.8.17, 3.9.17, 3.10.12 and 3.11.4
security releases, so together they need 3.11.4. The declared and enforced minimum is
3.12, the hosted runner's Python (ubuntu-24.04). An older interpreter fails at run time,
not import time, so the documents say so and every entry script checks the version.
文档声明的工具链版本必须覆盖脚本实际使用的标准库接口；硬下限 3.11.4，声明并强制的最低版本为 3.12。
"""

import inspect
import os
import pathlib
import re
import tempfile
import unittest
from unittest.mock import patch

import test_candidate_source_lock as source_lock_tests

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DOCUMENTS = ("README.md", "LOCAL_PREVIEW.md")
# API pattern -> lowest Python release that provides it.
REQUIRED_APIS = {
    r"\bhashlib\.file_digest\(": (3, 11, 0),
    # PEP 706 filters: 3.12, backported to 3.8.17 / 3.9.17 / 3.10.12 / 3.11.4.
    r"\.extractall\([^)]*\bfilter\s*=": (3, 11, 4),
    r"\.extract\([^)]*\bfilter\s*=": (3, 11, 4),
}
SUPPORTED_MINIMUM = (3, 12)
WORKFLOW = ROOT / ".github" / "workflows" / "build-node-candidate.yml"


def production_scripts():
    return sorted(path for path in SCRIPTS.glob("*.py") if not path.name.startswith("test_"))


def required_python():
    required = (3, 0, 0)
    for path in production_scripts():
        text = path.read_text(encoding="utf-8")
        for pattern, version in REQUIRED_APIS.items():
            if re.search(pattern, text):
                required = max(required, version)
    return required


def declared_python(text):
    match = re.search(r"Python\s*(?:>=|≥|\\>=)\s*3\.(\d+)", text)
    return (3, int(match.group(1))) if match else None


class ToolingRequirementsTest(unittest.TestCase):
    def test_scripts_use_the_versioned_apis_this_test_knows(self):
        self.assertEqual(required_python(), (3, 11, 4))
        self.assertGreaterEqual(SUPPORTED_MINIMUM, required_python()[:2])

    def test_documents_declare_the_supported_minimum_python(self):
        for name in DOCUMENTS:
            text = (ROOT / name).read_text(encoding="utf-8")
            declared = declared_python(text)
            self.assertIsNotNone(declared, f"{name} does not declare a minimum Python version")
            self.assertEqual(declared, SUPPORTED_MINIMUM, f"{name} declares Python {declared}")

    def test_documents_do_not_misattribute_the_tar_filter_to_3_12_only(self):
        for name in DOCUMENTS:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r'filter="data"`?\s*\(3\.12\+\)', name)
            self.assertIn("3.11.4", text, f"{name} does not state the PEP 706 backport floor")

    def test_documents_declare_powershell_for_source_lock_checks(self):
        uses_pwsh = any('"pwsh"' in path.read_text(encoding="utf-8") for path in production_scripts())
        self.assertTrue(uses_pwsh)
        for name in DOCUMENTS:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(text, r"PowerShell 7|pwsh 7", f"{name} does not declare PowerShell 7 (pwsh)")
        self.assertIn("TDEN_REQUIRE_PWSH=1", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_local_preview_names_the_control_commit_rule(self):
        text = (ROOT / "LOCAL_PREVIEW.md").read_text(encoding="utf-8")
        self.assertIn("verification_code_sha256", text)
        self.assertIn("executing verifier differs from pinned clean source", text)
        self.assertRegex(text, r"new control commit")


class ScannerPrerequisiteTest(unittest.TestCase):
    """Scanner tests skip locally without pwsh or Deploy, and fail when TDEN_REQUIRE_PWSH=1."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="tden-scanner-prerequisite-")
        self.addCleanup(temporary.cleanup)
        self.deploy = pathlib.Path(temporary.name)
        scanner = self.deploy / "node-installer" / "assert-release-isolation.ps1"
        scanner.parent.mkdir(parents=True)
        scanner.write_text("# fixture\n", encoding="utf-8")

    def check(self, *, pwsh, required, deploy=None):
        environment = {key: value for key, value in os.environ.items() if key != "TDEN_REQUIRE_PWSH"}
        if required:
            environment["TDEN_REQUIRE_PWSH"] = "1"
        with patch.dict(os.environ, environment, clear=True), \
                patch.object(source_lock_tests.shutil, "which", return_value="/usr/bin/pwsh" if pwsh else None):
            source_lock_tests.require_scanner(self, deploy or self.deploy)

    def test_missing_pwsh_skips_locally(self):
        with self.assertRaises(unittest.SkipTest) as raised:
            self.check(pwsh=False, required=False)
        self.assertIn("pwsh", str(raised.exception))
        self.assertIn("TDEN_REQUIRE_PWSH=1", str(raised.exception))

    def test_missing_pwsh_fails_when_required(self):
        with self.assertRaises(AssertionError) as raised:
            self.check(pwsh=False, required=True)
        self.assertIn("pwsh", str(raised.exception))

    def test_missing_deploy_scanner_fails_when_required(self):
        with self.assertRaises(AssertionError) as raised:
            self.check(pwsh=True, required=True, deploy=self.deploy / "absent")
        self.assertIn("assert-release-isolation.ps1", str(raised.exception))

    def test_present_prerequisites_run(self):
        self.check(pwsh=True, required=True)

    def test_scanner_tests_are_gated(self):
        cases = source_lock_tests.CandidateSourceLockTests
        for name in ("test_manifested_synthetic_identity_and_runtime_hooks_fail_existing_scanner",
                     "test_clean_archive_passes_existing_scanner"):
            self.assertIn("require_scanner(self, self.args.deploy_source)", inspect.getsource(getattr(cases, name)))

    def test_hosted_unit_tests_require_pwsh(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        step = text[text.index("- name: Run source tests"):]
        step = step[:step.index("\n      - name:", 1)]
        self.assertRegex(step, r"\n        env:\n          TDEN_REQUIRE_PWSH: '1'\n")
        self.assertIn("python3 -m unittest discover -s scripts -p 'test_*.py' -v", step)


if __name__ == "__main__":
    unittest.main()

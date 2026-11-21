# © 2026 sunbird84
"""The documented toolchain must cover the standard-library APIs the scripts use.

hashlib.file_digest needs Python 3.11 and tarfile extraction filters need 3.12;
an older interpreter fails at run time, not import time, so the README must say so.
文档声明的工具链版本必须覆盖脚本实际使用的标准库接口。
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DOCUMENTS = ("README.md", "LOCAL_PREVIEW.md")
# API pattern -> first Python minor version that provides it.
VERSIONED_APIS = {
    r"\bhashlib\.file_digest\(": (3, 11),
    r"\.extractall\([^)]*\bfilter\s*=": (3, 12),
    r"\.extract\([^)]*\bfilter\s*=": (3, 12),
}


def production_scripts():
    return sorted(path for path in SCRIPTS.glob("*.py") if not path.name.startswith("test_"))


def required_python():
    required = (3, 0)
    for path in production_scripts():
        text = path.read_text(encoding="utf-8")
        for pattern, version in VERSIONED_APIS.items():
            if re.search(pattern, text):
                required = max(required, version)
    return required


def declared_python(text):
    match = re.search(r"Python\s*(?:>=|≥|\\>=)\s*3\.(\d+)", text)
    return (3, int(match.group(1))) if match else None


class ToolingRequirementsTest(unittest.TestCase):
    def test_scripts_use_the_versioned_apis_this_test_knows(self):
        self.assertGreaterEqual(required_python(), (3, 12))

    def test_documents_declare_the_minimum_python(self):
        required = required_python()
        for name in DOCUMENTS:
            text = (ROOT / name).read_text(encoding="utf-8")
            declared = declared_python(text)
            self.assertIsNotNone(declared, f"{name} does not declare a minimum Python version")
            self.assertGreaterEqual(declared, required, f"{name} declares Python {declared}, scripts need {required}")

    def test_documents_declare_powershell_for_source_lock_checks(self):
        uses_pwsh = any('"pwsh"' in path.read_text(encoding="utf-8") for path in production_scripts())
        self.assertTrue(uses_pwsh)
        for name in DOCUMENTS:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(text, r"PowerShell 7|pwsh 7", f"{name} does not declare PowerShell 7 (pwsh)")


if __name__ == "__main__":
    unittest.main()

# © 2026 sunbird84
import json
from pathlib import Path
import re
import unittest

import candidate_metadata as candidate


REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_SHARED_VECTORS = {
    "test-vectors/authenticated-enrollment-v1.json": (
        "8221a9c88638f3c5ad8d844b60d7ff0558403484978994e9e693a237ecfea22d",
        4971,
    ),
    "test-vectors/registration-operation-read-v1.json": (
        "2a38d745c820160858126863176ee77e6a014e822823ec8cb54020ce4dc734c5",
        946,
    ),
    "spec/testdata/token-payment-review-v1.json": (
        "7006a2c8a86e34f48de22f3e39f77a262b2b5403f0b55d16c0d1774835b91b39",
        1462,
    ),
    "vectors/presence-device-proof-v1.json": (
        "6280b71899e0b5284b57408ac8e73a58cafb53a362b0b3b44a9e305902b19f6d",
        3401,
    ),
    "test-vectors/openauth-qr-v2.json": (
        "c563496a7a135e49c956c7c189afc54b514e54ddf746b6bdb062d75c88393dc5",
        75757,
    ),
}


def extract_yaml_run_blocks(text):
    """Extract (line_no, script_text) pairs for every `run:` block in a GitHub Actions workflow."""
    lines = text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        m = re.match(r"^(\s*(?:-\s+)?)run:\s*(.*)$", raw)
        if not m:
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        rest = m.group(2).strip()
        if rest and not rest.startswith(("|", ">")):
            blocks.append((i + 1, rest))
            i += 1
            continue
        start_line = i + 1
        body = []
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if nxt.strip() == "":
                body.append(nxt)
                i += 1
                continue
            nxt_indent = len(nxt) - len(nxt.lstrip(" "))
            if nxt_indent <= indent:
                break
            body.append(nxt)
            i += 1
        blocks.append((start_line, "\n".join(body)))
    return blocks


class Audit20261226WorkflowAndManifestTests(unittest.TestCase):
    def test_workflows_have_zero_inline_inputs_in_run_blocks(self):
        for wf_name in ("build-node-candidate.yml", "promote-node-candidate.yml"):
            wf_path = REPO_ROOT / ".github" / "workflows" / wf_name
            self.assertTrue(wf_path.is_file(), f"missing workflow {wf_name}")
            text = wf_path.read_text(encoding="utf-8")
            blocks = extract_yaml_run_blocks(text)
            self.assertGreater(len(blocks), 0, f"no run blocks parsed in {wf_name}")
            for line_no, script in blocks:
                self.assertIsNone(
                    re.search(r"\$\{\{\s*inputs\.", script),
                    f"{wf_name}:{line_no} still interpolates inputs.* inside run: block",
                )

    def test_build_workflow_validates_inputs_via_env_and_pins_go_1_26_12(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "build-node-candidate.yml"
        text = wf_path.read_text(encoding="utf-8")
        self.assertNotIn("1.26.7", text, "stale Go 1.26.7 must be removed")
        self.assertRegex(text, r"go-version:\s*['\"]?1\.26\.12['\"]?")
        self.assertIn("Validate workflow inputs", text)
        for env_var in ("INPUT_CHAIN_REF", "INPUT_GATEWAY_REF", "INPUT_DEPLOY_REF", "INPUT_VERSION"):
            self.assertIn(env_var, text, f"missing env binding {env_var}")
        self.assertIn("[0-9a-f]{40}", text, "missing 40-hex commit ref validation regex")
        self.assertIn("$env:INPUT_CHAIN_REF", text)
        self.assertIn("$env:INPUT_GATEWAY_REF", text)
        self.assertIn("$env:INPUT_DEPLOY_REF", text)
        self.assertIn("$env:INPUT_VERSION", text)

    def test_candidate_metadata_pins_go_1_26_12_and_rejects_go_1_26_7(self):
        info = {
            "Path": "github.com/tden/tden-gateway/cmd/node-runtime-upgrade",
            "GoVersion": "go1.26.12",
            "Settings": [
                {"Key": k, "Value": v}
                for k, v in {
                    "GOOS": "linux",
                    "GOARCH": "amd64",
                    "CGO_ENABLED": "0",
                    "vcs": "git",
                    "vcs.revision": "2" * 40,
                    "vcs.modified": "false",
                }.items()
            ],
        }
        candidate.validate_helper_build(info, "2" * 40)
        info_old = dict(info, GoVersion="go1.26.7")
        with self.assertRaisesRegex(ValueError, "helper Go toolchain mismatch"):
            candidate.validate_helper_build(info_old, "2" * 40)

    def test_shared_spec_manifest_matches_pinned_vectors(self):
        manifest_path = REPO_ROOT / "scripts" / "fixtures" / "shared-spec" / "manifest.json"
        self.assertTrue(manifest_path.is_file(), f"missing {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("protocol"), "tden:ci-shared-spec-fixtures:v1")
        files = manifest.get("files")
        self.assertIsInstance(files, list)
        by_path = {}
        for item in files:
            self.assertIsInstance(item, dict)
            p = item.get("path")
            self.assertNotIn(p, by_path, f"duplicate manifest entry {p}")
            by_path[p] = (item.get("sha256"), item.get("bytes"))
        self.assertEqual(set(by_path.keys()), set(EXPECTED_SHARED_VECTORS.keys()))
        for rel_path, expected in EXPECTED_SHARED_VECTORS.items():
            self.assertEqual(by_path[rel_path], expected, f"manifest drift for {rel_path}")

        sibling_index = REPO_ROOT.parent / "tden-spec" / "vectors" / "INDEX.json"
        if sibling_index.is_file():
            idx = json.loads(sibling_index.read_text(encoding="utf-8"))
            idx_files = idx.get("files", {})
            for rel_path, (sha, size) in by_path.items():
                self.assertIn(rel_path, idx_files)
                self.assertEqual(idx_files[rel_path]["sha256"], sha)
                self.assertEqual(idx_files[rel_path]["bytes"], size)

    def test_public_ci_workflow_exists_and_runs_tests(self):
        ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
        self.assertTrue(ci_path.is_file(), "missing .github/workflows/ci.yml")
        text = ci_path.read_text(encoding="utf-8")
        self.assertNotIn("|| true", text)
        self.assertIn("pull_request", text)
        self.assertIn("workflow_dispatch", text)
        self.assertIn("unittest", text)
        self.assertIn("test_audit_20261226_workflow_and_manifest", text)


if __name__ == "__main__":
    unittest.main()

# tden-node-releases

[简体中文](README.zh.md) · English

Immutable, digest-verified **TDEN (Trusted Digital Ecosystem Network)** node release artifacts.

Official candidates are built by GitHub Actions from exact `tden-chain`, `tden-gateway`, and `tden-deploy` revisions. A candidate can be published as an explicit `preview` release for controlled installation tests; it cannot become `stable` until the multi-node acceptance suite passes. Publication preserves the exact archive digest and never rebuilds the package on an operator workstation or node.

## Release Flow

1. Run `Build TDEN node candidate` with exact Chain, Gateway, and Deploy commits.
2. Download that workflow artifact directly on validation nodes.
3. Complete clean install, join, synchronization, restart, interruption, TLS, SSH-hardening, public-lockdown, and upgrade acceptance using the same archive.
4. Run `Publish TDEN node candidate` with the candidate run ID, archive SHA-256, and release channel:
   - The default `preview` channel is intended for controlled installation tests only; it never replaces stable acceptance and does not update TUF targets or on-chain DAO policies.
   - The `stable` channel additionally requires a trusted acceptance run ID and the machine gate described in [ACCEPTANCE_GATE.md](ACCEPTANCE_GATE.md).

The promotion workflow verifies the successful build run, artifact file set, archive digest, size, source revisions, and candidate description before publishing the unchanged archive directly inside GitHub (without routing through operator machines or nodes). Both channels verify GitHub-hosted build attestations and uploaded asset digests. An interrupted preview draft with the same digest tag can be resumed; published releases are never overwritten.

Stable publication also requires the `stable-node-release` GitHub environment with required reviewers. When the deployment acceptance source is not configured, stable publication fails closed before creating or editing any release; an operator's PASS JSON or environment approval alone does not unblock it.

A published preview can be promoted to `stable` through the same workflow only after the acceptance gate passes. Promotion rechecks provenance and all three existing asset digests against the original candidate, skips asset upload, and updates only release metadata. Existing stable releases can never be replaced or downgraded.

`release-policy.json` pins the bootstrap trust-template and TUF-root digests accepted by both candidate construction and promotion. Rotating either root is a separate reviewed policy and client/Console release, not an ordinary node package update.

## Runtime Bundle Provenance

- New builds require `tden-node-runtime-upgrade` as a manifested, mode-`0755` Linux `amd64` ELF with clean Gateway Go/VCS metadata.
- `package-metadata.json` must bind `configuration_profile_sha256` to `configuration-profile.json` copied byte-for-byte from `deploy/node-installer/configuration-profile.json`, enforcing the exact four-field `tden:node-runtime-configuration-profile:v1` schema and nine role-to-binary mappings checked by Gateway `internal/nodecontrol/node_runtime_package.go`.
- `candidate-build.json` retains its v1 protocol and adds `runtime_bundle`, binding the workflow commit/attempt, exact repository commits, `package.sha256`, `package-metadata.json`, configuration profile, and `node-runtime-files.py`.
- A separate GitHub attestation covers `candidate-build.json` alongside the archive attestation; promotion requires both verified subjects from the exact build run, attempt, and workflow commit.
- Release Go binaries are gated against `tden_testhooks` build tags so test-only code can never ship in a release package.

## Local Regression Verification

```bash
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
```

Receipt fixtures test binding rules only, not cryptographic verification. Full GitHub verification requires completed build and publish workflow runs.

## License

AGPL-3.0; see repository license terms. © 2026 sunbird84.

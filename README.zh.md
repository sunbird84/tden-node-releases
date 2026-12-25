# tden-node-releases

简体中文 · [English](README.md)

**TDEN（可信数字生态网络）**不可变、经摘要校验的节点安装包发布仓库。

官方节点候选包由 GitHub Actions 根据 `tden-chain`、`tden-gateway` 与 `tden-deploy` 的精确提交构建。候选包可先作为 `preview`（预发布）渠道用于受控安装测试；在多节点验收套件全部通过前，严禁发布为 `stable`（稳定版）。发布过程严格保留原始归档摘要，绝不在运营者电脑或目标节点上重新编译打包。

## 发布流程

1. 指定精确的 Chain、Gateway 与 Deploy 提交，运行 `Build TDEN node candidate` 工作流构建候选包。
2. 直接在验收节点上下载该工作流产物。
3. 使用同一份原始归档包完成全新安装、入网、状态同步、重启恢复、中断恢复、TLS、SSH 加固、公共节点封闭与升级全套验收。
4. 携带候选构建 run ID、归档 SHA-256 与发布渠道运行 `Publish TDEN node candidate`：
   - 默认 `preview` 渠道仅用于受控安装测试，不能代替稳定版验收，也不会更新 TUF 授权或链上 DAO 策略。
   - `stable` 渠道须额外提供可信验收 run ID 并满足 [ACCEPTANCE_GATE.md](ACCEPTANCE_GATE.md) 规定的机械验收门禁。

晋升工作流在发布原包前会逐项校验构建状态、产物文件集合、归档摘要、文件大小、源码精确提交与候选描述，并直接在 GitHub 内部完成原包发布（不经运营者主机或节点中转）。两条渠道均校验 GitHub 托管构建证明（Attestation）与全部附件摘要；已发布版本永不覆写。

`stable` 发布受 `stable-node-release` GitHub 环境人工审核保护。当部署验收来源尚未配置时，`stable` 发布在创建或修改任何 Release 前即 fail-closed 失败；仅靠人工上传 PASS JSON 或环境审批无法绕过门禁。

已发布的预览版只有在通过可信验收门禁并复核原始三份附件摘要后，才能经同一工作流晋升为稳定版；晋升仅修改发布元数据，不重新上传附件，已有稳定版不允许替换或降级。

`release-policy.json` 固定锚定了候选构建与发布晋升所接受的引导信任模板摘要与 TUF 根摘要。轮换任一根信任均属于独立的评审策略与客户端/控制台发布，不属于常规节点升级包范围。

## 运行时组合包溯源（Runtime Bundle Provenance）

- 新构建要求包含清单登记、权限 `0755` 且带有干净 Go/VCS 元数据的 Linux `amd64` ELF 文件 `tden-node-runtime-upgrade`。
- `package-metadata.json` 必须通过 `configuration_profile_sha256` 逐字节绑定来自 `deploy/node-installer/configuration-profile.json` 的配置档（严格匹配 `tden:node-runtime-configuration-profile:v1` 四字段与 Gateway `internal/nodecontrol/node_runtime_package.go` 规定的 9 组角色-二进制映射），同时覆盖 `node-runtime-files.py`。
- `candidate-build.json` 保留 v1 协议并新增 `runtime_bundle`，绑定工作流提交/尝试号及各仓精确提交，并由独立的 GitHub Attestation 签名；晋升时同时校验归档与候选描述两份证明。
- 发布构建门禁禁止任何二进制携带 `tden_testhooks` 构建标签，确保测试专用代码绝不混入正式安装包。

## 本地回归检查

```bash
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
```

本地收据夹具仅验证绑定规则，不替代真实加密验签；完整核验需依赖 GitHub 构建与发布工作流实跑结果。

## 许可证

[GNU AGPL v3](LICENSE) · © 2026 sunbird84。

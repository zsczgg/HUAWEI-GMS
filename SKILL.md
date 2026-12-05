---
name: huawei-gms
description: 检查华为 HarmonyOS 4.x 手机并通过 ADB 引导非官方原生 GMS 部署。用户提到华为/鸿蒙安装谷歌框架、Google Play、GMS、microG 替换、Play 商店验证或回退时使用。提供只读诊断、独立组件下载与签名校验、备份、人工确认、部署验证和恢复流程；不用于 HarmonyOS NEXT。
---

# HUAWEI GMS

## 目标

使用本仓库的 CLI 和本地控制台完成可审计的 GMS 辅助部署。不要从原帖直接下载或安装 `GMSAPKS` 整包。Google 组件必须从 `config/packages.lock.json` 的独立来源获取并验证签名。

原帖仅作方法参考：https://www.toalan.com/archives/184/

## 不可跳过的规则

1. 先执行 `doctor`，向用户说明设备、系统和现有组件，再讨论写操作。
2. 不读取 `dumpsys account`、IMEI、序列号、Google 密码或二次验证码。
3. 不 Root、不解锁、不刷机、不清空数据、不删除原有 `Huawei/Backup`。
4. 卸载 microG/GMS 前必须备份，并单独取得明确确认。
5. “谷歌服务助手”恢复资源不是 Google 官方组件；不静默下载、不宣称安全。用户必须自行导入并单独确认。
6. 激活设备管理器前，明确提示其可能清除数据、修改锁屏密码；由用户在手机上操作或明确授权。
7. APKMirror 遇到反爬或验证码时停止自动下载，给出手动导入路径；不得换用来源不明镜像或绕过验证。
8. 缺少 `apksigner` 或签名不匹配时禁止安装。
9. HarmonyOS NEXT、SDK < 31 或设备状态不明时停止写操作。
10. 人工实测范围只有 ADY-AL10 / HarmonyOS 4.2.0.245。其他设备必须标为未实测，不能保证成功。

## 标准流程

执行步骤、返回值判定与交付格式见 [Agent 执行规范](README.md#agent-guide)。`fetch` 仅生成安装规划，本仓库没有 `install` 或 `deploy` 子命令。

### 1. 环境与设备检查

```bash
python scripts/hgms.py doctor
python scripts/hgms.py resources
```

解释兼容性和风险。若用户偏好图形界面，运行 `python scripts/hgms.py ui`。

### 2. 独立获取并校验 Google 组件

```bash
python scripts/hgms.py fetch
```

如自动下载失败，引导用户打开资源清单中的 APKMirror 变体页，手动下载到 `resources/incoming`，再执行：

```bash
python scripts/hgms.py fetch --offline
```

校验结果只代表包名、版本、文件哈希和签名符合白名单，不代表整个部署无风险。

### 3. 备份现有组件

让用户选择一个新的空目录，再执行：

```bash
python scripts/hgms.py backup --output "<用户选择的目录>"
```

备份不包含账号数据。不要把备份 APK 提交到 GitHub。

### 4. 引导部署

完整步骤见 `docs/workflow.md`。安装前再次确认用户接受非官方方案、第三方助手权限和功能限制。

Google 账户管理、GSF、Play 服务、Play 商店按文档顺序处理。遇到安装签名冲突时停止，不得直接卸载其他应用或清空数据。账号登录与二次验证必须由用户手动完成。

Play 商店真实下载测试前征得用户同意；测试应用应卸载。GSF 的 `disabled-user` 状态按实测流程处理，不将其描述为 Google 官方认证。

### 5. 验证与交付

```bash
python scripts/hgms.py verify
```

报告组件版本、GSF、Play 商店与 FCM 的真实结果。`unknown` 不得写成“正常”。Play 服务和商店自动更新为其他版本是正常状态，不应仅因版本不同而失败。

提醒用户：Google Pay、Android Auto、部分银行应用和严格 Play Integrity 校验可能不可用。

Play 商店提示设备未认证时，可忽略该提示并记录状态，不单独判定部署失败，不以消除提示为由执行重装、清空数据或修改 GSF。登录和下载故障应单独排查。

依赖 Google Play 服务定位接口的应用可能无法定位。`미니창고` 已有无法定位的用户反馈，但具体接口与原因尚未确认。应单独检查应用版本、定位权限、系统定位开关、网络与错误提示，并分别验证系统定位和应用内定位；不得根据商店或 FCM 验证结果推断定位功能正常。详细说明见 [已知问题](README.md#已知问题)。

## 回退

默认只生成计划：

```bash
python scripts/hgms.py rollback --manifest "<备份目录>/manifest.json"
```

只有用户明确要求实际恢复并再次确认后，才追加 `--apply --confirm`。不得一键清除数据。恢复后重新执行 `verify` 并如实报告状态。

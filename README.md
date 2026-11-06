# HUAWEI-GMS

面向华为 HarmonyOS 4.x 的**非官方原生 GMS 部署辅助工具**。提供中文本地控制台、命令行工具和 WorkBuddy Agent Skill，共用同一套可审计的 Python 核心。

> 不 Root、不解锁 Bootloader、不刷写系统分区。默认只读，不读取账号、IMEI 或序列号。

## 功能

- **设备检查**：识别型号、系统、SDK、ABI 与现有 Google / microG 组件。
- **独立下载**：从 APKMirror 获取指定组件，不采用原帖 `GMSAPKS` 整包。
- **安全校验**：检查 SHA-256、包名、版本与 Google 签名证书；校验失败即停止。
- **组件备份**：拉取 APK、生成 SHA-256 清单，不卸载、不清空数据。
- **部署验证**：检查组件、GSF `disabled-user`、Play 商店与 FCM 5228。
- **受控恢复**：默认只生成计划，实际恢复需要清单和双确认。
- **Agent 引导**：按 `SKILL.md` 处理人工登录、高敏权限确认和异常分支。

## 快速开始

要求：Python 3.10+、ADB、Android SDK Build-Tools（`aapt` 和 `apksigner`）。无需安装任何 Python 第三方依赖。

```bash
git clone https://github.com/zsczgg/HUAWEI-GMS.git
cd HUAWEI-GMS
python scripts/hgms.py ui
```

浏览器会打开本地控制台。服务只监听 `127.0.0.1`，关闭终端即可退出。

### 命令行

```bash
python scripts/hgms.py doctor       # 只读检查
python scripts/hgms.py resources    # 查看固定资源清单
python scripts/hgms.py fetch        # 下载并校验，不安装
python scripts/hgms.py verify       # 只读验证部署状态
python scripts/hgms.py backup --output "D:\HGMS-Backup"
python scripts/hgms.py rollback --manifest "D:\HGMS-Backup\manifest.json"
```

APKMirror 出现 Cloudflare、验证码或下载页变化时，工具不会绕过验证或改用来历不明镜像。请从清单中的发布页手动下载对应 `.apk` / `.apkm`，放入 `resources/incoming`，再执行：

```bash
python scripts/hgms.py fetch --offline
```

## Agent / Skill 使用

将整个目录放入 WorkBuddy 用户级 Skills 目录，或直接把仓库中的 `SKILL.md` 交给支持该规范的 Agent。之后可说：

> 帮我检查这台鸿蒙 4.2 手机，并按 HUAWEI-GMS 流程部署原生 GMS。

Agent 必须先只读检查，再解释方案；卸载组件、激活设备管理器、恢复备份等操作必须分别获得用户确认。账号密码和二次验证始终由用户在手机上输入。

## 实测范围

| 设备 | 型号 | 系统 | 验证结果 |
|---|---|---|---|
| HUAWEI Pura 70 | ADY-AL10 | HarmonyOS 4.2.0.245 | 2026-11-06 人工部署成功；Play 商店真实下载、Play 服务更新、FCM 5228 已验证 |

**注意：**人工成功案例不代表本仓库的自动下载器和全部自动化流程已在所有环境实测。其他机型会明确标记“未实测”，不会伪装成已支持。HarmonyOS NEXT 不属于 Android APK 部署目标。

## 重要边界

- Google 组件来自 Google；APKMirror 是独立镜像，本项目不代表 Google、华为或 APKMirror。
- 原帖“谷歌服务助手恢复资源”不是 Google 官方组件。本项目**不内置、不静默下载、不为其安全性背书**，必须由用户单独研究并手动导入。
- 设备管理器权限可能允许清除数据、修改锁屏密码；不得静默激活。
- 不删除用户原有 `Huawei/Backup`，不读取或保存 Google 密码。
- Google Pay、Android Auto、部分银行应用及严格 Play Integrity 校验可能不可用。

详细流程见 [部署工作流](docs/workflow.md)，安全说明见 [安全与回退](docs/safety.md)，资源版权见 [NOTICE](NOTICE.md)。

## 原帖与项目地址

- 方法参考：[2026 华为鸿蒙安装谷歌原生框架](https://www.toalan.com/archives/184/)
- 本项目：[github.com/zsczgg/HUAWEI-GMS](https://github.com/zsczgg/HUAWEI-GMS)

## 开发

```bash
python -m unittest discover -s tests -v
```

项目使用 Python 标准库 + 原生 HTML/CSS/JavaScript，无 Node.js、无运行时第三方依赖。欢迎提交兼容设备报告、下载器适配和安全改进。

## License

项目自身代码采用 [MIT License](LICENSE)。第三方组件及资源不适用本许可证，详见 [NOTICE.md](NOTICE.md)。

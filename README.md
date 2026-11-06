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

对应截图见 [真机实测截图](#真机实测截图)。**注意：**人工成功案例不代表本仓库的自动下载器和全部自动化流程已在所有环境实测。其他机型会明确标记“未实测”，不会伪装成已支持。HarmonyOS NEXT 不属于 Android APK 部署目标。

### 真机实测截图

截图按“系统入口 → 账号服务 → 组件与应用 → 真实运行”排列，均来自上表的同一台 Pura 70。序列号、IMEI 与账号邮箱已在图上手写遮盖；这些字段本来也不参与本工具的任何检查项。

**① 系统入口：Google 与 HMS Core 并存**

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/01-device-about.jpg" width="250" alt="关于手机页面"><br>
      <sub><b>关于手机</b><br>型号代码 ADY-AL10，HarmonyOS 版本 4.2.0<br>12 GB 内存 / 512 GB 存储</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/02-settings-google-entry.jpg" width="250" alt="设置页面出现独立的 Google 入口"><br>
      <sub><b>设置主页</b><br>原生 <b>Google</b> 条目与 HMS Core 并列出现<br>不是网页快捷方式，而是系统级入口</sub>
    </td>
  </tr>
</table>

**② 账号服务已就绪，且未使用“出境易”**

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/03-google-services.jpg" width="250" alt="Google 服务面板，账号已登录"><br>
      <sub><b>Google 服务</b><br>账号登录成功，推荐服务可逐项启用：<br>自动填充、查找中心、快速分享、家人群组、<br>跨设备服务、Google Play 验证</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/07-search-chujingyi-empty.jpg" width="250" alt="应用管理搜索出境易没有匹配结果"><br>
      <sub><b>应用管理 · 搜索“出境易”</b><br>没有匹配的结果：本机为原生 GMS 路径，<br>未安装华为出海方案作为替代</sub>
    </td>
  </tr>
</table>

**③ 已安装的组件与应用**

<table>
  <tr>
    <td align="center" width="33%">
      <img src="docs/screenshots/04-apps-play.jpg" width="230" alt="应用管理搜索 play 的结果"><br>
      <sub><b>搜索“play”</b><br>Google Play 商店 172 MB<br>Google Play 服务 181 MB<br><i>DiPlay 为用户原有应用，与本项目无关</i></sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/05-apps-gmail.jpg" width="230" alt="应用管理搜索 gm 的结果"><br>
      <sub><b>搜索“gm”</b><br>Gmail 200 MB<br>由 Play 商店安装</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/06-apps-chatgpt.jpg" width="230" alt="应用管理搜索 chat 的结果"><br>
      <sub><b>搜索“chat”</b><br>ChatGPT 136 MB<br>用于验证第三方应用可正常获取</sub>
    </td>
  </tr>
</table>

**④ 真实运行**

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/08-play-store-window.jpg" width="250" alt="Play 商店在多任务窗口中正常加载"><br>
      <sub><b>Play 商店</b><br>首页、分类标签、推荐内容与账号状态均正常加载<br>可进入应用详情页触发真实下载</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/09-chatgpt-window.jpg" width="250" alt="ChatGPT 在多任务窗口中运行"><br>
      <sub><b>ChatGPT</b><br>从 Play 商店安装后可正常启动<br>图中正在检查云端连接</sub>
    </td>
  </tr>
</table>

> 截图只能证明该机型该版本的人工结果，不构成对 Play Integrity、Google Pay、Android Auto 或银行类应用可用性的承诺，详见[重要边界](#重要边界)。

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

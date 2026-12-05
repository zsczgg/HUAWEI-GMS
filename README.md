# HUAWEI-GMS

**让人看懂流程，让 Agent 知道下一步。**

面向华为 HarmonyOS 4.x 的非官方原生 GMS 部署辅助工具，提供中文本地控制台、命令行和 Agent Skill。不 Root、不解锁 Bootloader、不刷写系统分区。

[上半部分 · 图文流程](#human-guide)　｜　[下半部分 · Agent 执行规范](#agent-guide)　｜　[Skill 入口](SKILL.md)

---

<a id="human-guide"></a>

## 上半部分：先看懂，再开始

### 你会经历什么？

**检查手机 → 下载并校验 → 备份 → 配合部署 → 登录 → 验证交付**

| 阶段 | 工具 / Agent 做什么 | 你需要做什么 | 完成标志 |
| --- | --- | --- | --- |
| 01 检查 | 读取型号、系统和现有组件 | 连接手机，允许 USB 调试 | 得到兼容性报告 |
| 02 准备 | 下载四个组件，校验身份与签名 | 下载受阻时手动导入 | 四个组件均通过校验 |
| 03 备份 | 拉取现有相关 APK，生成清单 | 选择新的空目录 | 备份清单生成成功 |
| 04 部署 | 解释安装顺序，按已确认方案执行 | 单独确认组件替换与第三方助手权限 | 逐项安装成功 |
| 05 登录 | 等待并记录你确认的结果 | 在手机上输入账号、密码和二次验证码 | 商店能加载账号和内容 |
| 06 验证 | 检查组件、GSF、FCM 并汇总 | 同意后做一次真实下载测试 | 检查与人工结果都已记录 |

> 当前工具会生成安装规划，**不会自动完成整套部署**。第三方助手恢复、权限激活和账号登录需要人工配合；`fetch` 成功只代表资源准备完成。

### 01 · 确认你的手机是否适合

当前人工实测记录只有以下组合。其他设备需单独评估并标记“未实测”；HarmonyOS NEXT 不进入本流程。

| 设备 | 型号 | 系统完整版本 | 仓库已有记录 |
| --- | --- | --- | --- |
| HUAWEI Pura 70 | ADY-AL10 | HarmonyOS 4.2.0.245 | 2026-11-06 人工部署成功，记录了商店下载、Play 服务更新与 FCM 5228 验证 |

<a id="真机实测截图"></a>

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/01-device-about.jpg" width="240" alt="Pura 70 关于手机：型号 ADY-AL10，HarmonyOS 4.2.0"><br><b>操作前：核对型号与系统</b><br><sub>本图展示 4.2.0；完整补丁版本以检查报告为准。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/02-settings-google-entry.jpg" width="240" alt="实测完成后，设置中出现 Google 入口，与 HMS Core 并列"><br><b>完成后的参考：系统 Google 入口</b><br><sub>来自已部署的实测设备，初次检查时不一定存在。</sub></td>
</tr>
</table>

图片沿用仓库已有真机记录，敏感字段已有手写遮盖。本次文档整理没有新增真机测试；图中可见状态与历史测试结论分别说明。

### 02 · 启动工具，准备资源

电脑准备 Python 3.10+、ADB，以及 Android SDK Build-Tools 中的 `aapt` 和 `apksigner`。手机开启 USB 调试并授权当前电脑，且能访问 Google 服务。Python 无需第三方依赖。

```bash
git clone https://github.com/zsczgg/HUAWEI-GMS.git
cd HUAWEI-GMS
python scripts/hgms.py ui
```

浏览器会打开中文本地控制台，仅监听 `127.0.0.1`，关闭终端即可退出。先做“设备检查”，再到“组件资源”下载校验。

工具分别获取 Google 账户管理、Google 服务框架、Google Play 服务和 Google Play 商店，来源与版本见 [固定资源清单](config/packages.lock.json)。不使用原帖 `GMSAPKS` 整包。

下载遇到验证码或页面变化时，从清单中的 APKMirror 变体页手动下载对应 `.apk` / `.apkm`，放进 `resources/incoming`，然后运行：

```bash
python scripts/hgms.py fetch --offline
```

### 03 · 先备份，再配合部署

在控制台“备份与安全”中创建组件备份，选择不存在或为空的新目录。备份包含 APK 和 SHA-256 清单，不包含账号数据，也不能完整恢复手机原状。

部署时按 **账户管理 → 服务框架 → Play 服务 → Play 商店** 的顺序处理校验后的文件。Play 服务可能包含多个 split APK，需使用工具给出的多包安装规划。每一步成功后再继续，具体操作见 [部署工作流](docs/workflow.md)。

实测路径涉及旧“谷歌服务助手”恢复资源：它不是 Google 官方组件，不随仓库提供，也不会自动下载。需要你自行研究来源并手动导入；激活设备管理器前需单独确认，因为该权限可能允许清除数据或修改锁屏密码。助手不支持当前设备时停止此路径。

### 04 · 在手机上登录，核对可见结果

账号、密码和二次验证码始终由你在手机上输入。Agent 不需要读取这些内容。打开商店后核对账号和首页，再按工作流观察 Play 服务更新并处理 GSF 状态。

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/03-google-services.jpg" width="240" alt="实测设备的 Google 服务页面，显示账号与服务选项"><br><b>参考结果：Google 服务面板</b><br><sub>显示账号与服务选项，不代表每一项服务都经过测试。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/08-play-store-window.jpg" width="240" alt="多任务视图中的 Play 商店，首页推荐内容已加载"><br><b>参考结果：Play 商店内容已加载</b><br><sub>截图展示首页；真实下载仍需另外测试。</sub></td>
</tr>
</table>

### 05 · 用检查结果收尾

运行 `python scripts/hgms.py verify`，再由你确认商店首页和真实下载结果。脚本能检查组件、GSF 和 FCM 5228；**不能只凭脚本结果判定登录成功或真实下载成功**。

| 需要核对 | 怎么算有结果 |
| --- | --- |
| 四个 Google 组件 | 都已安装，并记录实际版本 |
| GSF | 实测路径的预期是 `disabled-user`；这不等于 Google 官方认证 |
| Play 商店 | 人工确认首页加载，并在同意后真实下载一个测试应用 |
| FCM 5228 | 连接为 `ESTABLISHED`；无法读取时保留 `unknown` |
| 收尾 | 确认系统时间恢复自动设置，按需配置后台与电池白名单，卸载本次临时测试应用 |

<details>
<summary>展开其余真机截图：已安装应用与启动画面</summary>

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/04-apps-play.jpg" width="220" alt="应用管理搜索 play，显示 Play 商店与 Play 服务"><br><b>Google 组件已出现在应用管理</b><br><sub>DiPlay 是用户原有应用，与本项目无关。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/05-apps-gmail.jpg" width="220" alt="应用管理搜索 gm，显示 Gmail"><br><b>Gmail 安装记录</b></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/06-apps-chatgpt.jpg" width="220" alt="应用管理搜索 chat，显示 ChatGPT"><br><b>ChatGPT 安装记录</b></td>
<td align="center"><img src="docs/screenshots/09-chatgpt-window.jpg" width="220" alt="ChatGPT 已启动，页面提示正在检查连接"><br><b>ChatGPT 启动画面</b><br><sub>图中仍在检查连接，不能据此判定云端功能可用。</sub></td>
</tr>
<tr>
<td align="center" colspan="2"><img src="docs/screenshots/07-search-chujingyi-empty.jpg" width="220" alt="应用管理搜索出境易，没有匹配结果"><br><b>搜索“出境易”无匹配结果</b><br><sub>仅表示这次搜索未找到同名应用。</sub></td>
</tr>
</table>

</details>

遇到问题时先保留错误和当前状态；需要回退时用备份生成恢复计划，见 [安全与回退](docs/safety.md)。Google Pay、Android Auto、部分银行应用和严格 Play Integrity 校验可能不可用。不要删除用户原有 `Huawei/Backup`，不要用清空数据解决安装冲突。

---

<a id="agent-guide"></a>

## 下半部分：Agent 执行规范

本节是执行入口。先读 [SKILL.md](SKILL.md)、[部署工作流](docs/workflow.md) 和 [安全与回退](docs/safety.md)，再根据下列状态推进。所有命令从仓库根目录运行。可将整个仓库放入 WorkBuddy 用户级 Skills 目录，保留脚本与文档的相对路径。

### 输入与实际能力

需要收集：用户目标（检查 / 部署 / 验证 / 回退）、目标设备、备份目录（涉及部署或回退时）和当前阶段。先检查已有记录，接手中途任务时重新执行只读诊断，不根据旧截图推断现状。

- CLI 只有 `doctor`、`resources`、`fetch`、`backup`、`verify`、`rollback`、`ui`，没有 `install` 或 `deploy` 子命令。
- `fetch` 不安装；`data.results[].installation` 是待审阅的 ADB 参数列表，不能当成安装完成证据。
- 实测范围仅 ADY-AL10 / HarmonyOS 4.2.0.245；`device.compatible=true` 只是基础条件，其他组合仍是未实测。
- 不读取账号数据库、`dumpsys account`、IMEI、序列号、密码或二次验证码；不 Root、不解锁、不刷机、不清空数据。

### 按状态执行

| 状态 | 动作 / 命令 | 进入下一步的条件 | 否则怎么做 |
| --- | --- | --- | --- |
| A · 诊断 | `python scripts/hgms.py doctor --json` | `ok=true`，`data.device.compatible=true`，设备目标明确；向用户说明型号、完整系统版本、现有组件与实测范围 | NEXT、SDK < 31、设备不明或未授权时停止写操作，保留原因 |
| B · 清单 | `python scripts/hgms.py resources --json` | 读取当前四个包的版本、格式、来源和证书白名单 | 不猜测版本或替换来源 |
| C · 资源 | `python scripts/hgms.py fetch --json` | 四个 `data.results[]` 都为 `status=verified` 且 `signature_status=verified` | 下载受阻转手动导入；缺少校验工具或签名不匹配时禁止安装 |
| D · 备份 | `python scripts/hgms.py backup --output "<用户选择的新目录>" --json` | 成功返回 `data.manifest`，核对清单中的实际备份包 | 备份失败不替换组件；APK 备份不含账号数据，不承诺完整回退 |
| E · 部署 | 按工作流审阅组件替换、第三方资源与每条安装规划 | 对具体写操作已有明确授权，所需人工步骤完成，每一步安装成功 | 卸载、激活设备管理器、恢复资源分别取得授权；冲突、助手不支持或任一步失败均停止后续安装 |
| F · 登录 | 用户在手机上完成账号与二次验证，观察 Play 服务更新和 GSF 状态 | 用户确认可见结果；按工作流处理 GSF 的 `disabled-user` 前具备相应授权 | 不读取凭据；GSF 时机不明时先确认现场，不直接停用 |
| G · 验证 | `python scripts/hgms.py verify --json`，补充人工商店与下载检查 | 每项都记录真实状态与证据，完成收尾 | `warning` / `unknown` 明确列出待核对项，不写成全部正常 |

只检查的任务在 A 后交付；只验证的任务在 A 后进入 G；回退任务在 A 后进入下面的回退流程。用户只要求改文档时，不连接或修改手机。

### 下载失败与安装细节

1. 下载受阻时使用 `resources` 或错误中的 `variant_url`，让用户手动下载目标变体到 `resources/incoming`，执行 `python scripts/hgms.py fetch --offline --json`。不绕过验证码、不改用未知镜像。
2. 在 D 完成后，才考虑替换现有 microG / GMS。列出实际目标包、账号退出和依赖影响；卸载需单独确认，不能靠安装失败触发自动卸载。
3. 第三方助手资源由用户自行导入。保留原有 `Huawei/Backup`；设备管理器权限可能清除数据或修改锁屏密码，需单独说明并确认。助手不支持当前设备时停止。
4. 安装顺序为账户管理 `com.google.android.gsf.login` → GSF `com.google.android.gsf` → Play 服务 `com.google.android.gms` → 商店 `com.android.vending`。安装前核对规划中文件仍是已校验的文件；文件变化需重新校验。
5. 单 APK 使用 `adb install`；split APK 使用规划中的完整 `adb install-multiple`，不能直接安装 `.apkm`。不要将参数列表拼成未经转义的 shell 字符串。
6. `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 表示签名冲突，停止并记录，不清数据。任何一步失败都不继续后续步骤。

### JSON 与验证结果怎么读

- 同时检查进程退出码、顶层 `ok` 与 `data` 中的业务状态。`ok=true` 只表示命令完成并返回报告。
- `doctor` 不兼容时可返回 `ok=true`、退出码 `3`；`verify` 为 `failed` 时可返回 `ok=true`、退出码 `1`，`warning` 仍可能返回 `0`。
- 出错时记录 `error.code`、`error.message`、必要的 `error.details`；解决原因后从失败阶段重试，不无限重试。
- 验证读取 `data.components`、`data.gsf`、`data.play_store_present` 和 `data.fcm_5228`。组件状态 `updated` 需记录实际版本，不能仅因版本变化判失败。
- `play_store_present=true` 只代表安装；FCM 5228 已连接不代表所有应用推送都可用。登录、首页加载、真实下载需另记人工证据。
- 只有用户同意后才做真实下载测试，完成后卸载本次临时测试应用，保留用户原有应用。检查系统自动时间，按需配置后台与电池白名单。

### 回退分支

先生成并展示计划：

```bash
python scripts/hgms.py rollback --manifest "<备份目录>/manifest.json" --json
```

只有用户明确要求实际恢复、已看过计划并再次确认后，才执行：

```bash
python scripts/hgms.py rollback --manifest "<备份目录>/manifest.json" --apply --confirm --json
python scripts/hgms.py verify --json
```

备份缺失、哈希不匹配、型号不符或签名冲突时停止，不清数据、不扩大恢复范围。恢复后的 `verify` 是现状检查，恢复原有 microG 后也可能不满足 GMS 验收条件。

### 交付格式

以下是 Agent 汇总报告的模板，**不是 CLI 返回值**。逐项填入实际结果和证据；没有做过的步骤标为未执行。

```yaml
goal: 检查 / 部署 / 验证 / 回退
stage: A-G 或回退阶段
result: 完成 / 部分完成 / 等待用户 / 已停止
device:
  model: 实际型号
  harmonyos: 完整版本
  tested_scope: true / false
resources: 各包实际版本、校验状态与文件哈希，或未执行
backup_manifest: 实际本地路径，或未执行
device_changes: 已执行的具体变更；没有则填无
checks:
  components: 各组件状态与实际版本
  gsf: disabled / enabled / missing / unknown / 未执行
  fcm_5228: connected / disconnected / unknown / 未执行
  store_home: 人工确认结果与依据，或未验证
  real_download: 测试应用与结果，或未执行
cleanup: 临时测试应用、自动时间与后台配置的处理结果
blocker: 错误码和原因，或无
next_action: 一个明确的下一步，或无
limitations: Google Pay、Android Auto、银行应用及 Play Integrity 未承诺可用
```

---

### 项目资料与开发

- 方法参考：[2026 华为鸿蒙安装谷歌原生框架](https://www.toalan.com/archives/184/)。历史方法仅作参考，不构成当前全机型可用性保证。
- [产品说明](PRODUCT.md) · [部署工作流](docs/workflow.md) · [安全与回退](docs/safety.md) · [资源版权](NOTICE.md)
- 代码采用 [MIT License](LICENSE)。第三方组件不适用本许可证；本项目不代表 Google、华为或 APKMirror。

项目使用 Python 标准库与原生 HTML/CSS/JavaScript。开发检查：

```bash
python -m unittest discover -s tests -v
```

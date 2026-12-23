# HUAWEI-GMS

- [真机展示：zsczgg.github.io/HUAWEI-GMS](https://zsczgg.github.io/HUAWEI-GMS/)
- [方案对比](#方案对比)
- [部署流程](#human-guide)
- [Agent 执行规范](#agent-guide)

面向华为 HarmonyOS 4.x 的原生 GMS 部署辅助工具（非 microG、非虚拟容器）：不 Root、不解锁 Bootloader、不刷写系统分区；提供中文本地控制台、命令行与 Agent Skill。

### 方案对比

| 对比项 | 🟩 本项目（原生 GMS 方案） | 🟥 microG（兼容层） | 🟧 虚拟容器（出境易 / GBox / OurPlay 等） |
| --- | --- | --- | --- |
| 组件来源 | Google 官方签名的原生 APK / APKM，逐个校验 SHA-256 与签名 | 第三方开源重写实现，需签名伪装 | 容器内自带一套 GMS，仅对容器内应用生效 |
| Play 商店 | 官方 Play 商店，可加载首页并真实下载 | 通常需搭配第三方商店客户端 | 容器内自带商店，容器外不可用 |
| 账号与推送 | 原生 Google 账号体系与 FCM | 重实现的账号与推送通道，部分功能受限 | 账号与推送依赖容器后台存活，被杀后收不到 |
| 系统入口 | 系统设置出现 Google 入口，与 HMS Core 并列 | 无系统级 Google 入口，账号服务在应用内管理 | 无系统入口，入口为容器应用本身 |
| 应用兼容 | 应用直接调用官方组件，无需克隆或改造 | 需签名伪装，部分应用可能识别异常或拒绝 | 只为容器内应用提供兼容，系统应用无法调用 |
| 组件更新 | Play 商店与 Play 服务可随官方渠道更新 | 由项目方发布更新包，需手动下载替换 | GMS 随容器版本更新，无法单独升级 |
| 系统改动 | 仅通过 ADB 安装应用，不 Root、不解锁、不刷机 | 部分机型需要刷机或签名伪装补丁 | 不刷机，但需给容器常驻后台与自启权限 |
| 组件关系 | 与 microG 组件位互斥（签名不同），部署前需先卸载 | 与本项目不可同时安装 | 与系统组件并存，应用需在容器内运行 |

组件为 Google 官方签名原生包；部署流程为非官方人工引导，第三方“谷歌服务助手”资源单独说明。

<a id="human-guide"></a>

## 所需工具

1. **WorkBuddy 或其他 Agent**：WorkBuddy 提供免费额度，适合初次使用者；也可使用能够读取本仓库文档并执行命令的其他 Agent。
2. **USB 数据线**

## 部署流程

| 阶段 | 工具操作 | 人工操作 | 完成条件 |
| --- | --- | --- | --- |
| 01 检查 | 读取型号、系统和现有组件 | 连接手机，允许 USB 调试 | 得到兼容性报告 |
| 02 准备 | 下载四个组件，校验身份与签名 | 下载受阻时手动导入 | 四个组件均通过校验 |
| 03 备份 | 拉取现有相关 APK，生成清单 | 选择新的空目录 | 备份清单生成成功 |
| 04 部署 | 按已确认方案逐项安装 | 确认组件替换与第三方助手权限 | 逐项安装成功 |
| 05 登录 | — | 在手机上输入账号、密码和二次验证码 | 商店能加载账号和内容 |
| 06 验证 | 检查组件、GSF、FCM | 确认商店首页，进行下载测试 | 记录脚本检查与下载结果 |

工具提供检查、下载校验、备份和安装规划。第三方助手恢复、权限激活与账号登录需要人工完成，`fetch` 不执行安装。

### 1. 设备兼容性

当前人工实测记录只有以下组合。其他设备需单独评估并标记“未实测”；HarmonyOS NEXT 不进入本流程。

| 设备 | 型号 | 系统完整版本 | 实测记录 |
| --- | --- | --- | --- |
| HUAWEI Pura 70 | ADY-AL10 | HarmonyOS 4.2.0.245 | 2026-11-06 人工部署成功，记录了商店下载、Play 服务更新与 FCM 5228 验证 |

<a id="真机实测截图"></a>

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/01-device-about.jpg" width="240" alt="Pura 70 关于手机：型号 ADY-AL10，HarmonyOS 4.2.0"><br><b>关于手机</b><br><sub>ADY-AL10 / HarmonyOS 4.2.0，完整补丁版本见检查报告。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/02-settings-google-entry.jpg" width="240" alt="实测完成后，设置中出现 Google 入口，与 HMS Core 并列"><br><b>部署后的设置页面</b><br><sub>Google 与 HMS Core 入口并列。</sub></td>
</tr>
</table>

截图来自上述 Pura 70 实测设备，敏感字段已遮盖。

### 2. 环境与资源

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

### 3. 备份与安装

在控制台“备份与安全”中创建组件备份，选择不存在或为空的新目录。备份包含 APK 和 SHA-256 清单，不包含账号数据，也不能完整恢复手机原状。

部署时按 **账户管理 → 服务框架 → Play 服务 → Play 商店** 的顺序处理校验后的文件。Play 服务可能包含多个 split APK，需使用工具给出的多包安装规划。每一步成功后再继续，具体操作见 [部署工作流](docs/workflow.md)。

实测路径使用旧“谷歌服务助手”恢复资源。该资源并非 Google 官方组件，需自行核实来源并手动导入；仓库不提供或自动下载。设备管理器权限可能允许清除数据或修改锁屏密码，激活前需单独确认。助手不支持当前设备时停止部署。

### 4. 账号登录

在手机上完成 Google 账号登录与二次验证，勿向 Agent 提供凭据。打开商店确认账号和首页，再按工作流观察 Play 服务更新并处理 GSF 状态。

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/03-google-services.jpg" width="240" alt="实测设备的 Google 服务页面，显示账号与服务选项"><br><b>Google 服务</b><br><sub>账号已显示，服务选项可见。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/08-play-store-window.jpg" width="240" alt="多任务视图中的 Play 商店，首页推荐内容已加载"><br><b>Play 商店</b><br><sub>首页推荐内容已加载。</sub></td>
</tr>
</table>

### 5. 部署验证

运行 `python scripts/hgms.py verify` 检查组件、GSF 和 FCM 5228。账号登录、商店首页与实际下载需人工验证。

| 检查项 | 验证条件 |
| --- | --- |
| 四个 Google 组件 | 都已安装，并记录实际版本 |
| GSF | 实测路径的预期是 `disabled-user`；这不等于 Google 官方认证 |
| Play 商店 | 人工确认首页加载，并在同意后真实下载一个测试应用 |
| FCM 5228 | 连接为 `ESTABLISHED`；无法读取时保留 `unknown` |
| 收尾 | 确认系统时间恢复自动设置，按需配置后台与电池白名单，卸载本次临时测试应用 |

<details>
<summary>更多真机截图</summary>

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/04-apps-play.jpg" width="220" alt="应用管理搜索 play，显示 Play 商店与 Play 服务"><br><b>Play 商店与 Play 服务</b><br><sub>DiPlay 是用户原有应用，与本项目无关。</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/05-apps-gmail.jpg" width="220" alt="应用管理搜索 gm，显示 Gmail"><br><b>Gmail 安装记录</b></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/06-apps-chatgpt.jpg" width="220" alt="应用管理搜索 chat，显示 ChatGPT"><br><b>ChatGPT 安装记录</b></td>
<td align="center"><img src="docs/screenshots/09-chatgpt-window.jpg" width="220" alt="ChatGPT 已启动，页面提示正在检查连接"><br><b>ChatGPT 启动画面</b><br><sub>状态：正在检查连接。</sub></td>
</tr>
<tr>
<td align="center" colspan="2"><img src="docs/screenshots/07-search-chujingyi-empty.jpg" width="220" alt="应用管理搜索出境易，没有匹配结果"><br><b>应用管理：搜索“出境易”无匹配结果</b></td>
</tr>
</table>

</details>

安装失败时保留错误输出，回退步骤见 [安全与回退](docs/safety.md)。保留原有 `Huawei/Backup`，勿通过清空数据解决安装冲突。Google Pay、Android Auto、部分银行应用和严格 Play Integrity 校验可能不可用。

### 已知问题

#### Play 商店提示设备未认证

Play 商店显示“设备未认证”或“设备未通过 Play Protect 认证”时，可忽略该提示，继续使用及验证商店功能。本项目不以消除此提示作为部署完成条件，也不因该提示单独要求重新安装组件、清空数据或修改 GSF 状态。

若同时出现无法登录、无法下载等实际故障，应分别记录并排查。设备认证状态与应用兼容性仍存在限制；Google 官方说明指出，未认证设备上的部分应用和功能可能无法正常工作，详见 [Play Protect 认证说明](https://support.google.com/googleplay/answer/7165974?hl=zh-Hans)。

#### 部分应用无法定位

部分依赖 Google Play 服务定位接口的应用可能无法正常获取位置。Google 的 [Fused Location Provider（融合定位服务）](https://developers.google.com/location-context/fused-location-provider) 属于 Google Play 服务中的定位 API；安装 GMS、商店可用或 FCM 已连接，均不能证明该定位接口在当前设备上可用。

已记录的用户反馈：`미니창고` 使用过程中无法定位。该应用实际调用的定位接口及故障原因尚未确认，不能直接归因于 Fused Location Provider，也不能据此认定设备 GPS 硬件异常。

排查时应记录应用版本、设备型号、系统版本、定位权限、系统定位开关、网络状态及错误提示，并分别验证系统定位与应用内定位。应用提供地址搜索或手动选择位置时，可作为临时替代方式。无论商店验证结果如何，应用定位功能均应单独记录为正常、异常或未验证。

---

<a id="agent-guide"></a>

## Agent 执行规范

所有命令从仓库根目录运行。详细操作见 [部署工作流](docs/workflow.md) 与 [安全与回退](docs/safety.md)。使用 Skill 时将整个仓库放入 WorkBuddy 用户级 Skills 目录，保留 [SKILL.md](SKILL.md)、脚本与文档的相对路径。

### 任务输入与命令范围

需要收集：用户目标（检查 / 部署 / 验证 / 回退）、目标设备、备份目录（涉及部署或回退时）和当前阶段。先检查已有记录，接手中途任务时重新执行只读诊断，不根据旧截图推断现状。

- CLI 只有 `doctor`、`resources`、`fetch`、`backup`、`verify`、`rollback`、`ui`，没有 `install` 或 `deploy` 子命令。
- `fetch` 不安装；`data.results[].installation` 是待审阅的 ADB 参数列表，不能当成安装完成证据。
- 实测范围仅 ADY-AL10 / HarmonyOS 4.2.0.245；`device.compatible=true` 只是基础条件，其他组合仍是未实测。
- 不读取账号数据库、`dumpsys account`、IMEI、序列号、密码或二次验证码；不 Root、不解锁、不刷机、不清空数据。

### 执行步骤

| 阶段 | 命令 / 操作 | 继续条件 | 异常处理 |
| --- | --- | --- | --- |
| A · 诊断 | `python scripts/hgms.py doctor --json` | `ok=true`，`data.device.compatible=true`，设备目标明确；向用户说明型号、完整系统版本、现有组件与实测范围 | NEXT、SDK < 31、设备不明或未授权时停止写操作，保留原因 |
| B · 清单 | `python scripts/hgms.py resources --json` | 读取当前四个包的版本、格式、来源和证书白名单 | 不猜测版本或替换来源 |
| C · 资源 | `python scripts/hgms.py fetch --json` | 四个 `data.results[]` 都为 `status=verified` 且 `signature_status=verified` | 下载受阻转手动导入；缺少校验工具或签名不匹配时禁止安装 |
| D · 备份 | `python scripts/hgms.py backup --output "<用户选择的新目录>" --json` | 成功返回 `data.manifest`，核对清单中的实际备份包 | 备份失败不替换组件；APK 备份不含账号数据，不承诺完整回退 |
| E · 部署 | 按工作流审阅组件替换、第三方资源与每条安装规划 | 对具体写操作已有明确授权，所需人工步骤完成，每一步安装成功 | 卸载、激活设备管理器、恢复资源分别取得授权；冲突、助手不支持或任一步失败均停止后续安装 |
| F · 登录 | 用户在手机上完成账号与二次验证，观察 Play 服务更新和 GSF 状态 | 用户确认可见结果；按工作流处理 GSF 的 `disabled-user` 前具备相应授权 | 不读取凭据；GSF 时机不明时先确认现场，不直接停用 |
| G · 验证 | `python scripts/hgms.py verify --json`，补充人工商店与下载检查 | 每项都记录真实状态与证据，完成收尾 | `warning` / `unknown` 明确列出待核对项，不写成全部正常 |

检查任务在 A 后交付；验证任务从 A 进入 G；回退任务从 A 进入回退流程。

### 下载失败与安装细节

1. 下载受阻时使用 `resources` 或错误中的 `variant_url`，让用户手动下载目标变体到 `resources/incoming`，执行 `python scripts/hgms.py fetch --offline --json`。不绕过验证码、不改用未知镜像。
2. 在 D 完成后，才考虑替换现有 microG / GMS。列出实际目标包、账号退出和依赖影响；卸载需单独确认，不能靠安装失败触发自动卸载。
3. 第三方助手资源由用户自行导入。保留原有 `Huawei/Backup`；设备管理器权限可能清除数据或修改锁屏密码，需单独说明并确认。助手不支持当前设备时停止。
4. 安装顺序为账户管理 `com.google.android.gsf.login` → GSF `com.google.android.gsf` → Play 服务 `com.google.android.gms` → 商店 `com.android.vending`。安装前核对规划中文件仍是已校验的文件；文件变化需重新校验。
5. 单 APK 使用 `adb install`；split APK 使用规划中的完整 `adb install-multiple`，不能直接安装 `.apkm`。不要将参数列表拼成未经转义的 shell 字符串。
6. `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 表示签名冲突，停止并记录，不清数据。任何一步失败都不继续后续步骤。

### 返回值与结果判定

- 同时检查进程退出码、顶层 `ok` 与 `data` 中的业务状态。`ok=true` 只表示命令完成并返回报告。
- `doctor` 不兼容时可返回 `ok=true`、退出码 `3`；`verify` 为 `failed` 时可返回 `ok=true`、退出码 `1`，`warning` 仍可能返回 `0`。
- 出错时记录 `error.code`、`error.message`、必要的 `error.details`；解决原因后从失败阶段重试，不无限重试。
- 验证读取 `data.components`、`data.gsf`、`data.play_store_present` 和 `data.fcm_5228`。组件状态 `updated` 需记录实际版本，不能仅因版本变化判失败。
- `play_store_present=true` 只代表安装；FCM 5228 已连接不代表所有应用推送都可用。登录、首页加载、真实下载需另记人工证据。
- 只有用户同意后才做真实下载测试，完成后卸载本次临时测试应用，保留用户原有应用。检查系统自动时间，按需配置后台与电池白名单。
- Play 商店的设备未认证提示可忽略，记录认证状态即可，不单独判定部署失败，也不以消除提示为由执行重装、清空数据或修改 GSF。登录、下载等实际故障须另行排查。
- Google 定位接口的兼容性须单独验证。`미니창고` 已有无法定位的用户反馈，具体接口与原因未确认；不得将该反馈表述为已确认的 Google API 故障或 GPS 硬件故障。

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

按以下格式汇总执行结果，未执行项如实标注。此模板用于 Agent 报告，不属于 CLI 返回值。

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
  certification: 实际认证状态，或未检查；未认证提示不单独判定部署失败
  app_location: 应用名称、版本、定位结果与依据，或未验证
cleanup: 临时测试应用、自动时间与后台配置的处理结果
blocker: 错误码和原因，或无
next_action: 一个明确的下一步，或无
limitations: Google Pay、Android Auto、银行应用、Play Integrity 及 Google 定位接口未承诺可用
```

---

### 作者信息

- 小红书：媛媛和小肥朱
- 小红书 ID：`zsczgg`

### 项目资料与开发

- 方法参考：[2026 华为鸿蒙安装谷歌原生框架](https://www.toalan.com/archives/184/)
- [产品说明](PRODUCT.md) · [部署工作流](docs/workflow.md) · [安全与回退](docs/safety.md) · [资源版权](NOTICE.md)
- 代码采用 [MIT License](LICENSE)。第三方组件不适用本许可证；本项目不代表 Google、华为或 APKMirror。

项目使用 Python 标准库与原生 HTML/CSS/JavaScript。开发检查：

```bash
python -m unittest discover -s tests -v
```

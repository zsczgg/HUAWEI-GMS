# 部署工作流

本文记录 ADY-AL10 / HarmonyOS 4.2.0.245 的人工部署流程，供 Agent 与高级用户参考。其他机型及系统版本尚未实测。

## 1. 准备

- 电脑安装 Python 3.10+、ADB、Android SDK Build-Tools。
- 手机开启开发者选项与 USB 调试，连接后允许当前电脑。
- 手机能访问 Google 服务。
- 运行 `python scripts/hgms.py doctor`，保存不含敏感信息的检查结果。
- 阅读 `docs/safety.md`，理解设备管理器与 Play Integrity 限制。

## 2. 获取 Google 原始组件

执行 `python scripts/hgms.py fetch`。固定组件包括：

1. Google 账户管理 `com.google.android.gsf.login`
2. Google 服务框架 `com.google.android.gsf`（Android 12 变体）
3. Google Play 服务 `com.google.android.gms`
4. Google Play 商店 `com.android.vending`

工具验证包名、版本、SHA-256 和 Google 签名。Play 服务可能以 `.apkm` 分发，安装时需使用解包后的多个 APK 与 `adb install-multiple`。

如果镜像要求验证码，手动从资源清单链接下载到 `resources/incoming`，执行 `python scripts/hgms.py fetch --offline`。

## 3. 第三方恢复资源的单独处理

实测方法使用旧“谷歌服务助手”恢复备份帮助进入部署流程。该资源：

- 不是 Google 官方软件；
- 不包含在本仓库，也不会自动下载；
- 需要用户自行研究原帖、来源与风险后手动导入；
- 恢复前不能删除或覆盖用户原有 `Huawei/Backup`；
- 激活设备管理器前必须再次明确提示风险。

若助手提示“当前设备不支持”或无法激活，停止该路径，不要反复尝试绕过系统限制。

## 4. 替换现有 microG / GMS

先执行备份。卸载任何组件前单独确认，并说明账号会退出、依赖应用会暂时受影响。不要卸载清单之外的应用，不要清空应用数据。

安装校验后的 Google 组件时：

- 单 APK 使用 `adb install`；
- split APK 使用 `adb install-multiple`；
- `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 表示签名冲突，应停止并检查，不得用清数据解决；
- 任一步失败都停止后续步骤，保留错误输出。

## 5. 登录与 Play 服务更新

Google 账号、密码和二次验证只能由用户在手机上输入。Agent 不读取、不保存、不要求用户发送凭据。

打开 Play 商店后，确认首页和账号状态正常。若 Play 服务可更新，按实测流程观察下载状态，再根据部署阶段处理 GSF 的 `disabled-user`。该状态不代表设备获得 Google 官方认证。

Play 商店提示设备未认证时，可忽略该提示并继续验证。消除提示不属于部署完成条件，不应仅为消除提示而重新安装组件、清空数据或修改 GSF 状态。若存在登录或下载故障，应单独排查。

## 6. 验证

运行：

```bash
python scripts/hgms.py verify
```

检查：

- 四个组件均存在；
- GSF 为预期 `disabled-user`；
- Play 商店能加载并可真实下载（真实下载需用户同意）；
- FCM 5228 为 `ESTABLISHED`；无法读取时标为 `unknown`；
- 系统时间恢复自动设置；
- Play 服务与商店后台运行和电池白名单按需配置。
- 记录商店认证状态；未认证提示不单独判定部署失败。
- 对需要定位的应用单独验证应用内定位，并记录应用名称、版本与实际结果；商店及 FCM 验证不涵盖定位功能。

本次临时安装的测试应用应卸载。最终报告应列出 Google Pay、Android Auto、银行应用、Play Integrity 和 Google 定位接口的兼容性限制。

`미니창고` 已有无法定位的用户反馈，实际调用的定位接口与原因尚未确认。相关现象、排查项目和临时替代方式见 [已知问题](../README.md#已知问题)。

上述检查项在 ADY-AL10 上的人工结果见 [README 真机实测截图](../README.md#真机实测截图)。

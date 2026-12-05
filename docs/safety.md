# 安全与回退

## 默认安全边界

- `doctor`、`resources`、`verify` 为只读操作。
- `fetch` 只写电脑资源目录，不连接手机安装。
- `backup` 只拉取 APK 与设备清单，不卸载、不清数据。
- `rollback` 默认只生成计划，实际执行需要 `--apply --confirm --manifest`。
- Web 控制台仅监听本机，使用随机会话令牌，不开放局域网访问。

## 隐私

工具只读取白名单设备属性，不读取 `dumpsys account`、IMEI、序列号、Google 密码或二次验证码。备份只包含 APK，不包含账号数据库。日志和备份目录不应提交到公开仓库。

## 高风险提示

第三方“谷歌服务助手”不是 Google 官方组件。设备管理器权限可能允许清除全部数据、修改锁屏密码或锁定设备。用户必须单独确认；不得通过脚本静默规避系统提示。

MD5/SHA-256 只能证明文件与某个发布版本一致，不能独立证明软件安全。Google 签名校验用于确认组件来自相应签名方，也不能消除系统兼容或非官方部署风险。

## 恢复

Play 商店的设备未认证提示本身不构成恢复依据。若仅显示该提示，可忽略并继续验证功能。部分应用的 Google 定位接口可能存在兼容性问题，应单独排查，不能直接认定为部署失败或设备 GPS 硬件故障。

```bash
python scripts/hgms.py rollback --manifest "/path/to/manifest.json"
```

确认计划后，实际恢复：

```bash
python scripts/hgms.py rollback --manifest "/path/to/manifest.json" --apply --confirm
```

恢复会覆盖安装备份中的 APK，并可能重新启用 GSF。工具校验备份哈希和设备型号，但不提供一键清除数据功能。若备份不完整或签名冲突，停止并保留现场。

# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

本地 Web 控制台采用 Python 标准库后端与静态 HTML/CSS/JavaScript 前端，无需 Node.js。CLI、Web 控制台和 WorkBuddy Agent Skill 共用同一套 Python 核心。

## Users

主要服务需要在华为 HarmonyOS 4.x 手机上部署非官方原生 GMS 的中文用户。一类用户通过本地可视化控制台操作，另一类用户通过 WorkBuddy Agent 按 Skill 引导操作；高级用户也可以直接使用 CLI。

## Product Purpose

提供可复用的 ADB 检查、资源下载与校验、备份、安装规划、状态验证和回退工具。部署过程保留人工登录与关键操作确认，并提供 Play 商店与 FCM 状态的验证依据。

## Positioning

项目不是 Google APK 合集，也不是原帖压缩包的镜像。Google 组件由工具从独立来源解析、下载并验证签名；Agent 与可视化控制台共用可审计的执行流程。原帖仅作为方法参考，不直接采用原帖 `GMSAPKS`。

## Operating Context

手机通过 USB 连接电脑并开启 ADB 调试。控制台仅监听本机地址，由 Python 启动后在浏览器打开。Google 账号登录、设备管理器高风险授权等步骤必须由用户在手机上手动完成。

## Capabilities and Constraints

- 只读环境检查、设备兼容判断、ADB 执行、日志脱敏、组件备份、安装编排、验证与回退入口。
- 不 Root、不解锁 Bootloader、不刷写系统分区，不读取或保存 Google 密码。
- 不删除用户原有 Huawei 备份；卸载现有 microG/GMS 前必须备份并明确确认。
- 第三方“谷歌服务助手恢复资源”与 Google 组件分开处理，不静默下载或宣称其安全。
- HarmonyOS NEXT 不属于 Android APK 部署目标。
- 初期实测范围仅为 HUAWEI Pura 70，型号 ADY-AL10，HarmonyOS 4.2.0.245。
- Google Pay、Android Auto、严格 Play Integrity 校验等能力不作可用性承诺。
- Play 商店的设备未认证提示可忽略，不作为单独判定部署失败的依据；登录与下载功能须实际验证。
- 部分依赖 Google Play 服务定位接口的应用可能无法定位。已记录 `미니창고` 的用户反馈，具体定位接口及故障原因尚未确认。

## Brand Commitments

项目名为 HUAWEI-GMS，GitHub 地址为 https://github.com/zsczgg/HUAWEI-GMS 。界面与文档采用简体中文及正式书面表达。方法参考地址为 https://www.toalan.com/archives/184/ 。

## Evidence on Hand

2026-11-06 已在 ADY-AL10 / HarmonyOS 4.2.0.245 上人工完成一次部署，验证了 Play 服务更新、Play 商店真实下载和 FCM 5228 连接。独立下载器与自动化安装流程尚需单独测试，不能继承“全流程已自动化验证”的表述。

## Product Principles

1. 先检查和解释，再修改手机。
2. Google 组件、第三方恢复资源和项目自身代码必须清楚区分。
3. 自动化不能跳过账号密码、高敏权限等人工确认。
4. 每个写操作都应有备份、失败处理和可理解的反馈。
5. 只声明实际验证过的机型与功能。

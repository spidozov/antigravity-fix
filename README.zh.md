<div align="center">

<img src="assets/closedai-mark-colorful.png" width="64" alt="ClosedAI" />

# Antigravity Fix

**ClosedAI · 本地模型网关工具**

[![License: MIT](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](#系统要求) [![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#系统要求)

[Русский](README.ru.md) | [English](README.md) | [Español](README.es.md) | **中文**

[概览](#概览) · [快速开始](#快速开始) · [架构](#架构) · [诊断](#诊断) · [法律说明](#法律说明)

</div>

## 概览

Antigravity Fix 提供本地 API（BYOM，自带模型）集成，面向兼容的提供商。标准 `agy-byom` 网关在 `127.0.0.1:24180` 提供模型目录；独立的回环中继在 `127.0.0.1:24181` 处理代理流量。API 路由不会修改 Antigravity 二进制文件。

仓库还包含独立于 BYOM 的**旧版本地二进制管理流程**。该流程依赖应用版本，更新后不保证兼容。本文仅介绍标准 API 集成。

## 系统要求

Windows 工作流需要 Windows 10/11 和 Python 3.10+。如果配置过程需要通过 `npx` 安装 `agy-byom`，还需要 Node.js 18+。请准备兼容的提供商及其 API 凭据。网络访问取决于提供商。

## 快速开始

在 Windows 终端中进入仓库目录后执行：

```bat
fix.cmd api status --json
fix.cmd api setup --provider openai --key-env OPENAI_API_KEY --no-restart
fix.cmd api models --provider openai
fix.cmd api verify --json
```

请提前安全地设置 `OPENAI_API_KEY`，或省略 `--key-env` 以交互方式隐藏输入。配置可能更改本地设置及中继自启动。配置后可用 `fix.cmd api restart` 重新加载桌面会话，操作前请查看确认提示。选项和卸载方法见 [API 指南](docs/api.md)。

## 架构

<img src="assets/docs/zh-architecture.png" height="46" alt="">

```mermaid
flowchart LR
    A[Antigravity] -->|模型目录| G[agy-byom :24180]
    A -->|代理流量| R[回环中继 :24181]
    G -->|server.proxyUrl| R
    R --> U[可用本地上游或直连]
    U --> P[远端目标]
    G -.->|未配置 relay| P
```

网关和中继使用不同端口。包装工具的 `--port` 指定中继端口，网关端口保存在配置库中。各命令应使用一致的中继端口。中继不带身份验证，请仅绑定回环地址。

### 流程图 · 从配置到检查

```mermaid
flowchart TD
    A[选择提供商] --> B[验证并保存配置]
    B --> C[网关在线时重新加载]
    C --> D[检查网关与中继]
    D --> E[按需重启桌面应用]
    B -->|配置无效| X[检查输入，不写入]
```

保存成功并不代表运行中的网关已加载配置。配置库及其备份包含凭据，请限制访问，不要提交或分享。

## 诊断

<img src="assets/docs/zh-diagnostics.png" height="46" alt="">

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
```

| 信号 | 检查方向 |
|---|---|
| 网关离线 | 检查网关状态；`fix.cmd api start` 可确保服务运行。 |
| 没有模型 | 查看 `fix.cmd api providers list`、`fix.cmd api models` 和提供商启用状态。 |
| 中继监听但隧道失败 | 检查中继状态、日志、上游连接及端口冲突。 |
| 代理设置不一致 | 查看验证结果和中继设置，参阅 [API 指南](docs/api.md)。 |
| 验证通过 | 仅表示本地检查通过，不代表提供商授权或生成请求成功。 |

只有全部检查通过时 `api verify` 才返回 0；即使组件缺失，`api status` 也可能返回 0。离线回归测试：`python -m unittest discover -s tests -v`。

## 更多资料

- [API（BYOM）指南](docs/api.md)：配置、生命周期、安全与故障排查。
- [常见问题](docs/faq.md) · [更新日志](CHANGELOG.md)

## 法律说明

代码采用 [MIT](LICENSE) 许可证，© 2026 ClosedAI (spidozov)。详见[法律声明](docs/legal.md)和[第三方声明](THIRD_PARTY_NOTICES.md)。本项目与 Google 无关联，亦未获其认可；商标归各自所有者所有。仓库不分发 Antigravity 二进制文件。请遵守适用条款与法律。

<div align="center">

**ClosedAI 项目** · [Telegram](https://t.me/closedai_news) · [机器人](https://t.me/closed_aibot)

</div>

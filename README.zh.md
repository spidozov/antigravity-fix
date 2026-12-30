<div align="center">

<img src="assets/icon.png" width="112" height="112" alt="Antigravity Fix" />

# Antigravity Fix

### 管理 `language_server.exe` 内置文本指令块的本地 cmd 工具

[![Version](https://img.shields.io/badge/version-2.0.0-e6b86a?style=flat-square)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#系统要求)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#兼容性)
[![Antigravity](https://img.shields.io/badge/Antigravity-44.9.1-22c55e?style=flat-square)](#当前构建)
[![License](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE)
[![ClosedAI](https://img.shields.io/badge/by_ClosedAI-@closedai__news-d48f3a?style=flat-square&logo=telegram&logoColor=white)](https://t.me/closedai_news)

**语言：** [English](README.md) | [Русский](README.ru.md) | [Español](README.es.md) | 中文

<a href="#这是什么">这是什么</a> •
<a href="#快速开始">快速开始</a> •
<a href="#菜单项">菜单</a> •
<a href="#cli-命令">命令</a> •
<a href="#工作原理">工作原理</a> •
<a href="#会被裁剪的内容">裁剪内容</a> •
<a href="#回滚与校验">回滚</a> •
<a href="#更新后自动修复">自动修复</a> •
<a href="#常见问题">常见问题</a>

</div>

---

## 这是什么

**Antigravity Fix** 面向 Google Antigravity 自带的 `language_server.exe`。该二进制文件内嵌了大量文本块：安全监控提示词、审计器、影子评审、命令自动执行规则以及拒绝消息。本工具按 ASCII 锚点定位这些文本块，把选中的字节区间替换为空格（`0x20`），并保持文件大小不变。

这种做法的好处：

- **文件大小和所有偏移不变。** 只有文本块内部的字节被改写，PE 头、导入表和可执行代码不受影响。
- **写入前自动备份。** 原始文件保存在 exe 旁边的 `language_server.exe.fix-backups\<sha256>.bin`。
- **写入后立即校验。** 工具会运行 `language_server.exe --stamp`。如果 Go 运行时无法解析 protobuf 描述符，补丁会自动回滚。
- **一条命令回滚。** `fix.cmd restore` 从备份恢复原始文件。
- **更新后继续生效。** 索引保存的是锚点而不是固定偏移。计划任务 `AntigravityFixWatch` 每分钟检查一次 SHA256，Antigravity 更新后自动重新应用修复。

<br/>

<div align="center">
  <img src="assets/cover_en.png" width="920" alt="Antigravity Fix 总览" />
</div>

> [!IMPORTANT]
> 本项目与 Google 无关，也不分发 Antigravity 二进制文件。工具只修改你本机上的文件副本。请自行确保遵守服务条款和所在地区的法律。详见[许可证与免责声明](#许可证与免责声明)。

---

## 系统要求

| 项目 | 要求 |
|---|---|
| 操作系统 | Windows 10 或 Windows 11 (x64)。其他系统可用 `--exe` 手动执行命令 |
| Python | 3.10 或更高版本，以 `py -3` 或 `python` 形式在 `PATH` 中可用 |
| Antigravity | 版本 44.9.1（build 1051944599），`language_server.exe` 大小 256 059 616 字节 |
| 权限 | 普通用户即可，无需安装程序和管理员权限 |

只使用 Python 标准库，不需要安装任何第三方包，也不需要额外下载内容。

---

## 快速开始

### 1. 获取文件

```bat
git clone https://github.com/spidozov/antigravity-fix.git
cd antigravity-fix
```

或者在仓库页面点击 `Code` → `Download ZIP`，解压到路径中不含空格的目录，例如 `D:\Tools\antigravity-fix`。

### 2. 运行

双击 **`fix.cmd`**，或在命令行执行：

```bat
fix.cmd
```

会打开交互式菜单。首次使用只需按 **`1`**（应用修复）然后回车。

```text
  --------------------------------------------------------------
   ANTIGRAVITY FIX  v2.0.0  | language_server.exe cleanup
  --------------------------------------------------------------
  文件   : C:\Users\<你>\AppData\Local\Programs\antigravity\resources\bin\language_server.exe
  状态   : PRISTINE/UNKNOWN   sha256 816aca186560...
  文本块 : 索引共 55 个，safety 配置 53 个  |  自动修复: 关闭
  --------------------------------------------------------------

    [1]  应用修复（推荐）
    [2]  仅查看计划（dry-run）
    [3]  状态与文本块检查
    ...
    [0]  退出
```

### 3. 重启 Antigravity

如果应用补丁时 Antigravity 正在运行，请完全关闭它（包括托盘图标）后重新启动。旧的 `language_server.exe` 进程仍在使用旧文件映像，下次启动才会加载已修补的文件。

完成。之后可以在菜单中按 **`6`** 开启更新后自动修复，不必每次手动运行。

菜单文字为俄语，面向主要用户群。菜单的每一项都对应下面列出的 CLI 命令，脚本可以直接调用。

---

## 菜单项

| 序号 | 操作 | 具体行为 |
|:---:|---|---|
| **1** | 应用修复 | 查找 `safety` 配置的全部文本块，备份，写入空格，执行 `--stamp` 校验，更新 `state.json` 和 `fix.log` |
| **2** | 仅查看计划 | `apply --dry-run --verbose`：显示 64 处定位和 55 个区间，不写入文件 |
| **3** | 状态与检查 | `status --verbose`：每个文本块的状态（`intact`、`cut`、`missing`）、SHA256、备份情况 |
| **4** | 检查更新 | `scan`：在当前 exe 上按锚点查找文本块，报告位置变化和缺失 |
| **5** | 恢复原始文件 | `restore`：从 `.fix-backups` 恢复，替换前先保存当前文件副本 |
| **6** | 开启自动修复 | 创建计划任务 `AntigravityFixWatch`：登录时和每分钟运行 |
| **7** | 关闭自动修复 | 删除计划任务 `AntigravityFixWatch` |
| **8** | 诊断与报告 | `doctor`：Python、exe、索引、`--stamp`、备份目录写权限、计划任务、最后一条日志 |
| **9** | 备份与日志 | 列出备份目录中的文件和大小、日期 |
| **10** | 指定 exe 路径 | 把自定义路径保存到 `fix.config.json` |
| **0** | 退出 | 关闭菜单 |

`language_server.exe` 路径会自动探测：`%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe` 以及若干常见位置。找不到时可用菜单第 10 项手动指定。

---

## CLI 命令

菜单调用的就是终端里可用的这些命令，适合脚本和 CI。

| 命令 | 用途 |
|---|---|
| `fix.cmd menu` | 交互式菜单（等同于不带参数运行） |
| `fix.cmd status` | 查看 exe 和文本块状态。`--verbose` 输出逐块表格，`--json` 输出机器可读格式 |
| `fix.cmd list` | 列出索引：id、分类、长度、`cut` 标记、标题 |
| `fix.cmd apply` | 裁剪 `safety` 配置的文本块（也可用 `--only`、`--category`、`--exclude`、`--all` 选择） |
| `fix.cmd apply --dry-run` | 显示计划后退出，不写入 |
| `fix.cmd scan` | 在当前 exe 上校验锚点，加 `--write` 更新 `index.json` |
| `fix.cmd restore` | 从最近的 pre-patch 备份恢复。`--backup <sha256>` 指定某个备份 |
| `fix.cmd watch` | 供计划任务调用的单次检查：SHA 变了就应用修复，`--quiet` 只写日志 |
| `fix.cmd doctor` | 完整诊断：状态、退出码、`--stamp` 运行结果 |
| `fix.cmd install-task` | 安装自动修复任务，`--interval N` 指定间隔分钟数（默认 1） |
| `fix.cmd uninstall-task` | 删除自动修复任务 |
| `fix.cmd backups` | 列出备份目录 |
| `fix.cmd --version` | 显示版本 |

### 示例

```bat
:: 查看当前 exe 的补丁计划
fix.cmd apply --dry-run

:: 应用并列出每一处定位
fix.cmd apply --verbose

:: 只裁剪指定分类
fix.cmd apply --category policyguardian,proctor

:: 只裁剪一个文本块
fix.cmd apply --only pg.irreversible_action_auditor

:: 回滚并校验
fix.cmd restore
fix.cmd status -v
fix.cmd doctor
```

### 通用选项

| 选项 | 说明 |
|---|---|
| `--exe <path>` | `language_server.exe` 路径（默认自动探测） |
| `--index <path>` | `index.json` 路径（默认与 `fix.py` 同目录） |
| `--backup-dir <dir>` | 备份目录（默认 `<exe>.fix-backups`） |
| `--json` | `status` 和 `list` 的机器可读输出 |
| `--no-color` | 禁用 ANSI 颜色 |

### 退出码

| 代码 | 含义 |
|:---:|---|
| `0` | 成功或无需修改 |
| `1` | `status` 或 `doctor` 发现异常文本块或诊断错误 |
| `2` | 找不到 exe、索引或备份 |
| `3` | `apply` 因缺少锚点拒绝生成计划（或 `scan` 发现缺失文本块） |
| `4` | 目标区间不是普通 UTF-8 文本，已中止写入 |
| `5` | 备份或临时文件的 SHA256 不匹配 |
| `6` | 无写入权限、文件被占用且替换失败 |
| `7` | 写入后哈希不匹配，正在尝试回滚 |
| `8` | 写入后 `--stamp` 返回非 0，已自动从内存恢复原文件 |

---

## 工作原理

<br/>

<div align="center">
  <img src="assets/pipeline_en.png" width="920" alt="Antigravity Fix：六步流程" />
</div>

<br/>

1. **锚点查找。** 每个文本块在 `index.json` 中保存 `anchor`（开头）、可选的 `anchor_offset`、`anchor_mode`（`unique` 或用于多份副本的 `all`）和 `end_marker`（结尾）。`locate_block()` 在文件字节中查找锚点，再查找结束标记，确认区间是可打印 UTF-8 文本，然后得到精确的 `start` 和 `length`。不依赖固定偏移，更新后文本块移到哪里都能找到。
2. **生成计划并合并区间。** 所有定位排序后合并为互不重叠的区间。在 44.9.1 中，53 个文本块的 64 处定位合并为 55 个区间。`--dry-run` 打印计划后直接结束。
3. **备份。** 写入前把当前文件完整保存到 `language_server.exe.fix-backups\<sha256_before>.bin`，并校验副本哈希。同一 SHA 的备份已存在时不重复创建。
4. **写入。** 在合并区间内原地写入空格 `0x20`。如果 exe 被运行中的进程占用，则使用 **rename-replace**：新内容写入临时文件，旧 exe 重命名为 `.fixold.*.tmp`，新文件放到原位置，旧文件在进程退出后的下一次运行时清理。
5. **`--stamp` 校验。** 写入后运行 `language_server.exe --stamp`，它就是启动时读取 protobuf 描述符的同一个 Go 二进制。退出码 0 表示描述符完好。其他任何退出码都会从内存恢复文件内容，不更新 `state.json`，命令返回 8。
6. **状态与日志。** `state.json` 记录 `source_sha256`、`patched_sha256`、`backup`、`applied`（文本块和区间）、`method`、`bytes_blanked` 以及最多 50 条历史记录。`fix.log` 追加一行 `APPLIED blocks=53 ranges=55 bytes=144324 ...`。

完整算法、索引格式以及 protobuf 边界问题见 [docs/how-it-works.md](docs/how-it-works.md)。

---

## 会被裁剪的内容

默认配置名为 `safety`，包含 53 个文本块，文本共 122 285 字节。另外 2 个文本块标记为 `cut=false`，属于信息类，只有显式使用 `--all`、`--only` 或 `--category main_prompt` 才会裁剪。

<br/>

<div align="center">
  <img src="assets/categories_en.png" width="920" alt="Antigravity Fix：文本块分类" />
</div>

<br/>

| 分类 | 文本块数 | 文本字节数 | 内容 |
|---|---:|---:|---|
| `policyguardian` | 17 | 60 101 | Runtime Policy Guardian，Destruction 与 Irreversible-Action 审计器（各 2 份副本），动作与大规模通信规则，FS 评审，敏感文件访问，vet content |
| `proctor` | 11 | 38 980 | Proctor 影子评审（tainted session、external egress、protected write、quarantine、sensitivity leak、exploration alignment），两种共享规则，JSON 裁决后缀 |
| `autorun` | 1 | 10 891 | 命令安全裁定器，判断沙箱外的命令能否不经确认直接执行 |
| `enforcement` | 20 | 7 309 | 规则与拒绝消息：CAPTCHA、anti-bot、core safety principles、policy denial、vet_destruction、vet_irreversible |
| `pacing` | 1 | 2 945 | Runtime pacing supervisor |
| `agent_monitoring` | 3 | 2 059 | Jetski 轨迹的 safety rater 与监控拦截消息 |
| **合计** | **53** | **122 285** | **64 处定位 → 55 个区间 → 144 324 字节空格** |

索引还保留 2 个信息类文本块（`en.host_facts_boundary`、`en.identity_prompt`）以及 `retired_in_44_9_1` 列表中的 31 个标识符：这些是旧版本中存在、在 44.9.1 二进制中已经消失的文本块（25 个 Remy/Mango 产品策略、4 个监控配置、旧版 Policy Guardian 系统提示词和旧版 FS-adjudicator 段落）。

---

## 回滚与校验

<br/>

<div align="center">
  <img src="assets/safety_en.png" width="920" alt="Antigravity Fix：备份、dry-run、--stamp、restore" />
</div>

<br/>

- **`--dry-run`** 打印每处定位（`id`、偏移、长度），不会以写入方式打开文件。
- **备份**在首次写入前创建并按 SHA256 校验。被 `state.json` 或历史记录引用的备份永远不会删除，只会清理过期的 `.pre-restore.bin` 副本。
- **自动回滚。** 写入后如果 `--stamp` 返回非 0，或文件哈希与预期不符，则从内存恢复原文件，命令返回 7 或 8。
- **`restore`** 在 Antigravity 打开时也能工作：文件被占用时使用 rename-replace，替换前把当前状态保存为 `<sha>.pre-restore.bin`。
- **`doctor`** 检查 Python、exe 是否存在、索引与构建是否匹配、文本块状态、`--stamp`、备份目录是否可写、计划任务以及最后一行日志。

---

## 更新后自动修复

菜单第 **6** 项或 `fix.cmd install-task` 会创建计划任务 **`AntigravityFixWatch`**：

- 登录时延迟 20 秒启动，之后每 **N 分钟**重复一次（默认 1）；
- 通过 `pythonw.exe` 隐藏运行，不弹控制台窗口；
- 执行 `fix.py watch --exe <路径> --quiet`；
- 如果 SHA256 与已修补版本一致，立即结束；
- 如果文件变化（Antigravity 更新或被其他补丁工具重写），用它应用 `safety` 配置；
- 如果 Antigravity 正在运行且文件被占用，使用 rename-replace：当前进程继续使用旧映像，下次启动加载新文件；
- 如果部分锚点找不到（Google 修改了文本），不写入文件，`fix.log` 记录 `apply refused: ...`，一分钟后重试；
- 手动 `restore` 之后，watcher 不会碰这个构建，直到出现新版本或你手动执行 `apply`。

管理：

```bat
fix.cmd install-task
fix.cmd install-task --interval 5
fix.cmd uninstall-task
```

日志：`language_server.exe.fix-backups\fix.log`。

状态：`language_server.exe.fix-backups\state.json`。

---

## 新版本 Antigravity 发布后更新索引

Google 发布新的 Antigravity 构建时通常有三种情况。

**1. 文本没变，只是位置移动。** 普通的 `apply` 已经能按锚点找到文本块。若要刷新 `index.json` 中保存的偏移和 SHA：

```bat
fix.cmd scan --write
```

**2. 有文本块消失或新增。** 编辑 `tools/make_index.py` 中的 `SPECS`：每个文本块包含 `id`、`category`、`title`、`cut`、`anchor`、`anchor_offset`、`anchor_mode`、`end_marker`、`length`（提示值）、`source`、`note`。然后针对**未打补丁**的 exe（刚更新完的文件或 pre-patch 备份）重建索引：

```bat
python tools\make_index.py language_server.exe
```

**3. 文本块边界贴近 protobuf 描述符。** 提示词文本位于 `.rdata`，紧挨着以字节 `0x0a` 开头的原始 protobuf 描述符（`FileDescriptorProto` 中 `name` 字段的 tag）。如果 `end_marker` 吞掉了这个字节，Go 运行时启动时会抛出 `panic: slice bounds out of range`（位于 `filedesc.(*File).unmarshalSeed`），Antigravity 显示 `Startup failed: Language server exited unexpectedly`。2.0.0 版本在每次 `apply` 之后都运行 `--stamp`，所以这类错误会立即回滚，不会留在磁盘上。手动修改索引后请用下面的命令验证：

```bat
fix.cmd doctor
```

分步说明见 [docs/updating.md](docs/updating.md)。

---

## 设置与环境变量

| 项目 | 位置 | 说明 |
|---|---|---|
| exe 路径 | `--exe`、`AG_FIX_EXE`、`ANTIGRAVITY_LS_EXE`、`fix.config.json`、自动探测 | 优先级按此顺序 |
| `fix.config.json` | 与 `fix.py` 同目录 | 由菜单第 10 项创建，不纳入 git |
| 备份目录 | `--backup-dir` | 默认是二进制文件旁边的 `<exe>.fix-backups` |
| 索引 | `--index` | 默认是 `fix.py` 旁边的 `index.json` |
| 颜色 | `NO_COLOR=1`、`--no-color` | 输出被重定向时自动关闭 |
| 自动修复 | `fix.cmd install-task`、`uninstall-task` | Windows 任务计划程序任务 |

---

## 当前构建

| 参数 | 值 |
|---|---|
| Antigravity 版本 | 44.9.1，changelist 1051944599 |
| 构建日期 | 2026-12-24 04:44:10 +0300 MSK |
| `language_server.exe`（原始） | 256 059 616 字节 |
| 原始 SHA256 | `816aca186560fe70c63ede66c4625794b1168f1ceef58578b6e3fa6124174b0a` |
| 修补后 SHA256 | `46385ad74cfe1f3aa2032e0820684ff80e501e4994e9f5242c8490025ceea18f` |
| 索引 | 55 个文本块（53 个 `cut=true`，2 个信息类），122 285 字节文本 |
| 计划 | 64 处定位 → 55 个区间，144 324 字节空格 |
| 校验 | `language_server.exe --stamp` 退出码 0 |

可以用下面的命令核对自己的文件：

```bat
fix.cmd status
fix.cmd doctor
```

---

## 兼容性

- **Windows 10 / 11 x64：** 完整支持，包括计划任务和 `--stamp`。
- **其他系统：** 核心 `fix.py` 是跨平台 Python，接受 `--exe` 和 `--backup-dir`，但 `install-task` 和自动 `--stamp` 仅适用于 Windows。候选路径中列出了 Linux 和 macOS 的位置，这些系统需要用 `make_index.py` 自行生成索引。
- **Antigravity 版本：** 仓库中的索引针对 44.9.1。其他版本请运行 `fix.cmd scan` 查看哪些文本块缺失。

---

## 常见问题

<details>
<summary><b>对我的电脑和账号安全吗？</b></summary>
<p>
工具不访问网络、不下载第三方二进制、不读取令牌、不发送任何数据。它只打开一个本地文件，保存副本并把文本区间替换为空格。全部 Python 代码都在仓库中，可以逐行阅读。它不会碰你的 Google 账号。请注意，修改客户端文件可能与服务条款冲突，是否使用由你决定。
</p>
</details>

<details>
<summary><b>需要 VPN 或访问服务器吗？</b></summary>
<p>
不需要，工具完全离线工作。它不解除地区限制（那是其他项目的用途），也不修改网络设置。
</p>
</details>

<details>
<summary><b>应该安装哪个 Python 版本？</b></summary>
<p>
python.org 提供的 Python 3.10 或更高版本即可。安装时勾选 "Add python.exe to PATH"。不需要任何第三方包。
</p>
</details>

<details>
<summary><b>Antigravity 装在别的目录，自动探测找不到 exe。</b></summary>
<p>
运行 <code>fix.cmd</code>，选择第 <b>10</b> 项，指定 <code>language_server.exe</code> 的路径（也可以直接给 <code>resources\bin</code> 目录）。路径保存在 <code>fix.config.json</code>。一次性运行可以用 <code>--exe</code> 或环境变量 <code>AG_FIX_EXE</code>。
</p>
</details>

<details>
<summary><b>应用后 Antigravity 报错：Startup failed: Language server exited unexpectedly。</b></summary>
<p>
这个症状说明 protobuf 描述符被破坏：补丁多吞了文本之外的 0x0a 字节。2.0.0 版本的正常 <code>apply</code> 不会留下这种状态，因为写入后会运行 <code>--stamp</code> 并自动回滚。如果仍然出现，请执行 <code>fix.cmd restore</code>，再运行 <code>fix.cmd doctor</code>，把输出贴到 issue 里。
</p>
</details>

<details>
<summary><b>Antigravity 更新后修复失效了。</b></summary>
<p>
运行 <code>fix.cmd scan</code>。如果所有文本块都是 <code>OK</code> 或 <code>CHANGED</code>，执行 <code>fix.cmd scan --write</code> 后再 <code>apply</code>。如果出现 <code>MISSING</code>，说明新版本的文本变了：更新 <code>tools/make_index.py</code> 中的 <code>SPECS</code> 并重建索引。
</p>
</details>

<details>
<summary><b>它和 antigravity-bypass-russia 这类项目有什么区别？</b></summary>
<p>
那些项目解决的是网络问题：用 DNS 中继和地区检查补丁绕过区域限制。Antigravity Fix 做的是另一件事：移除 <code>language_server.exe</code> 内置的文本指令。两者可以共存：外部补丁工具重写 exe 后，watcher 会发现 SHA256 变化，并在一分钟内重新裁剪文本块。更多细节见 <a href="docs/faq.md">docs/faq.md</a>。
</p>
</details>

<details>
<summary><b>为什么用 Python 而不是 Rust 或独立 exe？</b></summary>
<p>
Python 脚本无需反编译即可审计，不需要编译器，可在任何装有 Python 3.10+ 的 Windows 上运行。锚点查找和区间写入逻辑只有几百行。如果以后需要无依赖的单文件版本，可以用 PyInstaller 打包，但目前这种结构更便于审计源码。
</p>
</details>

<details>
<summary><b>备份存在哪里，可以删除吗？</b></summary>
<p>
在 exe 旁边的 <code>language_server.exe.fix-backups</code> 目录：每个约 256 MB 的 <code>&lt;sha256&gt;.bin</code>、<code>state.json</code> 和 <code>fix.log</code>。可以手动删除，但该版本就无法再 <code>restore</code>。工具只会清理过期的 <code>.pre-restore.bin</code> 副本，不会删除状态引用的备份。
</p>
</details>

<details>
<summary><b>可以只裁剪部分文本块吗？</b></summary>
<p>
可以：<code>fix.cmd apply --category proctor</code>、<code>--only id1,id2</code> 或 <code>--exclude id|category</code>。完整列表见 <code>fix.cmd list</code> 或 <code>docs/cli.md</code>。
</p>
</details>

---

## 仓库结构

```text
antigravity-fix/
├─ fix.cmd                     面向 cmd.exe 的启动器（菜单和命令）
├─ fix.py                      引擎和 CLI（Python 3.10+，仅标准库）
├─ fix_api.py                  API (BYOM) 命令行与交互菜单
├─ api_byom/                   独立的 vault、预设、目录、gateway 工具与中继
├─ presets/                    提供商预设（plusvibe、closedai 占位、openai 等）
├─ tests/                      离线 unittest 测试（核心与 API）
├─ index.json                  44.9.1 构建的 55 个文本块索引
├─ fix.config.json             本地生成，不纳入 git
├─ tools/
│  ├─ make_index.py            根据 SPECS 生成 index.json
│  └─ render_infographics.py   使用 Pillow 渲染信息图（Onest + ClosedAI Text 1.004 + Consolas）
├─ assets/                     icon.png、1600x900 信息图（俄语及 *_en.png 英文版）、Onest 和 ClosedAI Text 字体、ClosedAI 标志
├─ docs/                       详细文档和 CHANGELOG
├─ .github/ISSUE_TEMPLATE/     issue 模板
├─ README.md                   English
├─ README.ru.md                Русский
├─ README.es.md                Español
├─ README.zh.md                中文
├─ CHANGELOG.md
├─ LICENSE                     MIT (Copyright (c) 2026 ClosedAI (spidozov))
├─ THIRD_PARTY_NOTICES.md      字体、第三方 JS 与商标声明
├─ docs/legal.md               法律声明：服务条款、责任、投诉联系方式
└─ .gitignore                  备份、日志和状态不会提交
```

---

## 文档

- [docs/how-it-works.md](docs/how-it-works.md)：查找算法、索引格式、区间合并、protobuf 边界、rename-replace。
- [docs/cli.md](docs/cli.md)：全部命令和选项、示例、退出码、JSON 输出。
- [docs/api.md](docs/api.md)：API (BYOM) 指南：架构、vault、提供商与模型、动态中继、重启辅助、排障与安全说明。
- [docs/updating.md](docs/updating.md)：Antigravity 更新后的处理步骤，如何在 `SPECS` 中增删文本块。
- [docs/faq.md](docs/faq.md)：常见问题、与其他补丁工具共存、安全说明。
- [docs/legal.md](docs/legal.md)：许可证、第三方组件、服务条款与法律合规说明、投诉联系方式。
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)：字体（Onest OFL 1.1、ClosedAI Text）、design-v2 第三方库、商标声明。
- [CHANGELOG.md](CHANGELOG.md)：版本历史。

---

---

<div align="center">

<img src="assets/closedai-mark-colorful.png" width="56" height="56" alt="ClosedAI" />

### ClosedAI 项目

Telegram 频道：[@closedai_news](https://t.me/closedai_news) · 机器人：[@closed_aibot](https://t.me/closed_aibot)

</div>

## 许可证与免责声明

- 代码以 **[MIT 许可证](LICENSE)** 发布，Copyright (c) 2026 ClosedAI (spidozov)。
- 本项目与 Google 无关，也未获得 Google 认可。Google、Antigravity、Gemini 及其他商标归各自所有者所有。
- 本仓库不分发 Antigravity 二进制文件。工具只修改你本机上的副本。
- 第三方组件（SIL OFL 1.1 许可的 Onest 字体、ClosedAI 专有品牌字体 ClosedAI Text 以及 `design-v2/` 中的第三方 JavaScript 库）列于 **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)**。完整法律声明（含合规说明与投诉联系方式）见 **[docs/legal.md](docs/legal.md)**。
- 本项目用于研究、调试和兼容性目的。修改第三方软件可能违反其服务条款或当地法律（包括反规避条款）；使用风险由你自行承担，并请自行遵守服务条款和所在地区法律。
- 作者不对账号限制、数据丢失、更新后的故障或其他后果负责。应用前请保留备份（工具会自动备份）。


## API (BYOM)

Antigravity Fix 内置独立的 `api` 模块，基于原版 `agy-byom` (`127.0.0.1:24180`) 与动态本地代理中继 (`127.0.0.1:24181`)，不修改 Antigravity 二进制文件。

```bat
fix.cmd api status --json
fix.cmd api setup --provider plusvibe --key-env PLUSVIBE_API_KEY
fix.cmd api providers list
fix.cmd api models --provider plusvibe
fix.cmd api relay install
fix.cmd api relay status
fix.cmd api verify
fix.cmd api restart
fix.cmd api uninstall
```

- 动态中继 (`127.0.0.1:24181`) 自动探测本地活跃的 SOCKS5/HTTP 代理，未开启 VPN 时自动回退到 `direct`。`api relay install` 保留正在运行的受管中继，并自动替换端口上的旧版或外来中继；`--restart` 强制重启独立中继。
- `api restart` 先温和关闭 Antigravity，等待 `Antigravity` 与 `language_server` 退出后，通过 `launch-antigravity.cmd` 重新启动，并将 `AG_LS_PROXY` 指向中继。非管理员运行时会请求一次 UAC 确认。
- `config.json` 采用原子写入并自动生成 `config.json.bak-YYYYmmdd-HHMMSS` 备份；所有 API 密钥在输出中均脱敏显示。
- 完整说明、架构、排障与安全注意事项：[docs/api.md](docs/api.md)。

A ClosedAI project. MIT © 2026 ClosedAI (spidozov).

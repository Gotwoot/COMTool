# COMTool 使用说明

适用于 COMTool v3.4.1，覆盖 Windows 与 macOS 下的安装、串口收发、接收/发送设置、水流量表、快捷键、配置与常见问题。

- 官方仓库：[https://github.com/Neutree/COMTool](https://github.com/Neutree/COMTool)
- 界面默认英文，可在标题栏语言下拉中切换为 `中文 简体`；本文括注的英文即界面上的原始文字

![主界面（白色主题）](../COMTool/assets/screenshot_v2_white.png)

## 目录

1. [功能概述](#1-功能概述)
2. [安装与启动](#2-安装与启动)
3. [快速开始：串口收发](#3-快速开始串口收发)
4. [界面结构](#4-界面结构)
5. [串口连接参数](#5-串口连接参数)
6. [接收设置](#6-接收设置)
7. [发送设置](#7-发送设置)
8. [快捷键](#8-快捷键)
9. [配置文件与日志](#9-配置文件与日志)
10. [其他连接方式](#10-其他连接方式)
11. [其他插件](#11-其他插件)
12. [常见问题](#12-常见问题)
13. [从源码运行与插件开发](#13-从源码运行与插件开发)
14. [打包发布（Windows / macOS / Linux）](#14-打包发布windows--macos--linux)

## 1. 功能概述

COMTool 是一个基于 Python + PyQt5 的跨平台串口调试助手：

- 串口：端口自动扫描、任意波特率、数据位/校验/停止位/流控、RTS/DTR、断线自动重连
- 收发：ASCII / HEX、UTF-8/GBK 等编码、时间戳、自动换行、ANSI 彩色显示、定时发送、发送历史、发送文件、保存日志
- 其他连接：TCP/UDP（客户端/服务端）、SSH
- 插件：内置 `Send Receive`、`protocol`、`terminal`、`graph`、`waterflow`（水流量表），支持第三方插件
- 多语言、明暗主题、配置自动保存

## 2. 安装与启动

任选一种方式，**普通使用推荐方式 A**。

### 2.1 Windows

**方式 A：免安装可执行程序**

1. 在 [Releases](https://github.com/Neutree/COMTool/releases) 下载 `comtool_windows_v*.7z`。
2. 解压后双击 `comtool.exe`。
3. 若 Windows Defender 误报（PyInstaller 已知问题），添加到信任即可；也可改用方式 B/C。

**方式 B：PyPI 安装**

```bat
pip install comtool
comtool
```

**方式 C：源码运行**

```bat
git clone https://github.com/Neutree/COMTool.git
cd COMTool
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python COMTool\Main.py
```

若 PowerShell 禁止执行脚本，可临时放开：`Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`。

**驱动**：USB 转串口需要对应驱动（CH340/CH341、CP210x、FT232 等），装好后在「设备管理器 → 端口(COM 和 LPT)」看到 `COMx`。

### 2.2 macOS

**方式 A：dmg 安装**

1. 在 [Releases](https://github.com/Neutree/COMTool/releases) 下载 `comtool_macos_v*.dmg` 并安装。
2. 首次打开若被拦截（未签名），到「系统设置 → 隐私与安全性」点击「仍要打开」。
3. 需要多窗口：Dock 图标右键 →「新建窗口」，或终端执行 `open -n /Applications/comtool.app`。

**方式 B：PyPI 安装**

```bash
pip3 install comtool
comtool
```

**方式 C：源码运行（本仓库已验证）**

```bash
cd /Users/wot/wk/COMTool
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python COMTool/Main.py
```

说明：

- 首次启动会自动把 `COMTool/locales/*/LC_MESSAGES/messages.po` 编译为 `.mo`，无需手动执行。
- 默认使用 `/dev/cu.*` 串口设备，一般不需要 `sudo`。
- Apple Silicon 建议使用原生 arm64 Python（Homebrew 或 python.org 安装包均可）。

### 2.3 Linux

```bash
sudo usermod -a -G dialout $USER   # 免 sudo 访问串口，需重新登录/重启生效
git clone https://github.com/Neutree/COMTool.git
cd COMTool
pip3 install .
comtool
```

## 3. 快速开始：串口收发

以 USB-TTL 模块或开发板为例（Windows 与 macOS 操作一致）：

1. **连接设备**：插上 USB 转串口，确认系统已识别。
   - macOS：`ls /dev/cu.*`，常见 `/dev/cu.usbserial-XXXX`、`/dev/cu.wchusbserialXXXX`、`/dev/cu.SLAB_USBtoUART`、`/dev/cu.usbmodemXXXX`
   - Windows：设备管理器中查看 `COMx`
2. **打开软件**，默认进入 `Send Receive` 标签页。
3. **选择连接**：左侧 `Connection` 面板 → 连接类型选 `Serial` → `Port` 下拉选择设备（点击下拉会重新扫描）→ `Baudrate` 选择或直接输入（如 `115200`）→ 其余保持 `8 / None / 1 / None`。
4. **打开串口**：点击 `OPEN`，成功后按钮变为 `CLOSE`，标签名称前的圆点变绿，底部状态栏出现 `Received(bytes)` / `Sent(bytes)` 计数。
5. **发送**：在下方发送区输入内容，点击发送按钮或按 `Ctrl+Enter`。
6. **接收**：收到的数据实时显示在上方接收区；点击扫帚图标清空接收区。
7. **关闭**：点击 `CLOSE` 释放串口。

> 回环自测：把 USB-TTL 的 TX 与 RX 短接，发送 `hello`，接收区应回显 `hello`。

## 4. 界面结构

主窗口由「标题栏 + 标签页 + 三栏内容 + 状态栏」组成：

| 区域           | 说明                                                                                                                                               |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| 标题栏         | 主题切换（列表项为 `light`/`dark`）、界面语言、关于/帮助、窗口控制                                                                             |
| 窗口尺寸       | 默认按屏幕可用区域（已排除菜单栏/Dock）自适应并居中；拖动窗口四边或四角可调整大小，内容不会压坏布局                                                |
| 标签页         | 每个标签页是一个功能页（默认 5 个：`Send Receive`、`protocol`、`terminal`、`Graph`、`Water Flow Meter`）；标签可关闭，双击可拆成独立窗口 |
| 标签栏左侧按钮 | 收起/展开左侧设置栏                                                                                                                                |
| 标签栏右侧     | `+` 新增功能页、编码下拉（ASCII 解码用，如 `UTF-8`/`GBK`）、功能面板开关                                                                     |
| 左侧设置栏     | `Connection`（连接参数）、`Receive Settings`、`Send Settings`；采用紧凑间距，窗口较矮时该栏可上下滚动                                        |
| 中间主区       | 接收区 + 发送区 + 发送历史（可拖动分隔条调整比例）                                                                                                 |
| 右侧功能面板   | 字号、保存日志、发送文件、清空历史、自定义发送项                                                                                                   |
| 底部状态栏     | 收发字节统计与提示消息                                                                                                                             |

## 5. 串口连接参数

| 参数    | 界面文字          | 可选项 / 说明                                                                                  |
| ------- | ----------------- | ---------------------------------------------------------------------------------------------- |
| 端口    | `Port`          | 自动扫描，显示设备名、描述、厂商、VID/PID、序列号；点击下拉刷新                                |
| 波特率  | `Baudrate`      | 9600/19200/38400/57600/74880/115200/921600/1000000/1500000/2000000/4500000，也可直接输入任意值 |
| 数据位  | `DataBytes`     | 5 / 6 / 7 / 8，默认 8                                                                          |
| 校验位  | `Parity`        | None / Odd / Even / Mark / Space，默认 None                                                    |
| 停止位  | `Stopbits`      | 1 / 1.5 / 2，默认 1                                                                            |
| 流控    | `Flow control`  | None / XON/XOFF / RTS/CTS / DSR/DTR，默认 None                                                 |
| RTS/DTR | `rts` / `dtr` | 勾选即置位（通常输出低电平），用于复位/下载等场景                                              |

- 点击 `Port` 下拉会重新扫描端口；拔插设备后请再次点击下拉刷新。
- 运行中当前端口消失时，会进入 `Connection lose!` 状态，并在端口恢复后自动重连。

## 6. 接收设置

位于左侧 `Receive Settings` 分组：

| 设置     | 界面文字             | 说明                                                                       |
| -------- | -------------------- | -------------------------------------------------------------------------- |
| 显示模式 | `ASCII` / `HEX`  | ASCII 按右上角编码解码；HEX 显示为空格分隔的十六进制                       |
| 自动换行 | `Auto Linefeed ms` | 勾选后，接收停顿超过设定毫秒数即换行显示；默认 200ms                       |
| 时间戳   | `Timestamp`        | 每条数据前加 `[yyyy-MM-dd HH:mm:ss.SSS]`，会自动启用换行                 |
| 颜色     | `Color`            | 解析 ANSI 转义色，例如 `\x1b[31;43mhello\x1b[0m`                         |
| 转义     | `Escape`           | 将接收数据显示为 `\r`、`\n`、`\x01` 等可见转义形式（ASCII 模式可用） |
| 自动折行 | `Display wrap`     | 长行自动折行显示，不出现横向滚动条                                         |
| 字号     | `Font Size`        | 位于右侧功能面板，范围 1-100                                               |
| 清空     | 扫帚图标             | 清空接收区，不影响统计计数                                                 |

## 7. 发送设置

位于左侧 `Send Settings` 分组，发送区在接收区下方：

| 设置         | 界面文字                      | 说明                                                                                                                 |
| ------------ | ----------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| 输入模式     | `ASCII` / `HEX`           | HEX 示例：`01 02 0A`（空格分隔，每段 1~2 位十六进制）；格式错误会提示 `Format error, should be like 00 01 02 03` |
| 自动换行     | `Newline`                   | 发送时自动追加换行符                                                                                                 |
| 换行符类型   | `<CRLF>`                    | 勾选后追加 `\r\n`，否则追加 `\n`；需先勾选 `Newline`                                                           |
| 转义         | `Escape`                    | 解析转义字符（见下表）                                                                                               |
| 定时发送     | `Timed Send ms`             | 勾选后按设定间隔循环发送当前发送区内容，默认 300ms                                                                   |
| 记录发送     | `Record`                    | 把发送内容以 `=>` 前缀显示在接收区，便于对照                                                                       |
| 发送历史     | 下方下拉框                    | 记录最近发送内容（去重、最新在前），选中即可再次发送                                                                 |
| 自定义发送项 | `Cutom send`                | 右侧功能面板 `+` 添加常用指令，一键发送（可备注、设图标）                                                          |
| 发送文件     | `Open File` + `Send File` | 选择文件后按字节发送                                                                                                 |
| 保存日志     | `Save log` + `Log path`   | 勾选即把收发记录写入日志文件；`Auto new file` 在每次新连接时自动新建文件                                           |

### 7.1 转义字符（`Escape`）

| 写法     | 含义                      | 写法                        | 含义                    |
| -------- | ------------------------- | --------------------------- | ----------------------- |
| `\n`   | 换行 0x0A                 | `\r`                      | 回车 0x0D               |
| `\t`   | 制表 0x09                 | `\a` `\b` `\f` `\v` | 响铃/退格/换页/垂直制表 |
| `\\`   | 反斜杠                    | `\'` `\"`               | 单/双引号               |
| `\xHH` | 十六进制字节，如 `\x01` | `\ooo`                    | 八进制字节，如 `\001` |

> 提示：HEX 模式与转义不要混用；HEX 输入时换行会被替换为空格后解析。

## 8. 快捷键

| 快捷键         | 功能            |
| -------------- | --------------- |
| `Ctrl+Enter` | 发送数据        |
| `Ctrl+L`     | 清空发送区      |
| `Ctrl+K`     | 清空接收区      |
| `F11`        | 全屏 / 退出全屏 |

`protocol` 插件内的快捷发送按钮可自行绑定按键；标题栏「关于/帮助」窗口中列出了各插件的快捷键说明。

## 9. 配置文件与日志

| 平台          | 配置                              | 运行日志                      |
| ------------- | --------------------------------- | ----------------------------- |
| macOS / Linux | `~/.config/comtool/config.json` | `~/.config/comtool/run.log` |
| Windows       | `%APPDATA%\COMTool\config.json` | `%APPDATA%\COMTool\run.log` |

- 所有界面设置退出时自动保存，下次启动自动恢复（含上次端口、波特率、编码、勾选项、自定义发送项、发送历史）。
- 迁移配置：复制 `config.json` 到目标机器同一路径即可；版本不一致时旧配置会被自动备份为 `config.json.bak.<时间>.json`，并改用默认配置。
- 配置损坏或想恢复默认：关闭软件后删除/改名 `config.json`。
- 单个标签页配置可在右侧功能面板 `Share config` 导出、`Load config` 导入。

## 10. 其他连接方式

在任一标签页左侧 `Connection` 的连接类型下拉中切换：

- **TCP/UDP**：选择 `TCP` 或 `UDP`，再选 `Client` 或 `Server`。
  - TCP Client：`Target` 填 `host:port`（省略端口时默认 80），可勾选 `Auto reconnect` 并设置重连间隔。
  - TCP Server：`Port` 填本地监听端口；`All clients` 下拉可查看并断开指定客户端。
  - UDP：`Port` 为本地监听端口，`Target` 为发送目标 `host:port`，按数据报收发。
- **SSH**：填写 `Host`、`Port`、`User`、`Password` 或选择 `SSH key` 文件，连接后可配合 `terminal` 插件使用。

![TCP/UDP](../COMTool/assets/tcp_udp.png)

## 11. 其他插件

| 插件                 | 用途             | 说明                                                                                                                                     |
| -------------------- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `Send Receive`     | 通用收发调试     | 本文第 3、6、7 节即此插件                                                                                                                |
| `protocol`         | 自定义协议收发   | 可配置命令帧、CRC 校验、快捷发送按钮与快捷键；其数据链路挂在 `Send Receive` 之下（接收先到 dbg 再转发给 protocol），适合固定帧格式场景 |
| `terminal`         | 终端交互         | 使用 pyte 解析 VT100/ANSI 输出，典型用法是配合 SSH 连接登录后操作命令行                                                                  |
| `Graph`            | 实时曲线         | 双击图形列表添加曲线控件；按帧头解析数据并绘图，支持自定义发送按钮与快捷键                                                               |
| `Water Flow Meter` | 水流量表（只读） | 按表地址组装 `90 1F` 读表指令，接收并解析热量表/水表的 BCD 应答，用法见 11.1                                                           |

![protocol 插件](../COMTool/assets/screenshot_protocol_v2.3.png)

![terminal 插件](../COMTool/assets/screenshot_terminal.png)

![Graph 插件](../COMTool/assets/screenshot_graph.png)

新增功能页：点击标签栏右侧 `+`，选择插件；也可从文件加载自定义插件（`Load plugin from file`）。

### 11.1 水流量表（`Water Flow Meter`）

只读的表计页：主区复刻 `Send Receive`（接收区 + 发送区 + 发送历史），并新增「解析结果」区与左侧 `Meter Command` 分组。首次启动会自动创建该标签页；手动关闭后不再自动添加。

1. `Meter Address`：填 14 位十六进制表地址，按显示顺序填写，如 `61159002000000`（帧内为低字节在前）。
2. `Read Command`：只读，实时显示按地址组装出的读指令，可用于核对。
3. 按设备参数打开串口（热量表常见 2400-8-E-1）后：
   - `Read Once`：发送一次读表指令；
   - `Auto Read`：按右侧 `ms` 间隔定时读取（最小 100ms），取消勾选即停止。
4. 每收到一帧合法应答，会在「解析结果」区输出：热功率、流速、累积流量、供水温度、回水温度、累积工作时间、实时时间、状态，并附原始帧；未知 DI 或校验错误的帧不会产生解析行。
5. 上方接收区仍按 `Receive Settings` 显示原始数据（建议 `HEX` 模式核对）。

帧格式（CJ/T 188 风格）：

```
FE FE FE FE 68 20 <地址 7 字节，低字节在前> 01 03 90 1F 00 CS 16
CS = sum(68 ... 最后一个数据字节) & 0xFF
```

地址 `61159002000000` 对应读指令：`FE FE FE FE 68 20 00 00 00 02 90 15 61 01 03 90 1F 00 43 16`。

解析说明：

- 应答控制码 `81`，数据区以 `90 1F` 开头；各字段为 BCD，字节顺序与帧内一致（高字节在前，不做反序）。
- 实时时间 7 字节，顺序为 `yy(2) MM dd hh mm ss`，如 `20 26 11 27 03 32 05` → 2026-11-27 03:32:05。
- 样例帧解析结果：热功率 7.17 kW、流速 1.79 m³/h、累积流量 3706 m³、供水 19.04 ℃、回水 22.67 ℃。
- `90 1F` 字段的偏移由样例帧推导（见 `HEAT_FIELDS`）；换用其他型号表计若出现字段错位，可调整 [waterflow.py](../COMTool/plugins/waterflow.py) 中的该表。

## 12. 常见问题

**Q1：`Port` 下拉里没有我的设备？**

- 确认驱动已装（Windows 设备管理器出现 `COMx`；macOS 执行 `ls /dev/cu.*`）。
- 换一根支持数据传输的 USB 线（部分线仅供电）。
- 点击端口下拉重新扫描，或重启软件。

**Q2：点 `OPEN` 报 `Open Failed`？**

- 端口被其他程序占用（Arduino IDE 串口监视器、`screen`、`minicom`、其他调试助手），先关闭占用程序。
- macOS 不要选 `/dev/tty.*`，改用 `/dev/cu.*`。
- Linux 需把用户加入 `dialout` 组并重新登录。

**Q3：能打开但收不到数据 / 全是乱码？**

- 检查波特率、数据位、校验位、停止位是否与设备一致。
- ASCII 显示乱码时切换右上角编码（如 `GBK`、`UTF-8`），或改用 `HEX` 观察原始字节。
- 确认 TX/RX 是否交叉连接（设备 TX → 模块 RX）。

**Q4：发送中文变成问号或空？**

- ASCII 发送会按当前编码编码，`ASCII` 编码无法表示中文；请把编码切换为 `UTF-8` / `GBK`。

**Q5：勾了定时发送，怎么停止？**

- 取消 `Timed Send` 勾选即可停止循环；关闭串口后不会再真正发出数据，但建议先取消勾选。

**Q6：接收区数据一直接在一起不换行？**

- 勾选 `Auto Linefeed ms` 并设置合理的停顿时间；或勾选 `Timestamp`。设备本身发送 `\n` 时也会换行。

**Q7：macOS 首次打开提示「无法验证开发者」？**

- 「系统设置 → 隐私与安全性」中允许该应用；或右键应用图标选择「打开」。

**Q8：Windows 杀毒软件报毒？**

- 这是 PyInstaller 打包的常见误报，可加白名单；或使用 `pip install comtool` / 源码方式运行。

**Q9：配置改乱了怎么恢复？**

- 退出软件后删除 `~/.config/comtool/config.json`（Windows 为 `%APPDATA%\COMTool\config.json`），重新启动即恢复默认。

**Q10：想同时开多个窗口？**

- 可关闭/拖出标签页，或 macOS 在 Dock 右键「新建窗口」、Windows 直接再次启动程序。

## 13. 从源码运行与插件开发

```bash
# 依赖
pip3 install -r requirements.txt

# 可选：重新生成翻译（新增/修改 .po 后）
python3 COMTool/i18n.py finish

# 运行
python3 COMTool/Main.py

# 打包见第 14 节
```

- 插件开发文档：[plugins.md](./plugins.md) / [plugins_zh.md](./plugins_zh.md)
- 开发笔记：[dev.md](./dev.md)
- 主题定制：复制 `COMTool/assets/qss/style-light.qss` 为 `style-<名称>.qss` 后修改，重启即可在主题列表中选择。
- 本仓库的改动记录与方案见 [`doc_ax/修改记录.md`](../doc_ax/修改记录.md)、[`doc_ax/修改方案.md`](../doc_ax/修改方案.md)。

## 14. 打包发布（Windows / macOS / Linux）

### 14.1 先明确：PyInstaller 不能跨平台编译

- 在 Windows 上只能产出 Windows 的 `comtool.exe`；macOS 的 `.app/.dmg` 必须在 macOS 上打；Linux 同理。
- 所以「跨平台的包」分两种：
  1. **源码包（真正跨平台）**：一份源码 zip，Windows/macOS/Linux 解压即可运行，适合先在 Windows 上验证功能。本仓库已生成 `dist_pack/comtool_v3.4.1_src.zip`。
  2. **各平台二进制**：在对应系统上分别执行 `python pack.py`。仓库自带 GitHub Actions（`.github/workflows/release_windows.yml`、`release_macos.yml`、`release_linux.yml`），发布 release 时自动产出三平台安装包。

### 14.2 源码包：在 Windows 上验证（推荐先做）

macOS / Linux 上生成源码包（仓库根目录，`.mo` 会一并打进去）：

```bash
python3 COMTool/i18n.py finish      # 先生成翻译 .mo
zip -r comtool_v3.4.1_src.zip . \
  -x '.git/*' '.venv/*' '*/__pycache__/*' '__pycache__/*' \
     'dist/*' 'build/*' '*.pyc' '.idea/*' '.screenshots/*' '*.zip' '*.spec' '*.log'
```

Windows 上使用：

1. 解压 zip（路径尽量不要有中文/空格）。
2. 双击 `tool\run_windows.bat`：自动创建 `.venv`、安装 `requirements.txt`、启动程序。
3. 或手动执行：

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python COMTool\Main.py
```

> 需要 Python 3.8+（建议 3.9 x64）；首次安装 PyQt5 需要能访问 pypi。

### 14.3 Windows 打包 exe（必须在 Windows 上执行）

准备：Windows 10/11 x64、Python 3.9 x64、可联网；用官方 `pack.py` 生成 `.7z` 时还需要安装 7-Zip 并把 `7z` 加入 PATH。

```bat
py -3 -m venv .venv .venv\Scripts\activate
pip install -r requirements.txt
pip install pyinstaller pyinstaller-hooks-contrib
python setup.py sdist bdist_wheel   :: 可选
python pack.py
```

产物：

- `dist\comtool\`：绿色版目录，入口 `comtool.exe`
- `comtool_windows_v3.4.1.7z`：发布用压缩包（由 7-Zip 生成）

没有 7-Zip 时用仓库脚本 `tool\pack_windows.bat`：它用 PyInstaller + PowerShell `Compress-Archive`，产出 `dist\comtool\` 和 `comtool_windows_v3.4.1.zip`。

### 14.4 macOS 打包

```bash
pip3 install -r requirements.txt pyinstaller
python3 pack.py
```

- 产物：`dist/comtool.app`、`comtool_macos_v3.4.1.dmg`（`pack.py` 会用 `npm i -g create-dmg`）。
- 没有签名证书时 dmg 生成可能失败，可直接压缩 app：

```bash
ditto -c -k --sequesterRsrc --keepParent dist/comtool.app comtool_macos_v3.4.1.zip
```

- 未签名 app 首次打开：右键 →「打开」，或「系统设置 → 隐私与安全性」放行。

### 14.5 Linux 打包

```bash
pip3 install -r requirements.txt pyinstaller
python3 pack.py
```

产物：`comtool_ubuntu_v3.4.1.tar.xz`（解压后运行 `comtool/comtool`）。

### 14.6 打包常见问题

- **缺模块（如 `babel.numbers`）**：加入 `pack.py` 的 `hidden_imports` 后重新打包。
- **打包后闪退看不到日志**：`-w` 模式没有控制台，先在 cmd 里运行 `dist\comtool\comtool.exe` 看报错，或临时去掉 `-w` 打包。
- **图标/翻译/协议模板丢失**：检查 `--add-data` 的路径分隔符（Windows 用 `;`，macOS/Linux 用 `:`），并确认 `COMTool/assets`、`locales`、`protocols` 都在。
- **换 Python 版本后打包异常**：删除 `build/`、`dist/`、`comtool.spec` 再重打。
- **Windows 杀毒误报**：PyInstaller 单文件/打包产物常见误报，添加信任或使用绿色版目录。
- **多实例**：macOS 的 `comtool.spec` 已在 `pack.py` 中写入 `LSMultipleInstancesProhibited=False`，可多开。

### 14.7 增量补丁包（只更新改动文件）

完整包有数百 MB，小版本修复时只需发布补丁包 `comtool_patch_v<版本>.zip`（如 `comtool_patch_v3.4.1.zip`）。

- 补丁包内容：只包含相对上一个已部署版本有变更的文件，并保留原目录结构，例如：

```
comtool/comtool.exe
comtool/_internal/base_library.zip
comtool/_internal/locales/zh_CN/LC_MESSAGES/messages.mo
comtool/_internal/locales/zh_CN/LC_MESSAGES/messages.po
```

- 生成方式：以现有部署目录为基线做 MD5 快照，重新打包后对比，仅把新增/变化的文件按目录结构收集到补丁包（部署目录见 `dist\comtool`）。

使用步骤：

1. 关闭正在运行的 COMTool（否则 `comtool.exe` 被占用会覆盖失败）。
2. 把补丁 zip **解压到 `comtool` 文件夹的上一级目录**（即完整包解压后、能看到 `comtool` 目录的那一层），不是解压进 `comtool` 内部。
3. 提示文件已存在时选择「替换/覆盖」。
4. 重新启动 `comtool\comtool.exe`，在标题栏「关于/帮助」窗口中确认版本。

注意：

- 必须解压到「包含 `comtool` 目录的那一层」，因为补丁包内已带 `comtool/` 前缀；多解压一层会变成 `comtool\comtool\...`。
- 补丁只覆盖改动文件，未包含的旧文件（如插件、资源）保持原样，因此只能用于已有完整部署的目录做升级；全新机器请使用完整包（第 14.3 节的 `.7z`/绿色版目录）。
- 跨大版本（依赖、Python 运行时变动）升级仍建议用完整包覆盖，避免残留旧依赖。

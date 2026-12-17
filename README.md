# SZU Network Guardian

[![Build Windows EXE](https://github.com/Georgeupup/szu-network-guardian/actions/workflows/build-windows.yml/badge.svg)](https://github.com/Georgeupup/szu-network-guardian/actions/workflows/build-windows.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
![Platforms](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-2563EB)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

一个用于深圳大学校园网的断线检测与自动重连工具。Windows、macOS 和 Linux 共用同一套认证和监控逻辑，可以选择图形界面或纯终端。运行源码需要 Python 3.10 或更高版本。

请先连接 `SZU_WLAN` 或校园网网线。程序负责网络接通后的校园网认证。关闭 Wi-Fi、拔出网线或主动断开无线网络时，需要先恢复网络连接。

## 快速开始

Windows、macOS 和 Linux 可以使用同一份 Conda 配置。安装 [Miniforge](https://github.com/conda-forge/miniforge)、Miniconda 或 Anaconda 后，在含有 `environment.yml` 的项目目录打开终端。Windows 可以使用 Anaconda Prompt 或 Miniforge Prompt。

### 首次安装

在能联网时执行一次。完整环境同时支持图形界面和纯终端。

```bash
conda env create -f environment.yml
```

Conda 从 conda-forge 安装 Python 3.12、Tk 和 pip，再由环境内的 pip 根据 `requirements.txt` 安装各平台所需的 Python 包。项目依赖安装在 `szu-guardian` 环境中。换电脑只需复制源码包，然后在新电脑上运行相同的创建命令。

### 日常启动

每次新开终端时执行 `conda activate szu-guardian`，然后任选一种模式。

| 模式 | 命令 |
| --- | --- |
| 图形界面 | `python main.py` |
| 纯终端持续监控 | `python main.py --cli` |
| 单次检测，断线时自动重连 | `python main.py --once` |

也可以不激活环境，直接运行 `conda run -n szu-guardian --no-capture-output python main.py --cli`。保留 `--no-capture-output` 可以交互输入密码和实时查看日志。

更新源码后，如果依赖有变化，请执行 `conda env update -n szu-guardian -f environment.yml`。移动项目目录后可继续使用原有环境。

### 仅需终端的精简安装

服务器或 SSH 用户可以选择独立的精简环境。已经创建完整环境的用户可以跳过这一步。

```bash
conda env create -f environment-cli.yml
conda activate szu-guardian-cli
python main.py --cli
```

精简环境只安装 `requirements-cli.txt` 中的应用依赖。macOS 和 Linux 用户需要系统凭据库时可使用完整环境，或通过 `--password-stdin` 提供密码。升级精简环境使用 `conda env update -n szu-guardian-cli -f environment-cli.yml`。

### 图形界面

默认打开图形界面，也可以显式指定 `--gui`。完整环境包含 Tk，可用 `python -m tkinter` 检查窗口显示。程序会选择系统中已安装的中文字库。Ubuntu 首次运行若中文显示成方框或空白，请安装 Noto CJK 字体后重启程序。

```bash
sudo apt update
sudo apt install fonts-noto-cjk
```

可以用 `fc-list :lang=zh family` 检查系统是否已检测到中文字体。若列表为空，请确认字体包安装成功。

1. 填写账号和密码，按实际位置选择教学 / 办公区或宿舍区。默认教学 / 办公区，检测间隔为 5 分钟。
2. 点击“开始守护”。程序会保存设置，立即检测并在断线时尝试认证。点击“停止”可停止后续检查。
3. 最小化窗口可继续监控。macOS 和 Linux 关闭窗口即退出。Windows 有可用托盘时，关闭窗口会缩到托盘，可从托盘菜单退出。

勾选“登录系统后自动启动”并保存后，下次登录图形桌面时生效。Windows 使用当前用户的 Run 注册表项，macOS 使用用户 LaunchAgent，Linux 使用 XDG 桌面自启动。系统登录项会记录这台电脑上的路径。在同一台电脑移动源码目录后，从新位置运行并在勾选启动项的状态下点击“保存设置”，即可更新路径。密码无法读取时，窗口会显示并等待输入。

### 纯终端或 SSH

纯终端运行无需 Tk、显示器或托盘。

```bash
python main.py --cli --zone office --interval 5
```

程序会提示输入账号并隐藏密码输入，按 Ctrl+C 停止。宿舍区使用 `--zone dormitory`。选用实验性的 `--zone auto` 时，教学区登录失败会接着尝试宿舍区，后者通过明文 HTTP 发送密码。建议明确选择区域。

| 场景 | 命令 |
| --- | --- |
| 持续监控宿舍区，每 3 分钟一次 | `python main.py --cli --zone dormitory --interval 3` |
| 仅检测一次，断线时自动重连并复查 | `python main.py --once --zone office` |
| 保存设置并启动监控 | `python main.py --cli --zone office --save` |
| 重新输入密码并更新已保存的设置 | `python main.py --cli --password-stdin --save` |
| 由任务调度器从标准输入提供一行密码 | `python main.py --once --username 学号 --password-stdin` |
| 使用系统路由和 DNS | `python main.py --cli --no-direct` |
| 查看全部参数 | `python main.py --help` |

终端默认读取图形界面的设置，参数仅本次生效，添加 `--save` 才写回配置。检测间隔允许 1～1440 分钟。`--password-stdin` 会跳过系统凭据库读取，可由密码管理器通过管道传入密码，交互终端则使用隐藏输入。请避免将密码写进命令或脚本。没有可用密码且无法交互时，程序会报错退出。

`--once` 返回 0 表示联网成功，1 表示检测或重连失败，2 表示配置或参数错误。Ctrl+C 返回 130。持续监控时即使本次检查失败，程序也会按间隔重试。请避免对同一账号同时运行多个监控实例。

### 直接使用启动脚本

已有 Python 3.10 以上版本也可运行 `python run.py` 或 `python run.py --cli`。启动脚本优先复用已激活的项目 Conda 环境。检测到 Conda 时，脚本会查找相应环境并在缺失时自动创建。纯终端可复用完整环境。初次仅运行终端时默认创建精简环境，macOS 和 Linux 使用 `--save` 时会选择完整环境。

未找到 Conda 时，`run.py` 保留原有的 venv 启动方式，在当前用户的 `~/.szu-network-guardian/venvs/` 下创建独立环境。无需分发 `.venv` 或手动编辑激活脚本。自行管理环境的用户也可以通过 `python -m pip install -r requirements.txt` 安装依赖，然后运行 `python main.py`。

### 已发布的 Windows 图形版

可从 [Releases](https://github.com/Georgeupup/szu-network-guardian/releases/latest) 下载 Windows EXE。现有 Windows 打包脚本生成窗口程序，终端模式以及本次跨平台改动请按上面的源码方式运行。签名信息见 [Code Signing Policy](#code-signing-policy)。

## 构建 Windows EXE

双击 `build.bat`，或在 PowerShell 中运行：

```powershell
.\build.ps1
```

构建脚本会创建独立的 `.venv-build` 环境、执行自动化测试，并生成：

```text
dist\SZU-Network-Guardian-v1.2.3.exe
```

也可以在仓库的 [Actions 页面](https://github.com/Georgeupup/szu-network-guardian/actions/workflows/build-windows.yml) 手动运行 `Build Windows EXE`，然后下载构建产物。

> [!IMPORTANT]
> 请先把 EXE 移动到最终位置，再勾选“登录系统后自动启动”。开机启动项会记录 EXE 的当前位置；移动文件后需要取消并重新勾选。

## 配置与日志

| 系统 | 默认数据目录 | 密码存储 |
| --- | --- | --- |
| Windows | `%LOCALAPPDATA%\SZUNetworkGuardian` | Windows DPAPI，兼容原配置 |
| macOS | `~/Library/Application Support/SZUNetworkGuardian` | macOS 钥匙串 |
| Linux | `$XDG_CONFIG_HOME/szu-network-guardian`，默认为 `~/.config/szu-network-guardian` | Secret Service，例如已解锁的 GNOME Keyring |

目录中包含 `config.json` 和 `logs/guardian-YYYY-MM-DD.log`。可用 `SZU_GUARDIAN_DATA_DIR` 覆盖目录。界面显示最近 3 小时记录，磁盘日志按日保存，自动清理 7 天前的日志。

macOS 和 Linux 的完整环境包含 `keyring`，可通过 `python main.py --cli --save` 保存设置。自行管理 Python 环境时请安装完整依赖。若凭据库不可用，程序会提示下次重新输入，仍可保存账号、区域和间隔等设置。无桌面 Linux 用户可用 `--password-stdin` 从外部密码管理器读取。

## 网络检测和直连

教学 / 办公区会先检查深澜 SRun 会话，检测到认证已失效时即使部分白名单站点仍可打开也会重新认证。联网检测要求 Microsoft 与百度两个请求均通过。登录后会分阶段复查，休眠恢复或检测失败后会重建网络客户端。

默认启用直连。程序会过滤常见的 Fake-IP 和本地回环地址，优先选择 `172.30.0.0/16` 内的本机 IPv4 地址，并尝试绑定源地址。Windows 会读取网卡 DNS，macOS 使用 `scutil --dns`，Linux 读取 systemd-resolved、NetworkManager 或 `/etc/resolv.conf` 中可用的 IPv4 DNS。解析失败时会依次使用内置 DNS。

源地址绑定不能保证绕过所有 VPN 或 TUN 路由。找不到网卡或直连 DNS 超时时，先确认已连接校园网，再尝试取消界面的直连选项或使用 `--no-direct`。两种模式均忽略环境代理。

## 认证接口

| 网络区域 | 认证方式 | 地址 |
| --- | --- | --- |
| 教学 / 办公区 | 深澜 SRun challenge 登录 | `https://net.szu.edu.cn` |
| 宿舍区 | ePortal 登录 | `http://172.30.255.42:801/eportal/portal/login/` |

教学区已经从旧版 Dr.COM 简单表单迁移到带 challenge 的 SRun 认证。以下模块负责认证和监控。

- `szu_guardian/srun.py`：SRun 加密和登录流程
- `szu_guardian/network.py`：区域识别、联网检测和重连流程
- `szu_guardian/monitor.py`：后台监控调度
- `szu_guardian/tray.py`：Windows 系统托盘

## 项目结构

```text
.
├── .github/workflows/       # 三平台测试与 Windows 自动构建
├── szu_guardian/
│   ├── cli.py               # 终端模式与输入处理
│   ├── local_log.py         # 本地日志与自动清理
│   ├── direct_network.py    # 网卡地址绑定与直连 DNS
│   ├── monitor.py           # 后台监控
│   ├── network.py           # 网络检测与认证入口
│   ├── srun.py              # SRun 协议实现
│   ├── startup.py           # 跨平台桌面登录启动
│   ├── storage.py           # 配置与系统凭据库
│   ├── tray.py              # 系统托盘
│   └── ui.py                # 图形界面
├── tests/                   # 自动化测试
├── build.ps1                # Windows 打包脚本
├── environment.yml          # Conda 图形和终端环境
├── environment-cli.yml      # Conda 精简终端环境
├── run.py                   # 跨平台启动与本机环境准备
├── main.py                  # 程序入口
├── requirements-cli.txt     # 纯终端依赖
└── requirements.txt         # 完整依赖
```

<a name="code-signing-policy"></a>

## 代码签名 / Code Signing Policy

SignPath 接入后，Windows 正式版将使用以下签名服务和证书。

> Free code signing provided by SignPath.io, certificate by SignPath Foundation

- 提交者与审阅者（Committers and reviewers） [@Georgeupup](https://github.com/Georgeupup)
- 签名审批者（Signing approver） [@Georgeupup](https://github.com/Georgeupup)
- [隐私政策 / Privacy Policy](#privacy-policy)

<a name="privacy-policy"></a>

## 隐私与安全

> SZU Network Guardian makes the network requests listed below when you start monitoring, run a check, or use automatic monitoring. It sends campus credentials for campus network authentication only. It does not send telemetry or upload local settings or logs.

程序仅为校园网认证、联网检测和域名解析发起下列请求。检测和 DNS 请求不包含校园网账号或密码。联网服务和 DNS 解析器可看到请求的来源 IP。

点击“停止”可停止后续检测。取消勾选“登录系统后自动启动”和“程序启动后自动监控”，再点击“保存设置”，即可关闭自动监控。

| 用途 | 地址 | 发送的信息 |
| --- | --- | --- |
| 教学 / 办公区 SRun 认证 | `https://net.szu.edu.cn` | 查询会话状态。登录时发送校园网账号、客户端 IP、操作系统名称和基于 challenge 生成的认证数据。当前实现不验证服务器的 TLS 证书。 |
| 宿舍区 ePortal 认证 | `http://172.30.255.42:801/eportal/portal/login/` | 通过未加密的 HTTP 查询参数发送校园网账号和密码。 |
| Microsoft 联网检测 | `http://www.msftconnecttest.com/connecttest.txt` | 请求固定的检测文本。[Microsoft 隐私声明](https://www.microsoft.com/zh-CN/privacy/privacystatement) |
| 百度联网检测 | `https://www.baidu.com/s` | 发送一次性随机搜索词以避免命中缓存。[百度隐私政策](https://privacy.baidu.com/policy/) |
| 常规 DNS | 系统或网卡配置的 DNS | 查询认证和联网检测所需的域名。 |
| 直连模式 DNS 兜底 | `192.168.247.6`、`223.5.5.5`、`119.29.29.29`、`114.114.114.114`（UDP 53） | 网卡配置的 DNS 不可用或未能解析时，依次查询内置 DNS。[阿里云隐私政策](https://terms.aliyun.com/legal-agreement/terms/suit_bu1_ali_cloud/suit_bu1_ali_cloud202107091605_49213_4_12_19291.html) · [DNSPod 隐私声明](https://docs.dnspod.cn/account/privacy-policy/) · [114DNS 服务说明](https://www.114dns.com/faq.html) |

上表列出程序配置的请求目标。允许跟随 HTTP 重定向的请求还可能访问服务返回的跳转地址。

- 源码和构建产物不包含预设账号或密码。
- 日志保存在本机。程序会过滤请求异常中的地址与凭据，分享日志前仍请检查是否含有个人信息。
- 配置中包含账号。请勿公开上传配置文件或日志。

## Acknowledgements / 致谢

本项目在以下开源项目和公开技术资料的基础上完成，感谢原作者与贡献者：

- [ackness/szu-autoconnect](https://github.com/ackness/szu-autoconnect)：本项目最初参考的深圳大学校园网自动重连脚本，包括旧版 Dr.COM 登录思路和基础监控结构。
- [Sleepstars/SZU-login](https://github.com/Sleepstars/SZU-login)：提供新版深圳大学教学/办公区 SRun、宿舍区 ePortal 接口及登录流程的重要参考。
- [vidar-team/srun-login](https://github.com/vidar-team/srun-login)：SRun challenge、XXTEA/XEncode、校验和与自定义 Base64 流程的上游实现。
- E99p1ant 及上述项目的所有贡献者：感谢其在 SRun 协议实现与开源维护方面的工作。

`szu_guardian/srun.py` 包含基于 MIT 许可实现的 Python 移植。第三方归属和许可说明请参阅 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 运行测试

在安装好依赖的 Python 环境中，进入项目目录执行 `python -m unittest discover -s tests -v`。测试使用临时配置和模拟网络响应，不需要校园网账号。在 macOS 或 Linux 桌面运行 `SZU_TEST_GUI=1 python -m unittest discover -s tests -v` 可额外检查窗口。Linux 无显示器时可以使用 `xvfb-run -a` 提供虚拟显示器。

## 贡献

欢迎提交 Issue 和 Pull Request。若学校调整认证方式，请附上脱敏后的响应格式或错误日志，切勿提交真实账号、密码或认证数据。

## 许可证

本项目采用 [MIT License](LICENSE)。

## 免责声明

本项目仅用于维护本人账号的正常校园网连接。请遵守学校网络管理规定；因认证接口变更、账号状态、网络环境或不当使用导致的问题，项目作者不承担责任。

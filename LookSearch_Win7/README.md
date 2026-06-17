# LookSearch — Windows 7 客户端（PySide2 / Qt5）

面向 **Windows 7 SP1 64 位** 办公电脑的独立客户端，与仓库根目录 Win10 版（PySide6 / Qt6）**源码与打包分离**。

| 项 | Win10 版（根目录） | Win7 版（本目录） |
|----|-------------------|-------------------|
| Qt 绑定 | PySide6 | **PySide2** |
| 打包 Python | 3.10+ | **3.8～3.10**（推荐 3.8.10） |
| 输出目录 | `deploy/offline_bundle/client_dist/LookSearch/` | `deploy/offline_bundle/client_dist/LookSearch_Win7/` |
| 打包脚本 | `deploy/prepare_offline_client.bat` | `deploy/prepare_offline_client.bat` |

界面资源（`ui/`、`resources/`、`images/`）与 Win10 版**共用仓库根目录**，无需复制。

---

## 本地开发运行

**须 Python 3.8～3.10**（PySide2 无 3.11+ wheel）。本机若是 Python 3.13，不能直接跑 Win7 版 demo，请：

- 安装 [Python 3.8.10 amd64](https://www.python.org/downloads/release/python-3810/)，或  
- 在 Win10 开发机上用仓库根目录 `start_demo.bat`（PySide6 版，功能相同）

```bat
cd LookSearch_Win7
set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
pip install -r requirements.txt
set LOOK_API_BASE=http://192.168.100.221:8000
start_demo.bat
```

`start_demo.bat` 会自动检测 Python 版本并尝试安装 PySide2。

---

## 离线打包（有网 Windows 打包机）

### 方式 A：Conda（可与 Win10 的 lookpack 并存）

| 环境 | Python | 用途 |
|------|--------|------|
| `lookpack`（你已有） | 3.11+ | **仅 Win10** 客户端打包 |
| `lookpack_win7`（新建） | **3.8** | **仅 Win7** 客户端打包 |

在 **Anaconda Prompt** 执行（wheel 已放在 `offline_bundle\wheels\client` 时，Conda **只装 Python 3.8**，PySide2 用本地 pip 安装）：

```bat
LookSearch_Win7\deploy\setup_win7_pack_conda.bat
conda activate lookpack_win7
LookSearch_Win7\deploy\prepare_offline_client.bat
```

或仅创建空环境后手动 pip：

```bat
conda create -n lookpack_win7 -y python=3.8 pip
conda activate lookpack_win7
pip install --no-index --find-links=LookSearch_Win7\deploy\offline_bundle\wheels\client -r LookSearch_Win7\requirements.txt pyinstaller
```

**不要**用默认 Anaconda 3.13 或 `lookpack` 打 Win7 包（无 PySide2 / 版本过高）。

### 方式 B：venv（python.org 3.8.10）

1. 安装 **Python 3.8.10 amd64**（[下载](https://www.python.org/downloads/release/python-3810/)）  
   DLL 错误时安装 [VC++ 2015–2022 x64](https://aka.ms/vs/17/release/vc_redist.x64.exe) 并重启。
2. `set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe`
3. `LookSearch_Win7\deploy\setup_win7_pack_env.bat`
4. `LookSearch_Win7\deploy\pack_win7_client.bat`

### 手动方式

1. 安装 Python 3.8.10  
2. `LookSearch_Win7\deploy\download_client_wheels.bat`（可选）  
3. `set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe` → `prepare_offline_client.bat`

4. 产物：`LookSearch_Win7\deploy\offline_bundle\client_dist\LookSearch_Win7\LookSearch.exe`

---

## 现场部署（Win7 办公电脑）

1. 复制整文件夹 `LookSearch_Win7\`（来自 `client_dist`）到办公电脑
2. 同目录放置 `deploy\client_launcher.bat`（或修改其中的 `LOOK_API_BASE`）
3. 双击 `client_launcher.bat` 启动

**勿**在 Win7 上使用 Win10 版 `LookSearch.exe`（PySide6 无法在 Win7 运行）。

---

## 目录说明

| 路径 | 说明 |
|------|------|
| `main.py` | PySide2 入口 |
| `look_app/` | 客户端逻辑（与根目录 `look_app/` 功能对齐，Qt API 已适配 PySide2） |
| `requirements.txt` | PySide2 + requests |
| `deploy/` | 打包 spec、wheel 缓存、启动脚本 |

业务逻辑变更时：优先改根目录 `look_app/`，再同步到本目录 `look_app/`（注意 PySide6/PySide2 枚举差异）。功能与 Win10 版对齐（含运行批次下拉、公卫科切换、`api_base.txt` 等）。

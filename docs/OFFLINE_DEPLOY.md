# 内网离线部署手册

> **前提**：221 与各办公电脑**不能访问互联网**，不能在现场 `pip install`。  
> **221 Windows、无 Docker、已有 MySQL** → 直接看 **[DEPLOY_221_WINDOWS.md](./DEPLOY_221_WINDOWS.md)**（推荐路径）。

现场 API：`http://192.168.100.221:8000`（HTTP）。数据库步骤见 [DEPLOY.md](./DEPLOY.md)、[IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md)。

---

## 0. 221 Windows 推荐（FastAPI exe + 客户端 exe）

| 步骤 | 有网打包机 | 221 / 办公电脑 |
|------|------------|----------------|
| API | `deploy\prepare_offline_server.bat` → `api_dist\LookSearchAPI\` | `deploy\start_production_offline.bat`，**无需 Python** |
| Win10 客户端 | `deploy\prepare_offline_client.bat` → `client_dist\LookSearch\` | `client_launcher.bat` + `api_base.txt`，**无需 Python** |
| Win7 客户端 | `LookSearch_Win7\deploy\prepare_offline_client.bat` | `LookSearch_Win7\` + launcher，**无需 Python** |
| MySQL | — | 221 **已有**，`.env` 用 `127.0.0.1` |

---

## 1. 总体思路

| 组件 | 离线策略 | 221 / 办公电脑是否需要 Python |
|------|----------|-------------------------------|
| **后端 API** | PyInstaller `LookSearchAPI.exe`（首选）；备选 `backend\venv`（`install_backend_on_server.bat`） | **不需要** |
| **桌面客户端** | PyInstaller `LookSearch.exe`（Win10）；Win7 见 `LookSearch_Win7/` | **不需要** |
| **MySQL** | 221 已有，与代码分开 | — |

```mermaid
flowchart LR
  subgraph online [有网打包机]
    S[prepare_offline_server.bat]
    C[prepare_offline_client.bat]
    S --> API[api_dist/LookSearchAPI.exe]
    C --> CLI[client_dist/LookSearch.exe]
  end
  subgraph transfer [U盘]
    API
    CLI
    SRC[backend deploy sql]
  end
  subgraph server [221 Windows]
    RUN[start_production_offline.bat]
  end
  subgraph pc [办公电脑]
    LAUNCH[client_launcher.bat]
  end
  API --> RUN
  SRC --> RUN
  CLI --> LAUNCH
```

---

## 2. 打包机要求（有互联网）

| 项 | 要求 |
|----|------|
| 系统 | **Windows 64 位**（与 221、办公电脑一致） |
| Python | **3.10 或 3.11 amd64**（221 若重装 Python 须同一大版本） |
| 网络 | 能 `pip download` / `pip install` |
| 磁盘 | 约 1～2 GB（venv + exe + wheels） |

---

## 3. 生成离线包（打包机上）

**221 服务端（仅 FastAPI）：**

```bat
deploy\prepare_offline_server.bat
```

**办公电脑客户端（Win10）：**

```bat
deploy\prepare_offline_client.bat
```

**Win7 办公电脑：**

```bat
LookSearch_Win7\deploy\prepare_offline_client.bat
```

**两者都要（Win10 包）：**

```bat
deploy\prepare_offline_bundle.bat
```

等价于**依次**执行 `prepare_offline_server.bat`（221 API）+ `prepare_offline_client.bat`（办公电脑 exe），省事时用这一条即可；只要 API 或只要客户端则分别跑对应脚本。

`prepare_offline_server.bat` 会：

1. 下载 wheel 备份 → `wheels/backend/`
2. PyInstaller 打包 → `offline_bundle/api_dist/LookSearchAPI/`（含 `LookSearchAPI.exe`）

`prepare_offline_client.bat` 会打包 → `offline_bundle/client_dist/LookSearch/`

**额外手动准备（强烈建议）**：

从 [python.org](https://www.python.org/downloads/windows/) 下载与打包机**同版本**的 **Windows installer (64-bit)**，放入：

```text
deploy/offline_bundle/installers/python-3.11.x-amd64.exe
```

供 221 从未装 Python 或 venv 路径失效时离线安装。

---

## 4. 拷入内网的内容清单

打成一个文件夹（例如 `LookSearch_离线部署_20260520`）：

| 路径 | 必需 | 说明 |
|------|------|------|
| `deploy/offline_bundle/` | ✅ | venv、wheels、client_dist |
| `backend/` | ✅ | 源码（**不要**带开发用 `.env`） |
| `deploy/` | ✅ | 启动脚本、`env.production.example`、SQL |
| `docs/` | 建议 | 实施与验收文档 |
| `backend/.env` | 在 221 **新建** | 从 `deploy/env.production.example` 复制后填密钥 |

**不必拷**：`.git`、`__pycache__`、本地 Anaconda、开发机 `.env`。

**221 解压建议固定路径**（减少 venv 路径问题）：

```text
D:\Look_Search_APP\
```

---

## 5. 221 服务器部署（无网）

### 5.1 解压与配置

```text
D:\Look_Search_APP\
  backend\
  deploy\
    offline_bundle\
      api_dist\LookSearchAPI\
      wheels\
      client_dist\
    env.production.example
    start_production_offline.bat
```

1. 复制 `deploy\env.production.example` → `backend\.env`
2. 填写 `JWT_SECRET`、`GATEWAY_PASSWORD` 等（见 [DEPLOY.md](./DEPLOY.md)）
3. 按 [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) 在 MySQL 执行网关库 SQL（Navicat/本机客户端，与 Python 离线包无关）

### 5.2 启动 API（方式一，推荐）

```bat
D:\Look_Search_APP\deploy\start_production_offline.bat
```

使用 `offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe`，**无需 pip**。

验证：`http://127.0.0.1:8000/health`

### 5.3 venv 无法启动时（方式二）

若提示找不到 Python 或 venv 损坏（常见于解压路径与打包路径不一致）：

1. 运行 `deploy\offline_bundle\installers\python-3.11.x-amd64.exe`（勾选 Add to PATH 可选）
2. 执行：

```bat
D:\Look_Search_APP\deploy\install_backend_on_server.bat
```

会在 `backend\venv` 用**离线 wheel** 重建环境（仍不需要互联网）。

3. 临时启动：

```bat
cd D:\Look_Search_APP\backend
..\backend\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 5.4 注册 Windows 服务（可选）

用 NSSM 时，可执行文件填：

```text
D:\Look_Search_APP\backend\venv\Scripts\python.exe
```

参数：

```text
-m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

工作目录：`D:\Look_Search_APP\backend`

---

## 6. 办公电脑部署（无网）

### 6.1 拷贝客户端

将打包产物拷到每台电脑，例如：

```text
D:\LookSearch\
  LookSearch\          ← 来自 offline_bundle\client_dist\LookSearch 整个文件夹
    LookSearch.exe
    （及 PySide6 等依赖 dll）
  client_launcher.bat  ← 来自 deploy\client_launcher.bat
  api_base.txt         ← launcher 写入；直接双击 exe 时也会读取
```

**Win7**：拷贝 `LookSearch_Win7\` 整文件夹 + `LookSearch_Win7\deploy\client_launcher.bat`（勿用 Win10 版 exe）。

### 6.2 启动

双击 `client_launcher.bat`。脚本设置 `LOOK_API_BASE` 并同步 **`api_base.txt`**（与 bat 同级）。

也可桌面快捷方式指向 exe；须同目录有 `api_base.txt`，或快捷方式/环境中设置 `LOOK_API_BASE`。

### 6.3 注意

- **必须在真实办公 IP 的电脑上**测登录（院区由 IP 绑定识别）。
- 办公电脑**不需要**安装 Python、不需要 pip。
- 若 exe 被杀软拦截，需内网白名单（PyInstaller 常见误报）。

---

## 7. 版本升级流程（仍无网）

| 变更 | 打包机 | 内网操作 |
|------|--------|----------|
| 后端代码 | 重新跑 `prepare_offline_bundle.bat` 或只更新 `backend/` + 新 venv | 停服务 → 覆盖文件 → `start_production_offline.bat` |
| 客户端 | 重新 PyInstaller，更新 `client_dist`（Win7 另打 `LookSearch_Win7`） | 覆盖各电脑对应文件夹 |
| 仅改 `.env` / SQL | — | 221 上直接改；升级运行批次功能时确认 `HIDDEN_COLUMNS` 含 `title` |
| Python 大版本升级 | 打包机换 Python 后全量重打 wheel + venv | 221 装同版本离线 Python 后重装 venv |

**建议**：每次打包在 `offline_bundle/README.txt` 记录 Python 版本与 git commit，便于对照。

---

## 8. 常见问题

| 现象 | 处理 |
|------|------|
| `No module named uvicorn` | venv 未拷全或路径错；跑 `install_backend_on_server.bat` |
| 打包报 Python 3.8 | 双击 bat 时 PATH 指向 `D:\environment\Python`；先 **Anaconda Prompt** 里 `conda activate` 再打包，或 `set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe` |
| 客户端打不开 / 缺 dll | 必须拷**整个** `LookSearch` 文件夹，不能只拷 exe |
| 登录页「无法连接 API」 | 221 服务未启、防火墙未开 8000、或 `LOOK_API_BASE` 错误 |
| bcrypt / cryptography 安装失败 | wheel 与 Python 版本/位数不一致；打包机与 221 统一 64 位 3.11.x |

---

## 9. 相关脚本索引

| 脚本 | 运行位置 | 作用 |
|------|----------|------|
| `deploy/prepare_offline_bundle.bat` | 有网打包机 | 生成完整离线包 |
| `deploy/start_production_offline.bat` | 221 | 用 offline venv 启 API |
| `deploy/install_backend_on_server.bat` | 221 | wheel 离线重建 `backend/venv` |
| `deploy/client_launcher.bat` | 办公电脑 | 设 API 地址并启动 exe |
| `deploy/start_production.bat` | 221（已装 Python+pip 时） | 在线环境用；**内网无网请用 offline 版** |

---

## 10. 与在线部署文档的关系

- 架构、防火墙、MySQL、验收清单 → [DEPLOY.md](./DEPLOY.md)  
- 网关库 SQL 细则 → [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md)  
- 本文档仅补充：**依赖不能在线安装**时的打包与搬运方式。

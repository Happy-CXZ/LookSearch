# 221 Windows 快速部署（无 Docker、无 Python、无联网）

> **你的场景**：221 已有 MySQL；221 不能上网；221 是 Windows、无 Docker。  
> **做法**：在有网的电脑上打好两个包，U 盘拷进去即可。

---

## 一、两个包，分开发

| 包 | 给谁 | 打包脚本（有网 Windows） | 221/办公电脑要装 Python？ |
|----|------|--------------------------|---------------------------|
| **A. API 服务** | 221 中心服务器 | `deploy\prepare_offline_server.bat` | **不要** |
| **B. Win10 客户端** | Win10 办公电脑 | `deploy\prepare_offline_client.bat` | **不要** |
| **C. Win7 客户端** | Win7 SP1 办公电脑 | `LookSearch_Win7\deploy\prepare_offline_client.bat` | **不要** |

MySQL **不用动架构**，继续用 221 本机已有实例（`127.0.0.1:3306`）。

> **进内网前必做（221 无 Python，这些只能在开发机完成）**  
> 1. 打包 `api_dist` /（若要测客户端）`client_dist`  
> 2. **生成 `app_user` 登录密码 SQL**：`deploy\gen_app_user.bat admin 你的密码 20`  
>    → 得到 `deploy\sql\generated\*.sql`，经 U 盘/他人转发，在 **221 的 Navicat** 对 `db_gateway` 执行  
> 3. **不要把** `gen_app_user_sql.py` 拷到 221 指望在内网运行；221 只需要第 2 步生成的 **.sql 文本文件**

---

## 二、在你本地（有网）操作

> **重要**：`prepare_offline_server.bat` / `prepare_offline_client.bat` **必须联网**运行（会 `pip download`），这是正常的。  
> **221 上不要跑这两个脚本**。221 只运行 `start_production_offline.bat`，不会下载。  
> 想验证离线包：打包完成后**断网**，再跑 `deploy\test_offline_api.bat`。

### 1. 打包 221 用的 FastAPI

```bat
deploy\prepare_offline_server.bat
```

成功标志：存在 **`deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe`**。

若打包失败，常见原因：

| 现象 | 处理 |
|------|------|
| `script ... deploy\backend\run_production.py not found` | 拉取最新代码（spec 路径已修复） |
| `PyInstaller ... Python 3.8` 或找不到脚本 | 勿用全局 `pyinstaller`；脚本已改为 `python -m PyInstaller` + 独立 `pack_venv` |
| `multiple Qt bindings PyQt5 PySide6` | 已用 `pack_venv` 隔离；请更新 `prepare_offline_server.bat` 后重跑 |
| `script ... main.py not found` 或 `D:\Project\main.py` | 已修复：spec 移到 `deploy\look_app_client.spec`，请更新代码后重跑 |
| 长时间停在 Downloading PySide6 | 约 200MB；可浏览器下载 `.whl` 放到 `deploy\offline_bundle\wheels\client\` 后重跑（见该目录 `README.txt`） |
| 没有 `client_dist` | 多为 PySide6 下载超时或 venv 用了 PATH 里 3.8；见下方「打包 Python 版本」 |
| 客户端 QtCore DLL 报错 | 多为 PySide6 6.11+ wheel 不兼容或只拷了 exe；删旧 wheel 重下 6.9.x，整包覆盖 LookSearch |
| `venv 仍是 Python 3.8` | 先 `set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe`（改成你的 3.10+），再重跑 |

```text
deploy\offline_bundle\api_dist\LookSearchAPI\
  LookSearchAPI.exe    ← 221 跑这个
  （及依赖 dll 等）
```

### 打包 Python 版本（客户端尤其重要）

打包机 **必须用 Python 3.10+** 创建 venv，不能用 `D:\environment\Python` 的 3.8。

- 推荐：打开 **Anaconda Prompt**，`conda activate` 你的 3.10+ 环境，再运行打包 bat。
- 或双击 bat 前先执行：`set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe`（改成实际路径）。
- PySide6 的 wheel 标签 `cp38-abi3` 只表示兼容 3.8+，**不代表** 应用 3.8 打包；关键看脚本输出的「打包用 Python」和 `pack_client_venv\pyvenv.cfg` 里 `version = 3.10` 或更高。

### 2. 打包办公电脑用的客户端

```bat
deploy\prepare_offline_client.bat
```

成功标志：存在 **`deploy\offline_bundle\client_dist\LookSearch\LookSearch.exe`**。

**Win7 办公电脑**另跑：

```bat
LookSearch_Win7\deploy\prepare_offline_client.bat
```

产物：`LookSearch_Win7\deploy\offline_bundle\client_dist\LookSearch_Win7\LookSearch.exe`（详见 [LookSearch_Win7/README.md](../LookSearch_Win7/README.md)）。

首次打包会下载 PySide6（约 200MB），需联网且可能需 10～30 分钟。

### 3. 拷进内网 U 盘

**给 221 的文件夹**（示例 `D:\Look_Search_APP\`）：

```text
Look_Search_APP\
  backend\
    .env                 ← 在 221 上从 env.production.example 复制并填写，勿从开发机拷
  deploy\
    offline_bundle\api_dist\LookSearchAPI\
    start_production_offline.bat
    env.production.example
    sql\
  docs\                  （可选）
```

**给各办公电脑（Win10）**：

```text
任意目录\
  LookSearch\            ← client_dist\LookSearch 整文件夹
  client_launcher.bat    ← 来自 deploy\，与 LookSearch 同级
  api_base.txt           ← launcher 自动生成，也可手写一行 API 地址
```

**给 Win7 办公电脑**：`LookSearch_Win7\` 整文件夹 + `LookSearch_Win7\deploy\client_launcher.bat`（或改好 `LOOK_API_BASE` 的副本）。

### 路径有没有硬性要求？

| 组件 | 打包机输出路径 | 221 / 办公电脑 | 说明 |
|------|----------------|----------------|------|
| **API** | `deploy\offline_bundle\api_dist\LookSearchAPI\` | 建议保持 **`D:\Look_Search_APP\deploy\offline_bundle\api_dist\LookSearchAPI\`** | `start_production_offline.bat` 写死了相对项目根的路径；221 上项目根示例为 `D:\Look_Search_APP\` |
| **客户端** | `deploy\offline_bundle\client_dist\LookSearch\` | **任意目录**，文件夹名须为 **`LookSearch`**，与 **`client_launcher.bat` 同级** | 启动器只找「bat 同目录下的 `LookSearch\LookSearch.exe`」，不要求 `deploy\offline_bundle\...` |

221 上 **不必** 保留 `offline_bundle\client_dist\` 这一层；拷出 **`LookSearch` 文件夹本身** 即可。  
API 则建议 **整包保留 `deploy\` 结构**，否则要改 `start_production_offline.bat` 里的 exe 路径。

---

## 三、在 221 上操作（无网）

### 0. 221 本机联调（你现在要做的）

**先拷到 221**（`D:\Look_Search_APP\` 示例）：

| 必拷 | 说明 |
|------|------|
| `deploy\offline_bundle\api_dist\LookSearchAPI\` | 整个文件夹 |
| `deploy\start_production_offline.bat` | 启 API（带控制台，排错用） |
| `deploy\start_production_offline.vbs` | 启 API（无黑窗口，日常用） |
| `deploy\stop_api.bat` | 停止 API |
| `deploy\env.221_test.example` | 联调用 `.env` 模板 |
| `deploy\sql\` | 网关库 SQL |
| `backend\` | 空目录即可，用来放 `.env` |

**客户端若也要在 221 上测**：另拷 `client_dist\LookSearch\` **整个文件夹**（含 `_internal`）到 `deploy\LookSearch\`，以及 `deploy\client_launcher_221_test.bat`、`deploy\check_client_deploy.bat`。

> **QtCore DLL 报错（「找不到指定的程序」）**  
> 1. **最常见**：只拷了 `LookSearch.exe`，未拷 `_internal` → 用 `check_client_deploy.bat` 检查。  
> 2. **221 是 Windows Server 2016**：PySide6/Qt6 **往往无法在此系统运行**（需 Win10 1809+ / Server 2019+）。221 上只跑 API；客户端请在 **Win10 办公电脑** 上测，或把 221 升级到 Server 2019。  
> 3. **包过旧**：缺少 `PySide6\plugins\platforms\qwindows.dll` → 在开发机用 **Python 3.10～3.11**（勿用 3.13）重跑 `prepare_offline_client.bat`，整包覆盖。  
> 4. 可尝试安装 [VC++ 2015-2022 x64 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe)。

**步骤：**

```bat
cd /d D:\Look_Search_APP
copy deploy\env.221_test.example backend\.env
notepad backend\.env
```

在 `.env` 里改：`GATEWAY_PASSWORD`、`DEV_DEFAULT_TENANT_ID`（用 SQL 查一家在运院区 id）。

网关库至少要有：`schema_link`（含 db_user/db_password）、`tenant_client_bind`（可暂不测 IP）、`app_user` 里该院区 `admin`（用 `gen_app_user_sql.py` 生成）。

```bat
deploy\start_production_offline.bat
```

浏览器：`http://127.0.0.1:8000/health` → `{"status":"ok",...}`

本机测客户端：双击 `client_launcher_221_test.bat`，用 `admin` + 你设的密码登录。

**注意：**

- 221 本机 IP 是 `127.0.0.1`，**不会**匹配 19 家医院办公 IP，所以必须设 `DEV_DEFAULT_TENANT_ID=某院 id`。
- 从**其它电脑**连 221 测时，用 `client_launcher.bat`（`192.168.100.221:8000`），且该电脑 IP 须在 `tenant_client_bind` 里。
- 联调 `.env` 里 `API_IP_WHITELIST_ENABLED=false`；**正式上线改回 `true`**。

---

### 1. 配置

```bat
copy deploy\env.production.example backend\.env
notepad backend\.env
```

必填：

- `JWT_SECRET`
- `GATEWAY_PASSWORD`
- `GATEWAY_HOST=127.0.0.1`、`MYSQL_HOST=127.0.0.1`（连本机 MySQL）
- `HIDDEN_COLUMNS=id,operator_name,operate_time,title`（运行批次：`title` 不在表格展示）
- `BATCH_FILTER_COLUMN=title`（可选，默认即可）

### 2. 网关库 SQL

按 [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) 在 Navicat/本机 MySQL 客户端执行（与 Python 包无关）。

### 3. 启动 API

**无黑窗口（推荐）：** 双击

```text
deploy\start_production_offline.vbs
```

启动后日志写入 **`backend\logs\api.log`**（请求、报错均在此）。

**需要实时看控制台排错：** 双击 `deploy\start_production_offline.bat`（会显示黑窗口）。

或在 cmd 中：

```bat
cd /d D:\Look_Search_APP\backend
..\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe
```

停止 API：双击 `deploy\stop_api.bat`。

保持后台运行，或后续用 NSSM 注册为 Windows 服务（指向 `LookSearchAPI.exe`，工作目录 `backend`）。

### 4. 验证

浏览器：`http://127.0.0.1:8000/health` → `{"status":"ok",...}`

---

## 四、在办公电脑上操作

1. 拷贝 **Win10**：`LookSearch` + `client_launcher.bat`；**Win7**：`LookSearch_Win7` + 对应 launcher  
2. 若 API 非 `192.168.100.221`，编辑 launcher 内 `LOOK_API_BASE`（会同步写 `api_base.txt`）  
3. 双击 launcher；用**该院固定 IP 的电脑**登录测试  

---

## 五、为什么不用 Docker

221 是 Windows 且无 Docker；本方案用 **PyInstaller 目录版 exe**，依赖已打进文件夹，与 Docker 效果类似（绿色部署），且 **客户端 IP 直连 API**，院区 IP 绑定不会出问题。

---

## 六、以后升级

| 变更 | 有网机器 | 内网 |
|------|----------|------|
| 只改 API | 重跑 `prepare_offline_server.bat` | 停服务 → 覆盖 `api_dist\LookSearchAPI` → 更新 `.env` 中 `HIDDEN_COLUMNS`（含 `title`）→ 再启 |
| 只改 Win10 客户端 | 重跑 `prepare_offline_client.bat` | 覆盖各电脑 `LookSearch` 文件夹 |
| 只改 Win7 客户端 | 重跑 `LookSearch_Win7\deploy\prepare_offline_client.bat` | 覆盖 Win7 电脑 `LookSearch_Win7` 文件夹 |
| 只改 `.env`/SQL | — | 221 上直接改 |

---

## 七、相关文档

| 文档 | 内容 |
|------|------|
| [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md) | 离线部署完整说明 |
| [DEPLOY.md](./DEPLOY.md) | 防火墙、验收清单 |
| [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) | 网关库 SQL |

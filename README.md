# 医智互通数据查询（Look_Search_APP）

医院数据查询 **Web 端** + 内网 API 服务（保留桌面客户端作备用）。技术栈：**Vite + TypeScript + Tabulator**、**FastAPI**、**MySQL（网关库 + 221 本机多库）**。

**东阳现场**：中心服务器 `192.168.100.221`，浏览器访问 **`http://192.168.100.221:8000`**（API 与 Web 同端口），在运医院 **19 家**。部署见 [docs/DEPLOY.md](docs/DEPLOY.md)。

> **推荐**：各院办公电脑安装 **Chrome**，直接打开中心地址，无需安装桌面客户端。

---

## 文档索引

| 文档 | 说明 |
|------|------|
| [docs/DEPLOY.md](docs/DEPLOY.md) | **现场部署**（端口、防火墙、.env、验收） |
| [docs/DEPLOY_221_WINDOWS.md](docs/DEPLOY_221_WINDOWS.md) | **221 Windows 无 Docker**：API exe + 客户端 exe |
| [docs/OFFLINE_DEPLOY.md](docs/OFFLINE_DEPLOY.md) | 内网离线打包详细说明 |
| [docs/DOCKER.md](docs/DOCKER.md) | **可选**：Docker 只跑 API（MySQL/客户端不用容器） |
| [docs/LOGIN.md](docs/LOGIN.md) | 登录逻辑：IP → 院区 → MySQL 库 |
| [docs/TECH.md](docs/TECH.md) | 前后端与数据库技术总览 |
| [docs/API.md](docs/API.md) | HTTP 接口 |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | 网关库初始化 SQL 步骤 |
| [docs/PY_FILES.md](docs/PY_FILES.md) | **每个 Python 文件的作用与内容说明** |

---

## 离线静态演示

**不需要** MySQL、**不需要** 后端：

### Web 演示（推荐）

1. 安装 [Node.js](https://nodejs.org/) 18+（仅开发/打包时需要）
2. 根目录双击 **`start_web_dev.bat`**，浏览器打开 `http://127.0.0.1:5173/?demo=1`
3. 用户名、密码任意非空即可

或已构建静态资源时：后端启动后访问 `http://127.0.0.1:8000/?demo=1`

### 桌面演示（备用）

1. `pip install -r requirements.txt`
2. 双击 **`start_demo.bat`** 或 `set LOOK_DEMO=1` 后 `python main.py`
3. 用户名、密码任意非空即可

---

## 目录结构

| 路径 | 说明 |
|------|------|
| `web/` | **Web 前端**（Vite + Tabulator，Chrome 为主） |
| `main.py` | 桌面入口（Win10+，PySide6，备用） |
| `LookSearch_Win7/` | **Win7 客户端**（PySide2 / Qt5，单独打包，见 [LookSearch_Win7/README.md](LookSearch_Win7/README.md)） |
| `look_app/` | 客户端逻辑（详见 [docs/PY_FILES.md](docs/PY_FILES.md)） |
| `ui/`、`resources/`、`images/` | 界面与样式 |
| `backend/app/` | FastAPI |
| `backend/sql/` | 网关库 DDL |
| `deploy/` | 生产 `.env` 示例、离线打包脚本、SQL |
| `东阳各单位IP地址.xlsx` | 19 家机构 IP（实施参考） |

---

## 表名、表头与中文展示

### 左侧表列表（英文表名 → 中文）

- 接口从 MySQL **`TABLE_COMMENT`（表备注）** 读取中文名。
- 客户端左侧树：**有备注显示中文**，无备注显示英文表名；悬停可看英文表名。
- 查询接口 `{table}` 仍使用**英文表名**。

在业务库中设置：

```sql
ALTER TABLE patient_info COMMENT '患者信息';
```

### 数据表表头（列名）

- 数据仍按**英文字段名**读写；表头优先显示 **`COLUMN_COMMENT`（列备注）**。
- 无备注时表头显示英文字段名。
- 列条件搜索可写 `姓名=张三` 或 `patient_name=张三`（有备注时两者均可）；白名单配置仍存**英文字段名**。

```sql
ALTER TABLE patient_info MODIFY COLUMN patient_name VARCHAR(64) COMMENT '姓名';
```

### 检索 / 复制白名单

- 配置在网关库 `table_searchable_columns`、`table_copy_whitelist`。
- 仅白名单列可参与全局/列模糊搜索；仅白名单列可复制（Ctrl+C）。
- **`title`（运行批次）** 为系统隐藏列，**不要**写入可检索白名单；客户端用下拉框精确筛选，默认最新批次。

---

## 运行批次（含 `title` 的业务表）

- 如 `t_mb_feedback`、`t_checkup_entry`：查询区显示 **「运行批次」** 下拉，数据表**不显示** `title` 列。
- 打开表时默认选中 **最新批次**；可改选「全部」或其它批次。
- 需 **API + 客户端** 均为新版本；221 上 `.env` 须含 `HIDDEN_COLUMNS=...,title`。
- 白名单 SQL 示例：`deploy/sql/dongyang_table_policies_t_mb_feedback_ckeckup.sql`。

## 列宽记忆

- 拖动列宽后写入本机 **QSettings**（`header_state / {库名} / {表名}`）。
- 最后一列不自动拉伸。

---

## 本地开发运行

### Web 端（推荐）

**依赖**：Node.js 18+（打包用）、Python 3.10+（后端）

```bash
# 首次
cd web
npm install

# 开发（前后端热重载）
# 根目录双击 start_web_dev.bat
# 或分别启动：
cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
cd web && npm run dev
# 浏览器 http://127.0.0.1:5173 ；演示加 ?demo=1
```

**生产构建**（221 上与 API 同端口发布）：

```bash
cd web
npm run build
# 生成 web/dist/；后端启动后自动挂载，访问 http://<221>:8000/
```

浏览器兼容：构建目标 **Chrome 80+**（现场以 Chrome 为准）；不支持 IE。

### 依赖（后端 + 桌面备用）

```bash
pip install -r backend/requirements.txt
pip install -r requirements.txt
```

### 后端

```bash
cd backend
copy .env.example .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

或根目录 `start_backend.bat`（需先 `conda activate` 你的环境）。

### 桌面客户端（备用）

```bash
set LOOK_API_BASE=http://127.0.0.1:8000
python main.py
```

连 221 时（办公电脑，需已部署离线客户端或本机有 Python 环境）：

```bash
set LOOK_API_BASE=http://192.168.100.221:8000
python main.py
```

内网正式分发请用 **PyInstaller exe**，见 [docs/OFFLINE_DEPLOY.md](docs/OFFLINE_DEPLOY.md)。  
**Windows 7** 办公电脑请用 [LookSearch_Win7/](LookSearch_Win7/README.md)（PySide2，输出 `LookSearch_Win7\` 文件夹）。  
**卫健局公卫科**（跨院只读）：IP 绑 `tenant_id=0`，见 [docs/LOGIN.md](docs/LOGIN.md) §8 与 `deploy/sql/bureau_setup.sql`。

---

## 功能对照

| 功能 | Web | 桌面客户端 | 服务端 |
|------|-----|------------|--------|
| 登录 / 院区 | `web/src/app/loginView.ts` | `login_dialog.py` | IP → `tenant_client_bind` |
| 表列表（含中文备注） | `web/src/app/mainApp.ts` | `main_controller.py` | `GET /meta/tables` |
| 运行批次 / 查询 / 分页 | `web/src/app/mainApp.ts` | `main_controller.py` | `GET batch_options` + `POST /data/.../query` |
| 列筛选 / 冻结列 / 缩放 | Tabulator `dataGrid.ts` | `data_table_pane.py` | 查询参数 |
| 列宽 / 隐藏列记忆 | `localStorage` | QSettings | — |
| 白名单配置 | 工具栏「设置/查看白名单」 | 菜单 | `GET/PUT .../policies` |
| 公卫科切换院区 | 顶栏院区下拉 | `cmbHospitalMain` | `POST /auth/switch-tenant` |
| 复制限制 | 白名单列 + 禁止非白名单复制 | `widgets.py` | 网关库白名单 |
| 审计 | — | — | `audit_log`（**不记 IP**） |

---

## 常见问题

- **连接被拒绝**：先启后端；确认 `LOOK_API_BASE` / **`api_base.txt`** 与可达 API 地址一致。  
- **403 不在白名单**：生产开启 `API_IP_WHITELIST_ENABLED` 后，须在 `tenant_client_bind` 中有本机 IP。  
- **bootstrap 失败**：检查 IP 绑定、`app_user`、`schema_link` 中 `db_user`/`db_password`。  
- **全局搜索报错**：该表未配置可检索列白名单。  
- **左侧表仍是英文**：给表加 `TABLE_COMMENT`。

---

## 许可与保密

勿将数据库口令、JWT 密钥提交版本库。演示数据不代表真实患者信息。

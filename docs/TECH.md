# 医智互通数据查询 — 技术文档

> 本文档汇总当前仓库中**已实现**的前端、后端、数据库设计，便于回顾整体架构与功能边界。  
> 接口细节见 [API.md](./API.md)；快速上手见根目录 [README.md](../README.md)。

---

## 1. 系统概览

### 1.1 产品定位

面向医院内网的**数据查询工具**：各院区办公电脑通过固定 IP 登录，自动识别所属院区，查询该院区 MySQL 业务库中的表数据。支持列级检索白名单、复制白名单、操作审计。

**推荐访问方式**：Chrome 浏览器打开中心 API 同端口 Web 页（`web/`）；桌面 PySide 客户端保留作备用。

### 1.2 技术栈

| 层级 | 技术 |
|------|------|
| **Web 前端（主）** | Vite、TypeScript、Tabulator 6（Chrome 80+） |
| 桌面客户端（备） | Python 3、PySide6（Qt）、requests |
| API 服务 | Python 3、FastAPI、uvicorn |
| 数据库 | MySQL（221 本机：`db_gateway` + 19 个院区业务库） |
| 传输 | 内网 **HTTP**，端口 **8000**（API + 静态 Web 同端口） |
| 认证 | JWT（HS256）+ 服务端内存 Session（TokenStore） |
| 密码 | bcrypt（passlib） |

### 1.3 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│  内网办公电脑（Win10）× N 台，固定 IP                          │
│  医智互通桌面客户端（PySide6 exe / python main.py）           │
│  环境变量 LOOK_API_BASE → http://<API服务器>:8000            │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP / JSON
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  API 服务器（FastAPI + uvicorn）                              │
│  · 按客户端 IP 解析 tenant_id（tenant_client_bind）          │
│  · JWT 鉴权 + 内存 Session 持有子库连接信息                    │
│  · 白名单策略、审计写入网关库                                  │
└──────────────┬─────────────────────────────┬────────────────┘
               │                             │
               ▼                             ▼
    ┌──────────────────────┐    ┌──────────────────────────┐
    │  网关库 db_gateway    │    │  院区业务库（独立 MySQL）   │
    │  schema_link         │    │  每院一个 MySQL 库         │
    │  app_user            │    │  schema_name = 库名        │
    │  tenant_client_bind  │    └──────────────────────────┘
    │  白名单 / audit_log  │
    └──────────────────────┘
```

### 1.4 目录结构

| 路径 | 说明 |
|------|------|
| `main.py` | 桌面程序入口 |
| `look_app/` | 客户端业务逻辑 |
| `ui/` | Qt Designer 界面文件（`.ui`） |
| `resources/style.qss` | 全局样式 |
| `images/` | 图标等资源 |
| `backend/app/` | FastAPI 应用 |
| `backend/sql/` | 网关库 DDL 与示例种子 |
| `backend/scripts/` | 运维脚本（密码哈希） |
| `docs/API.md` | HTTP 接口说明 |
| `docs/PY_FILES.md` | 各 Python 源文件职责说明 |
| `docs/TECH.md` | 本文档 |
| `docs/DEPLOY.md` | 现场部署（221、8000、验收） |
| `deploy/` | 生产配置与 SQL 脚本 |

---

## 2. 桌面客户端（前端）

### 2.1 入口与运行模式

**入口：** `main.py`

| 模式 | 触发方式 | API 实现 | 说明 |
|------|----------|----------|------|
| 正式模式 | 默认 | `ApiClient` | 连接真实 FastAPI |
| 离线演示 | `LOOK_DEMO=1` 或 `start_demo.bat` | `DemoApiClient` | 无需后端，内置假数据 |

**环境变量：**

| 变量 | 默认值 | 作用 |
|------|--------|------|
| `LOOK_API_BASE` | `http://127.0.0.1:8000` | API 根地址（登录页不展示，由启动脚本配置） |
| `LOOK_DEMO` | 未设置 | `1`/`true`/`yes`/`on` 启用离线演示 |

### 2.2 模块职责

| 模块 | 文件 | 职责 |
|------|------|------|
| 路径工具 | `look_app/paths.py` | 解析 `ui/`、`images/`、`resources/` 相对路径 |
| HTTP 客户端 | `look_app/api_client.py` | 封装全部 REST 调用、Token 管理 |
| 演示替身 | `look_app/demo_client.py` | 与 `ApiClient` 同接口，无网络 |
| 演示数据 | `look_app/demo_fixtures.py` | 4 张假表、检索/复制策略、内存分页查询 |
| 登录 | `look_app/login_dialog.py` | 登录对话框、bootstrap、调用 `open_profile()` |
| 主窗口 | `look_app/main_controller.py` | 表树、查询、分页、白名单编辑、图表、退出 |
| 表格模型 | `look_app/table_model.py` | `DictTableModel`（dict 行 → QTableView） |
| 复制限制 | `look_app/widgets.py` | `NoCopyTableView` |
| 图表 | `look_app/chart_dialog.py` | 静态示意柱状图（QtCharts 或 QPainter 回退） |
| 简易图表 | `look_app/simple_bar_chart.py` | 无 QtCharts 时的绘制回退 |

### 2.3 界面文件

| UI 文件 | 界面 | 主要控件 |
|---------|------|----------|
| `ui/login.ui` | 登录 | 院区下拉（bootstrap 填充、只读）、用户名/密码、状态标签 |
| `ui/main.ui` | 主窗口 | 左侧表树；右侧堆叠页：数据查询页 / 白名单设置页；查询区含全局模糊、列模糊、**运行批次**下拉；菜单、状态栏 |
| `ui/profile.ui` | 个人信息 | 机构、业务数据库名、用户名、角色（只读） |

样式：`resources/style.qss` 在启动时全局加载。

### 2.4 用户流程

```
启动 → 登录对话框
         ├─ GET bootstrap → 展示当前 IP 对应院区
         ├─ POST login → 获取 Token
         └─ 取消 → 退出程序

主窗口
  ├─ 刷新表列表 → GET meta/tables（含 TABLE_COMMENT 中文名）
  ├─ 选中表 → GET columns + policies + batch_options → 加载数据（默认最新运行批次）
  ├─ 全局模糊 / 列条件 / 运行批次 → POST query（分页 100/200/500/1000）
  ├─ 图表 → ChartDialog（当前为静态示意，未接后端 chart 接口）
  ├─ 个人中心 → GET me
  ├─ 管理员：白名单页 → PUT admin policies
  └─ 退出 → POST logout → 回到登录

关闭主窗口 / 退出登录 → 保存列宽到 QSettings
```

### 2.5 ApiClient 已实现的方法

| 方法 | 对应接口 |
|------|----------|
| `bootstrap()` | `GET /api/v1/auth/bootstrap` |
| `login(username, password)` | `POST /api/v1/auth/login` |
| `logout()` | `POST /api/v1/auth/logout` |
| `me()` | `GET /api/v1/auth/me` |
| `tables()` | `GET /api/v1/meta/tables` → `[{name, comment}, ...]` |
| `columns(table)` | `GET /api/v1/meta/tables/{table}/columns` |
| `table_policies(table)` | `GET /api/v1/meta/tables/{table}/policies` |
| `batch_options(table)` | `GET /api/v1/data/tables/{table}/batch_options` |
| `query(...)` | `POST /api/v1/data/tables/{table}/query`（含 `batch_filter`） |
| `admin_set_searchable(...)` | `PUT /api/v1/admin/tables/{table}/policies/searchable` |
| `admin_set_copyable(...)` | `PUT /api/v1/admin/tables/{table}/policies/copyable` |

> **注意：** 后端已有 `GET /api/v1/data/tables/{table}/chart/top_values`，客户端**尚未对接**，图表仍为演示静态数据。

### 2.6 核心特性

#### 左侧表树（英文表名 + 中文备注）

- `GET /meta/tables` 返回 `name`（英文表名）与 `comment`（`TABLE_COMMENT`）。
- 树节点展示：**有 comment 显示中文**，否则显示 `name`；`UserRole` 存英文表名供查询。
- 需在 MySQL 建表或 `ALTER TABLE ... COMMENT '中文'`。

#### 数据表表头（列名）

- API `GET /meta/tables/{table}/columns` 返回 `name` + `comment`（`COLUMN_COMMENT`）。
- 表头展示 **comment**，无 comment 则用 **name**；查询 JSON 键仍为英文字段名。
- 列条件搜索支持中文备注或英文字段名，提交前映射为 `name`。
- 白名单（网关库）仍配置 **英文字段名**。

#### 列宽记忆

- 用户拖动列宽后，约 **450ms 防抖** 写入 `QSettings`（组织 `LookSearchAPP`，应用 `HospitalQuery`）。
- 键：`header_state / {schema_name} / {table_name}`。
- 退出登录或关闭窗口时再次保存；换页/刷新后恢复，**最后一列不自动拉伸**。

#### 复制限制（`NoCopyTableView`）

- 默认所有列不可复制（Ctrl+C 无效）。
- 根据 `table_policies` 的 `copyable_columns` 开放指定列。
- 多选复制时，任一选中列不在白名单则整次复制被阻止。

#### 搜索

- **运行批次：** 表含 `title` 列时显示下拉；选项来自 `batch_options`；**默认选中最新批次**（API 降序第一项）；可选「全部」；对 `title` **精确匹配**，该列不在表格中展示（见系统隐藏列）。
- **全局模糊：** 对 `searchable_columns` 中各列 OR 模糊匹配（服务端构造 SQL）；**不含** `title`。
- **列条件：** 格式 `列名=关键词;列名2=关键词2`，仅白名单列有效。
- 未配置可检索列时，全局搜索会报错。

#### 系统隐藏列

- 配置项 `HIDDEN_COLUMNS`（默认 `id,operator_name,operate_time,title`）。
- 上述列不出现在列元数据、查询结果、白名单编辑器中；`title` 仅通过运行批次下拉筛选。
- 批次字段名可通过 `BATCH_FILTER_COLUMN` 覆盖（默认 `title`）。

#### 白名单管理（admin）

- 菜单「数据 → 设置各列白名单」进入编辑页。
- 勾选可检索 / 可复制列，保存后调用 admin 接口写网关库。
- 普通用户只读查看。

#### 离线演示数据

| 表名 | 约行数 |
|------|--------|
| `demo_患者信息` | 262 |
| `demo_就诊记录` | 187 |
| `demo_药品目录` | 94 |
| `demo_检验结果` | 121 |

---

## 3. API 服务（后端）

### 3.1 启动方式

**开发：**

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**生产（221）：**

```bash
deploy/start_production.bat
# 或 --host 0.0.0.0 --port 8000
```

- 健康检查：`GET /health`
- 开发可看 `/docs`；生产建议 `DISABLE_OPENAPI_DOCS=true`

### 3.2 配置（`backend/.env`）

复制 `backend/.env.example` 为 `.env`。主要项：

| 环境变量 | 说明 |
|----------|------|
| `JWT_SECRET` | JWT 签名密钥（生产必须改为长随机串） |
| `JWT_EXPIRE_MINUTES` | Token 有效期，默认 480 分钟 |
| `GATEWAY_HOST/PORT/USER/PASSWORD/DATABASE` | 网关库连接 |
| `MYSQL_HOST/PORT` | 221 本机多库：`127.0.0.1:3306`，连接各院 `schema_name` 库 |
| `API_IP_WHITELIST_ENABLED` | 生产 `true`：仅 `tenant_client_bind` 中 IP 可访问 API |
| `DISABLE_OPENAPI_DOCS` | 生产 `true`：关闭 `/docs` |
| `DEV_DEFAULT_TENANT_ID` | 开发用；**生产置 0** |
| `CLIENT_IP_TENANT_MAP_JSON` | 可选 JSON 覆盖 IP 绑定 |
| `HIDDEN_COLUMNS` | 不在前端展示的列，逗号分隔；默认含 `title` |
| `BATCH_FILTER_COLUMN` | 运行批次筛选字段，默认 `title` |

表名可在 Settings 中覆盖：`SCHEMA_LINK_TABLE`、`TENANT_BIND_TABLE` 等。

### 3.3 模块结构

```
backend/app/
├── main.py           # FastAPI 应用、CORS、路由挂载、TokenStore 初始化
├── settings.py       # pydantic-settings 读 .env
├── security.py       # JWT 签发/解码
├── token_store.py    # 内存 Session（jti → 子库连接 + 用户信息）
├── deps.py           # get_session、require_admin
├── gateway_db.py     # 网关库读写
├── mysql_util.py     # 院区子库查询（表列表、列、分页、直方图）
├── tenant_resolve.py # 客户端 IP → tenant_id
├── tenant_connect.py # schema_link → MySQL 连接参数
├── ip_allowlist.py   # API IP 白名单中间件
├── passwords.py      # bcrypt 校验
├── audit_log.py      # 审计写入（不记 IP；失败不阻断）
├── request_util.py   # get_client_ip
└── routers/
    ├── auth.py       # 登录、bootstrap、logout、me
    ├── meta.py       # 表/列/策略元数据
    ├── data.py       # 数据查询、chart 统计
    └── admin.py      # 白名单维护
```

### 3.4 接口一览

| 方法 | 路径 | 鉴权 | 说明 |
|------|------|------|------|
| `GET` | `/health` | 无 | 健康检查 |
| `GET` | `/api/v1/auth/bootstrap` | 无 | IP 解析院区，供登录页展示 |
| `POST` | `/api/v1/auth/login` | 无 | 登录，签发 JWT + Session |
| `POST` | `/api/v1/auth/logout` | Bearer | 注销，撤销 Session |
| `GET` | `/api/v1/auth/me` | Bearer + Session | 当前用户信息 |
| `GET` | `/api/v1/meta/tables` | Bearer + Session | 表列表（name + TABLE_COMMENT） |
| `GET` | `/api/v1/meta/tables/{table}/columns` | Bearer + Session | 列信息 |
| `GET` | `/api/v1/meta/tables/{table}/policies` | Bearer + Session | 检索/复制白名单 |
| `POST` | `/api/v1/data/tables/{table}/query` | Bearer + Session | 分页查询（含 `batch_filter`） |
| `GET` | `/api/v1/data/tables/{table}/batch_options` | Bearer + Session | 运行批次下拉选项 |
| `GET` | `/api/v1/data/tables/{table}/chart/top_values` | Bearer + Session | 列值 Top-N 统计 |
| `PUT` | `/api/v1/admin/tables/{table}/policies/searchable` | admin | 更新可检索列 |
| `PUT` | `/api/v1/admin/tables/{table}/policies/copyable` | admin | 更新可复制列 |

### 3.5 认证与会话模型

1. **登录前：** 服务端根据 `get_client_ip(request)` 查 `tenant_client_bind`（或 dev 映射），**不信任**客户端提交的院区。
2. **登录：** 在网关库 `app_user` 校验 bcrypt 密码；用 `schema_link` 取子库连接；`ping` 子库成功后签发 JWT。
3. **JWT 载荷：** `jti`、`sub`、`tenant_id`、`user_id`、`role`、`schema` 等。
4. **TokenStore：** `jti` → `SessionPayload`（含子库 host/port/user/password/schema）。后续查询不再每次读 `schema_link`。
5. **鉴权：** `Authorization: Bearer <token>` → 解码 JWT → 查 TokenStore；不存在或过期返回 401。
6. **限制：** TokenStore 为**单机内存**；多实例部署需改为 Redis 等共享存储。

### 3.6 数据查询逻辑

**请求体（`POST .../query`）：**

```json
{
  "page": 1,
  "page_size": 100,
  "global_search": "关键词或 null",
  "column_search": { "列名": "关键词" },
  "batch_filter": "批次 title 精确值或 null"
}
```

**规则：**

- `page_size` 上限由 `MAX_PAGE_SIZE` 控制（默认 1000）。
- 全局/列模糊 **仅在** 网关库 `table_searchable_columns` 配置的列上构造 `LIKE`（**不含** `HIDDEN_COLUMNS` 中的列，如 `title`）。
- `batch_filter` 非空时对 `BATCH_FILTER_COLUMN`（默认 `title`）做 **等值** 过滤。
- 表名、列名经标识符校验，防 SQL 注入。
- 查询成功后写 `audit_log`（action=`data_query`）。

### 3.7 审计

`audit_log` 记录（网关库）：

| action | 触发场景 |
|--------|----------|
| `login_success` / `login_fail` | 登录 |
| `logout` | 登出 |
| `data_query` | 数据查询 |
| `policy_searchable_update` / `policy_copyable_update` | 管理员改白名单 |

审计写入异常时**静默忽略**，不阻断业务。

### 3.8 依赖

`backend/requirements.txt`：fastapi、uvicorn、pymysql、python-jose、**bcrypt**、pydantic-settings 等。

`backend/app/passwords.py`：使用 **bcrypt** 库校验（非 passlib）。  
`backend/scripts/gen_app_user_sql.py`、`hash_password.py`：生成 `app_user.password_hash`。

---

## 4. 数据库

### 4.1 两库模型

| 类型 | 库名示例 | 作用 |
|------|----------|------|
| **网关库** | `db_gateway` | 用户、院区路由、IP 绑定、白名单、审计 |
| **院区业务库** | 221 上多个 **MySQL 库** | 如 `nanma`、`wunning`；每院独立 `db_user` |

多院区共用一套 API：每个 `tenant_id` 在 `schema_link` 一条记录；**方案 B**：同机多库，`MYSQL_HOST/PORT` 来自 `.env`，`schema_name` 为库名。

### 4.2 网关库表结构

定义见 `backend/sql/gateway_schema.sql`。

#### `schema_link` — 院区与子库连接

| 字段 | 说明 |
|------|------|
| `tenant_id` | 主键，院区 ID |
| `tenant_code` | 院区编码 |
| `hospital_name` | 全称（登录/bootstrap 展示） |
| `hospital_short_name` | 简称 |
| `schema_name` | **MySQL 库名**（非 Oracle 式 schema） |
| `db_user` / `db_password` | 该院区已在 MySQL 中创建的库用户 |

#### `app_user` — 业务登录账号

| 字段 | 说明 |
|------|------|
| `tenant_id` + `username` | 唯一 |
| `password_hash` | bcrypt |
| `role` | `user` 或 `admin` |
| `is_active` | 是否启用 |

#### `tenant_client_bind` — 客户端 IP → 院区

| 字段 | 说明 |
|------|------|
| `tenant_id` | 院区 |
| `bind_ip` | 客户端 IP，**全局唯一** |

东阳现场 IP 清单见项目根目录 `东阳各单位IP地址.xlsx`（19 家机构，一单位一 IP，`10.179.x.x` 网段）。

#### `table_searchable_columns` — 可检索列白名单

主键：`(tenant_id, table_name, column_name)`

#### `table_copy_whitelist` — 可复制列白名单

主键：`(tenant_id, table_name, column_name)`

#### `audit_log` — 操作审计

含 `tenant_id`、`user_id`、`username`、`action`、`resource`、`detail_json`（**不记录 IP**）。

### 4.3 院区业务库

- 无固定 DDL 在仓库中；结构因院而异。
- **表列表**：`information_schema.TABLES`（含 `TABLE_COMMENT`）。
- **列列表**：`information_schema.COLUMNS`。
- 查询仍用英文表名、英文字段名。

### 4.4 初始化与种子数据

| 文件 | 用途 |
|------|------|
| `backend/sql/gateway_schema.sql` | 网关库建表 |
| `backend/sql/seed_minimal_example.sql` | 最小示例（1 条 IP 绑定 + 1 个用户占位） |

生产需额外准备：

- 19 条 `schema_link`（各院区 MySQL 连接）
- 19 条 `tenant_client_bind`（来自 IP 表）
- 各院区 `app_user` 种子账号
- 各表 `table_searchable_columns` / `table_copy_whitelist` 初始策略

---

## 5. 安全设计摘要

| 项 | 实现 |
|----|------|
| 院区隔离 | IP 绑定 tenant，Session 只连对应子库 |
| 子库密码 | 仅存网关库与 TokenStore，不下发客户端 |
| 检索/复制 | 网关库白名单，服务端强制校验 |
| 密码存储 | bcrypt |
| 传输 | 内网 HTTP `:8000`（客户确认不做 HTTPS） |
| API IP 白名单 | `ip_allowlist.py` + 防火墙 |
| 审计 | `audit_log` **不保存 client_ip** |
| 生产 `/docs` | `DISABLE_OPENAPI_DOCS=true` |

---

## 6. 已实现 vs 待落地（生产）

| 能力 | 状态 |
|------|------|
| 登录 / 院区 IP 绑定 / 多 tenant | ✅ 已实现 |
| 表查询 / 分页 / 模糊搜索 | ✅ 已实现 |
| 列复制限制 / 白名单管理 | ✅ 已实现 |
| 审计日志 | ✅ 已实现 |
| 离线 UI 演示 | ✅ 已实现 |
| 列宽本机记忆 | ✅ 已实现 |
| 运行批次（title 下拉，默认最新） | ✅ 已实现 |
| 公卫科跨院切换（bureau） | ✅ 已实现 |
| Win7 客户端（PySide2） | ✅ 已实现（`LookSearch_Win7/`） |
| 后端 chart 统计接口 | ✅ 后端有，客户端未接 |
| API / 客户端 exe 离线打包 | ✅ 已实现（PyInstaller） |
| Windows 服务 / 开机自启 | ❌ 未实现（可用 NSSM 手动注册） |
| API IP 白名单中间件 | ✅ 已实现 |
| 表中文备注（TABLE_COMMENT） | ✅ 已实现 |
| 列备注中文表头（COLUMN_COMMENT） | ✅ 已实现 |
| 部署文档 | ✅ 已提供 |

---

## 7. 相关文档索引

| 文档 | 内容 |
|------|------|
| [DEPLOY.md](./DEPLOY.md) | 221 现场部署与验收 |
| [LOGIN.md](./LOGIN.md) | 登录与院区隔离 |
| [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) | 网关库 SQL |
| [API.md](./API.md) | HTTP 接口 |
| [PY_FILES.md](./PY_FILES.md) | Python 源文件逐文件说明 |
| [README.md](../README.md) | 快速上手 |

---

## 8. 修订记录

| 日期 | 说明 |
|------|------|
| 2026-05-19 | 初版 |
| 2026-05-20 | 东阳落地：HTTP:8000、221 多库、TABLE_COMMENT、audit 无 IP、IP 白名单 |
| 2026-05-27 | 运行批次（title 隐藏 + 下拉筛选，默认最新）；Win7 客户端；bcrypt 直连校验；api_base.txt |

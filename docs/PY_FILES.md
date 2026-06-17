# Python 源文件说明

本文档说明项目中**每一个 `.py` 文件**的职责与主要内容，便于阅读与维护。共 **35** 个文件，按目录分组。

**约定（贯穿全文）**

| 展示 | 数据来源 | 查询 / 白名单 |
|------|----------|----------------|
| 表树、表头中文 | `TABLE_COMMENT` / `COLUMN_COMMENT` | — |
| API、SQL、网关库 | 英文表名、英文字段名 | `schema_link`、`table_*_columns` |

---

## 总览

```mermaid
flowchart TB
  subgraph client [桌面客户端]
    main_py[main.py]
    login[login_dialog.py]
    mc[main_controller.py]
    api[api_client.py]
    main_py --> login --> mc
    mc --> api
  end
  subgraph server [FastAPI 后端]
    app_main[app/main.py]
    auth_r[routers/auth.py]
    meta_r[routers/meta.py]
    data_r[routers/data.py]
    admin_r[routers/admin.py]
    app_main --> auth_r & meta_r & data_r & admin_r
    gw[gateway_db.py]
    mysql[mysql_util.py]
    auth_r --> gw & mysql
    meta_r --> gw & mysql
    data_r --> gw & mysql
  end
  api -->|HTTP Bearer| app_main
  gw -->|db_gateway| MySQLGW[(网关库)]
  mysql -->|各院 schema| MySQLHosp[(业务库)]
```

| 目录 | 文件数 | 作用 |
|------|--------|------|
| 根目录 `main.py` | 1 | 桌面程序入口 |
| `look_app/` | 14 | PySide6 客户端 UI 与逻辑 |
| `backend/app/` | 16 | FastAPI 服务核心 |
| `backend/app/routers/` | 5（含 `__init__`） | HTTP 路由 |
| `backend/scripts/` | 1 | 运维小工具 |

---

## 根目录

### `main.py`

| 项 | 说明 |
|----|------|
| **作用** | 桌面应用唯一入口：启动 Qt、加载 QSS、登录 → 主窗口循环。 |
| **环境变量** | `LOOK_API_BASE`：API 地址；`LOOK_DEMO=1`：离线演示。 |
| **API 地址解析** | `paths.resolve_api_base()`：`LOOK_API_BASE` → 同级 `api_base.txt` → 默认 `127.0.0.1:8000`。 |
| **主要内容** | `_make_api()` 选择 `ApiClient` 或 `DemoApiClient`；`_load_qss()` 读 `resources/style.qss`；`show_login()` / `open_main()` / `on_logged_out()` 控制登录与登出后再登录。 |
| **依赖** | `look_app.login_dialog`、`main_controller`、`api_client`、`demo_client`、`paths`。 |

---

## `look_app/` — 桌面客户端

### `look_app/__init__.py`

包标识，一行说明：医智互通桌面客户端逻辑包。

---

### `look_app/paths.py`

| 项 | 说明 |
|----|------|
| **作用** | 解析项目根目录，提供 `ui/`、`images/`、`resources/` 下文件的绝对路径。 |
| **符号** | `ROOT`；`resolve_api_base()`；`ui_path()`、`image_path()`、`qss_path()`、`login_icon()` 等。 |

---

### `look_app/api_client.py`

| 项 | 说明 |
|----|------|
| **作用** | 生产环境 HTTP 客户端，封装全部后端 API。 |
| **类** | `ApiError`：带 `status` 的异常；`ApiClient`：`requests.Session` + Bearer Token。 |
| **主要方法** | `bootstrap()`、`login()` / `logout()` / `me()`、`switch_tenant()`；`tables()`、`columns()`、`table_policies()`、`batch_options()`；`query(..., batch_filter=)`；`admin_set_searchable()`、`admin_set_copyable()`。 |
| **状态字段** | `token`、`last_hospital_*`、`last_schema_name` 等，供 UI 显示。 |
| **注意** | `column_search` 提交前键必须为**英文字段名**（主界面会做中文备注映射）。 |

---

### `look_app/demo_client.py`

| 项 | 说明 |
|----|------|
| **作用** | 与 `ApiClient` **方法签名一致**的替身，不发起网络请求。 |
| **类** | `DemoApiClient`，`is_demo_mode = True`。 |
| **行为** | 登录任意非空账号；数据来自 `demo_fixtures`；白名单修改仅内存生效。 |
| **使用** | `LOOK_DEMO=1` 或 `start_demo.bat`。 |

---

### `look_app/demo_fixtures.py`

| 项 | 说明 |
|----|------|
| **作用** | 演示用内存假数据（4 张表：患者、就诊、药品、检验）。 |
| **数据结构** | 模块级 `_SCHEMA`：每表含 `columns_meta`、`searchable`、`copyable`、`rows`。 |
| **导出函数** | `demo_table_meta()`、`demo_columns()`、`demo_policies()`、`demo_batch_options()`、`demo_query()`；`demo_admin_set_searchable()` / `demo_admin_set_copyable()`。 |
| **注意** | 演示表名/列名为**中文键**（与生产「英文键 + COMMENT 表头」不同），仅用于 UI 演示。 |

---

### `look_app/login_dialog.py`

| 项 | 说明 |
|----|------|
| **作用** | 登录对话框：院区绑定展示、用户名密码、调用 API 登录。 |
| **类** | `LoginDialog(QDialog)`：加载 `ui/login.ui`，设置图标与标题字体。 |
| **流程** | `_apply_bootstrap()` → `GET /auth/bootstrap` 根据 IP 锁定院区；`_do_login()` → `POST /auth/login`。 |
| **函数** | `open_profile()`：加载 `ui/profile.ui`，显示 `me()` 返回的院区/库/用户/角色。 |

---

### `look_app/main_controller.py`

| 项 | 说明 |
|----|------|
| **作用** | 主窗口业务中枢（最大客户端文件）。 |
| **类** | `MainController(QObject)`：加载 `ui/main.ui`，管理表树、查询区、分页、白名单页。 |
| **辅助函数** | `_table_tree_label` / `_column_header_label`：中文备注优先；`_parse_column_search`：解析 `姓名=张三;…`；`_resolve_column_search`：中文列名 → 英文字段名。 |
| **主要职责** | `refresh_tables()` 左侧表树；`_load_batch_options()` 运行批次下拉（默认最新）；`_load_page()` 分页查询与表头；`_load_whitelist_editor()` / `_save_whitelist()` 白名单；`NoCopyTableView` 复制策略；`QSettings` 列宽记忆。 |
| **信号** | `logout_requested`：通知 `main.py` 回到登录。 |

---

### `look_app/table_model.py`

| 项 | 说明 |
|----|------|
| **作用** | `QAbstractTableModel`，把 `list[dict]` 绑到 `QTableView`。 |
| **类** | `DictTableModel` |
| **字段** | `_columns`：JSON 键（英文列名）；`_header_labels`：表头显示（`COLUMN_COMMENT` 或列名）。 |
| **方法** | `set_data()`、`data()`、`headerData()`。 |

---

### `look_app/widgets.py`

| 项 | 说明 |
|----|------|
| **作用** | 自定义表格控件，落实「仅白名单列可复制」。 |
| **类** | `NoCopyTableView(QTableView)`：`set_copyable_columns(col_indices)`；拦截 Ctrl+C，选中列须全部在允许集合内。 |

---

### `look_app/chart_dialog.py`

| 项 | 说明 |
|----|------|
| **作用** | 「图表示意」对话框（菜单入口，静态演示数据）。 |
| **类** | `ChartDialog`：优先 `PySide6.QtCharts`，否则回退 `SimpleStaticBarChart`。 |
| **注意** | 与后端 `GET /data/.../chart/top_values` 无联动，仅为界面占位。 |

---

### `look_app/simple_bar_chart.py`

| 项 | 说明 |
|----|------|
| **作用** | 无 QtCharts 时用 `QPainter` 画简易柱状图。 |
| **类** | `SimpleStaticBarChart(QWidget)`：`paintEvent` 绘制柱体与标签。 |

---

## `backend/app/` — 服务核心

### `backend/app/__init__.py`

包标识（Hospital data API package）。

---

### `backend/app/main.py`

| 项 | 说明 |
|----|------|
| **作用** | FastAPI 应用入口（`uvicorn app.main:app`）。 |
| **内容** | 创建 `app`；CORS；注册 `ClientIpAllowlistMiddleware`；挂载 `auth` / `meta` / `data` / `admin` 路由；`startup` 初始化 `TokenStore` 与 IP 白名单；`GET /health`。 |
| **配置** | `settings.disable_openapi_docs` 可关闭 `/docs`。 |

---

### `backend/app/settings.py`

| 项 | 说明 |
|----|------|
| **作用** | 从 `backend/.env` 读取全部配置（Pydantic `BaseSettings`）。 |
| **类** | `Settings`：JWT、MySQL、网关库、`HIDDEN_COLUMNS`、`BATCH_FILTER_COLUMN`、分页上限、IP 白名单等。 |
| **函数** | `hidden_column_set()`、`batch_filter_column_name()`。 |
| **实例** | 模块级 `settings`。 |

---

### `backend/app/request_util.py`

| 项 | 说明 |
|----|------|
| **作用** | 从 HTTP 请求解析客户端 IP。 |
| **函数** | `get_client_ip(request)`：优先 `X-Forwarded-For` 首段，否则 `request.client.host`。 |

---

### `backend/app/security.py`

| 项 | 说明 |
|----|------|
| **作用** | JWT 签发与解析。 |
| **函数** | `create_access_token()`：写入 `sub`、`schema`、`jti`、`tenant_id`、`user_id`、`role`、`exp`；`decode_token()`；`get_jti_from_payload()`。 |
| **注意** | 真实会话在服务端 `TokenStore`，JWT 只携带 `jti` 引用。 |

---

### `backend/app/token_store.py`

| 项 | 说明 |
|----|------|
| **作用** | 内存会话存储（登录后 MySQL 连接信息与用户信息）。 |
| **类** | `SessionPayload`：`mysql_host/port`、`schema`、`db_user`、`db_password`、`tenant_id`、`user_id`、`username`、`role` 等；`TokenStore`：`issue` / `get` / `revoke`，带 TTL 与线程锁。 |
| **函数** | `get_store()`：取全局 `store`（`main.py` startup 赋值）。 |

---

### `backend/app/passwords.py`

| 项 | 说明 |
|----|------|
| **作用** | 密码校验。 |
| **函数** | `verify_password(plain, password_hash)`：直接使用 **bcrypt** 库（非 passlib）。 |

---

### `backend/app/deps.py`

| 项 | 说明 |
|----|------|
| **作用** | FastAPI 依赖注入：鉴权。 |
| **函数** | `get_session()`：Bearer → 解码 JWT → `TokenStore.get(jti)`；`require_admin()`：角色须为 `admin`。 |

---

### `backend/app/gateway_db.py`

| 项 | 说明 |
|----|------|
| **作用** | 访问中心 **网关库** `db_gateway`（与业务库分离）。 |
| **连接** | `gateway_connection()` 上下文管理器。 |
| **函数** | `resolve_tenant_id_by_ip()`、`list_client_bind_ips()`；`fetch_tenant_row()`（`schema_link`）；`fetch_app_user()`；`list_policy_columns_for_table()` / `replace_policy_columns_for_table()`（检索/复制白名单）。 |

---

### `backend/app/tenant_resolve.py`

| 项 | 说明 |
|----|------|
| **作用** | 根据客户端 IP 解析 `tenant_id`（登录与 bootstrap 用）。 |
| **函数** | `resolve_tenant_id_for_client()`：顺序为开发默认 tenant（本机）→ `.env` JSON 映射 → `tenant_client_bind` 表。 |

---

### `backend/app/tenant_connect.py`

| 项 | 说明 |
|----|------|
| **作用** | 把 `schema_link` 一行转为 MySQL 连接五元组。 |
| **函数** | `mysql_params_from_tenant_row()` → `(host, port, database, user, password)`；221 现场 host/port 通常来自 `.env`，库名为 `schema_name`，账号为该院 `db_user` / `db_password`。 |

---

### `backend/app/ip_allowlist.py`

| 项 | 说明 |
|----|------|
| **作用** | 生产 API 层 IP 白名单中间件。 |
| **函数** | `reload_allowed_ips()`：从 `tenant_client_bind` 加载；`is_allowed()`。 |
| **类** | `ClientIpAllowlistMiddleware`：`api_ip_whitelist_enabled` 为真时，非白名单 IP 返回 403（`/health`、本机可配置放行）。 |

---

### `backend/app/audit_log.py`

| 项 | 说明 |
|----|------|
| **作用** | 向网关库 `audit_log` 写操作记录。 |
| **函数** | `write_audit()`：字段含 `tenant_id`、`user_id`、`username`、`action`、`resource`、`detail_json`；**不记录 client_ip**；失败静默，不阻断业务。 |

---

### `backend/app/mysql_util.py`

| 项 | 说明 |
|----|------|
| **作用** | 访问**当前会话所属院区业务库**（PyMySQL）。 |
| **安全** | `assert_safe_identifier`、`validate_mysql_database_name`、`quote_ident`；`connection()` 上下文。 |
| **元数据** | `list_table_meta()`、`list_columns()`（过滤 `HIDDEN_COLUMNS`）、`list_tables()`；`table_has_column()`、`list_batch_options()`。 |
| **查询** | `query_table()`：分页、`global_search` / `column_search`（LIKE）+ 可选 `batch_filter`（等值）；`strip_hidden_fields()`；`column_histogram()`。 |
| **会话** | `ping_session()`：登录时探测库是否可连。 |

---

## `backend/app/routers/` — HTTP 路由

### `backend/app/routers/__init__.py`

包标识（API routers）。

---

### `backend/app/routers/auth.py`

| 前缀 | `/api/v1/auth` |
|------|----------------|
| **作用** | 登录、登出、院区 bootstrap、当前用户。 |

| 路由 | 说明 |
|------|------|
| `GET /bootstrap` | IP → tenant → 返回院区信息（未绑定则 `ok: false`） |
| `POST /login` | 校验 `app_user`、组装 `SessionPayload`、`ping` 业务库、签发 JWT |
| `POST /logout` | 撤销 `jti`、写审计 |
| `GET /me` | 需 Bearer，返回院区与用户信息 |

**依赖**：`gateway_db`、`tenant_resolve`、`tenant_connect`、`mysql_util`、`passwords`、`audit_log`、`token_store`、`security`。

---

### `backend/app/routers/meta.py`

| 前缀 | `/api/v1/meta` |
|------|----------------|
| **作用** | 表/列元数据与白名单查询（读）。 |

| 路由 | 说明 |
|------|------|
| `GET /tables` | `{ name, comment }` 列表 |
| `GET /tables/{table}/columns` | 列定义含 `comment` |
| `GET /tables/{table}/policies` | `searchable_columns`、`copyable_columns`、`is_admin` |

---

### `backend/app/routers/data.py`

| 前缀 | `/api/v1/data` |
|------|----------------|
| **作用** | 业务数据查询与简单统计。 |

| 路由 | 说明 |
|------|------|
| `POST /tables/{table}/query` | 分页查询；`batch_filter`；强制检索白名单；写 `data_query` 审计 |
| `GET /tables/{table}/batch_options` | 运行批次下拉（`title` 去重降序） |
| `GET /tables/{table}/chart/top_values` | 指定列频次 TOP N（`column_histogram`） |

**辅助**：`_json_safe` / `_json_safe_row` 处理 `Decimal`、`datetime`、`bytes`。

---

### `backend/app/routers/admin.py`

| 前缀 | `/api/v1/admin` |
|------|-----------------|
| **作用** | 管理员维护白名单（写网关库）。 |

| 路由 | 说明 |
|------|------|
| `PUT /tables/{table}/policies/searchable` | 替换可检索列（英文字段名） |
| `PUT /tables/{table}/policies/copyable` | 替换可复制列 |

**依赖**：`require_admin`；保存前 `_validate_columns_exist` 对照业务库真实列。

---

## `backend/scripts/` — 脚本

### `backend/scripts/hash_password.py`

| 项 | 说明 |
|----|------|
| **作用** | 命令行生成 `app_user.password_hash`（bcrypt）。 |
| **用法** | `python hash_password.py <明文密码>`，输出哈希写入 SQL。 |
| **依赖** | bcrypt（与 `passwords.py` 同算法）。 |

---

## 调用关系速查

| 用户操作 | 客户端 | 后端入口 | 核心模块 |
|----------|--------|----------|----------|
| 打开程序 | `main.py` | — | — |
| 识别院区 | `login_dialog` | `auth.bootstrap` | `tenant_resolve` → `gateway_db` |
| 登录 | `login_dialog` | `auth.login` | `gateway_db` + `mysql_util.ping_session` + `token_store` |
| 表列表 | `main_controller` | `meta.tables` | `mysql_util.list_table_meta` |
| 查数据 | `main_controller` | `data.query` + `batch_options` | 白名单 + `query_table` + `batch_filter` |
| 改白名单 | `main_controller` | `admin.put_*` | `gateway_db.replace_policy_*` |
| 复制单元格 | `widgets.NoCopyTableView` | `meta.policies` | 网关 `table_copy_whitelist` |

---

## 与 UI / SQL 的对应

| Python | 非代码资源 |
|--------|------------|
| `look_app/*.py` + `main.py` | `ui/*.ui`、`resources/style.qss`、`images/` |
| `backend/app/gateway_db.py` | `backend/sql/gateway_schema.sql`、`deploy/sql/dongyang_gateway_init.sql` |
| `backend/app/settings.py` | `backend/.env`、`deploy/env.production.example` |

更细的接口字段见 [API.md](API.md)，部署见 [DEPLOY.md](DEPLOY.md)，登录与隔离见 [LOGIN.md](LOGIN.md)。

# 医智互通数据查询 API（v0.2）

**生产基址**：`http://192.168.100.221:8000`（内网 HTTP，端口 **8000**，不使用 HTTPS）。

开发基址：`http://127.0.0.1:8000`。业务请求需携带：

```http
Authorization: Bearer <access_token>
```

## 认证与安全模型

| 项目 | 说明 |
|------|------|
| 业务用户 | 账号在网关库 `app_user` 中维护，密码为 **bcrypt** 哈希。 |
| 院区子库账号 | **仅服务端**从 `schema_link` 读取（`schema_name`=MySQL 库名，`db_user`/`db_password` 为该院 MySQL 用户），客户端不可见。 |
| 院区锁定 | 登录时服务端根据 **客户端 IP** 解析 `tenant_id`（`tenant_client_bind` 或环境变量 `CLIENT_IP_TENANT_MAP_JSON` / 开发项 `DEV_DEFAULT_TENANT_ID`），**不信任**客户端提交的院区。 |
| 会话 | JWT 仅携带标识；服务端内存 `TokenStore` 绑定子库连接信息与用户信息。单机部署可接受；多实例需改为 Redis 等。 |

---

## `GET /api/v1/auth/bootstrap`

无需登录。根据 **客户端 IP** 识别单位（医院或卫健局公卫科），供登录页展示；**不在登录页选择医院**。

| `bind_type` | 含义 |
|-------------|------|
| `hospital` | 本院办公电脑；`tenant` 为单家医院 |
| `bureau` | 卫健局公卫科；`bind_label` 为局级单位名，`tenants` 为全部在运医院列表（主界面切换） |

**响应示例（医院）**

```json
{
  "ok": true,
  "client_ip": "192.168.100.10",
  "bind_type": "hospital",
  "bind_label": "南马 — 东阳市南马镇中心卫生院",
  "tenant": {
    "tenant_id": 1,
    "tenant_code": "6018620700",
    "hospital_name": "东阳市南马镇中心卫生院",
    "hospital_short_name": "南马",
    "schema_name": "nanma"
  },
  "tenants": null,
  "message": null
}
```

**响应示例（公卫科，`tenant_client_bind.tenant_id=0`）**

```json
{
  "ok": true,
  "client_ip": "10.179.x.x",
  "bind_type": "bureau",
  "bind_label": "东阳市卫生健康局 · 公卫科",
  "tenant": null,
  "tenants": [ { "tenant_id": 1, "hospital_short_name": "南马", "...": "..." } ],
  "message": null
}
```

**失败**：`ok: false`，`message` 为原因说明。

字段 `schema_name` 表示该院区 **MySQL 库名**（如 `nanma`），不是单独的 schema 层概念。

---

## `POST /api/v1/auth/login`

**请求体**

```json
{ "username": "zhangsan", "password": "******" }
```

院区由服务端根据 IP 解析；请求中**不要**也不要传递子库密码。

**响应 200**

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in_minutes": 480,
  "tenant_id": 1,
  "schema_name": "nanma",
  "hospital_name": "东阳市南马镇中心卫生院",
  "hospital_short_name": "南马",
  "username": "zhangsan",
  "role": "user",
  "is_bureau": false
}
```

公卫科账号（`role=bureau`）登录后 `is_bureau: true`，默认连接列表中第一家医院；切换见 `switch-tenant`。

---

## `POST /api/v1/auth/switch-tenant`

**仅 `role=bureau`**。切换当前会话查询的院区（重连对应 MySQL 库）。

**请求体**：`{ "tenant_id": 10 }`

**响应 200**：`tenant_id`、`schema_name`、`hospital_name`、`hospital_short_name`。

---

## `POST /api/v1/auth/logout`、`GET /api/v1/auth/me`

行为同前；`me` 增加 `is_bureau`；返回当前选中医院的 `hospital_name`、`schema_name` 等。

---

## 元数据

### `GET /api/v1/meta/tables`

返回当前院区业务库中的表列表（来自 `information_schema.TABLES`）。

```json
{
  "tables": [
    { "name": "patient_info", "comment": "患者信息" },
    { "name": "visit_record", "comment": "就诊记录" }
  ]
}
```

| 字段 | 说明 |
|------|------|
| `name` | 英文表名，查询接口 `{table}` 须使用此值 |
| `comment` | MySQL 建表时的 `TABLE_COMMENT`（表备注），客户端左侧树优先显示中文 |

若 `comment` 为空，客户端回退显示 `name`。请在库中为表设置备注，例如：

```sql
ALTER TABLE patient_info COMMENT '患者信息';
```

### `GET /api/v1/meta/tables/{table}/columns`

```json
{
  "columns": [
    {
      "name": "patient_name",
      "data_type": "varchar",
      "nullable": "YES",
      "column_key": "",
      "comment": "姓名"
    }
  ]
}
```

| 字段 | 说明 |
|------|------|
| `name` | 英文字段名（查询、白名单存库用） |
| `comment` | `COLUMN_COMMENT`（列备注），客户端表头优先显示 |

列备注示例：

```sql
ALTER TABLE patient_info MODIFY COLUMN patient_name VARCHAR(64) COMMENT '姓名';
```

### `GET /api/v1/meta/tables/{table}/policies`

返回当前表在网关库中配置的**可检索列**、**可复制列**白名单，以及当前用户是否管理员：

```json
{
  "searchable_columns": ["name", "id_card"],
  "copyable_columns": ["name"],
  "is_admin": false
}
```

**查询规则**：全局模糊与列模糊 **仅在 `searchable_columns` 中列** 上构造 SQL；未配置可检索列时，全局模糊将报错；列条件若含非白名单列也会报错。

**系统隐藏列**（`.env` 的 `HIDDEN_COLUMNS`，默认含 `id,operator_name,operate_time,title`）：不在 `columns` 接口返回、不在查询结果 JSON 中、不可加入白名单。其中 **`title` 用于「运行批次」下拉精确筛选**，不参与全局/列模糊。

---

## 数据查询

### `GET /api/v1/data/tables/{table}/batch_options`

表含 `title` 列（或 `BATCH_FILTER_COLUMN` 配置的字段）时，供客户端「运行批次」下拉使用。

**响应 200**

```json
{
  "enabled": true,
  "column": "title",
  "values": ["2026-05-27 体检批次", "2026-04-15 体检批次"]
}
```

| 字段 | 说明 |
|------|------|
| `enabled` | 该表是否存在批次字段 |
| `column` | 批次字段英文名（默认 `title`） |
| `values` | 去重非空值，**降序**（最新在前） |

无批次字段时：`enabled: false`，`values: []`。

### `POST /api/v1/data/tables/{table}/query`

**请求体**

```json
{
  "page": 1,
  "page_size": 100,
  "global_search": "关键词或 null",
  "column_search": { "name": "张三" },
  "batch_filter": "2026-05-27 体检批次"
}
```

| 字段 | 说明 |
|------|------|
| `batch_filter` | 可选；对 `title`（或 `BATCH_FILTER_COLUMN`）**精确匹配**；空/null 表示不过滤 |

服务端按白名单构造 `WHERE`，并写入 **审计表** `audit_log`（动作 `data_query`）。

---

## 管理员：白名单维护

需 `role = admin`。列名须在该子库真实存在。

### `PUT /api/v1/admin/tables/{table}/policies/searchable`

```json
{ "columns": ["col1", "col2"] }
```

### `PUT /api/v1/admin/tables/{table}/policies/copyable`

```json
{ "columns": ["col1"] }
```

---

## 审计

网关库表 `audit_log` 记录登录、登出、数据查询、白名单变更等。

| 字段 | 说明 |
|------|------|
| `tenant_id`, `user_id`, `username` | 操作者 |
| `action`, `resource`, `detail_json` | 动作与详情 |
| **不含** `client_ip` | 按需求不保存访问 IP |

审计写入失败**不阻断**主流程。

---

## 网关库表结构

见 `backend/sql/gateway_schema.sql`、`deploy/sql/dongyang_gateway_init.sql`。

`schema_link` 需包含：`tenant_id`, `tenant_code`, `hospital_*`, `schema_name`, **`db_user`**, **`db_password`**。  
221 本机多库时 **无需** `db_host`/`db_port` 列；连接地址用 `.env` 的 `MYSQL_HOST`/`MYSQL_PORT`。

---

## 桌面客户端与演示

登录页**不**配置 API 地址，避免干扰演示与客户操作。默认连接 `http://127.0.0.1:8000`；指向内网服务时按优先级：

1. 环境变量 **`LOOK_API_BASE`**（`client_launcher.bat` 会设置）
2. 与 exe 或 `client_launcher.bat` **同级**的 **`api_base.txt`**（一行 URL，launcher 会自动写入）
3. 默认 `http://127.0.0.1:8000`

示例：`LOOK_API_BASE=http://192.168.100.221:8000`（现场若用映射 IP，在 launcher 或 `api_base.txt` 中改为实际可达地址）。

**出现「连接被拒绝」时**：请先启动后端。项目根目录可双击 `start_backend.bat`（或在 `backend` 下执行 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`），保持该窗口不关，再打开桌面客户端。

**离线 UI 演示（不启后端）**：见项目根目录 `README.md` 中的「离线静态演示」，设置 `LOOK_DEMO=1` 或运行 `start_demo.bat`。

**使用 Conda 时**：不必“只能用 requirements 文件”，但必须把包装进**你运行 `python` 时用的那个环境**。常见问题是：在 conda 里 `pip install` 了，但双击 `.bat` 时用的是系统自带的 `python`，两套环境不一致。做法：`conda activate 你的环境` → 在同一终端里 `pip install -r backend/requirements.txt`（API）和 `pip install -r requirements.txt`（桌面端）→ 仍在这个终端里启动后端和客户端。项目里有两份依赖：根目录 `requirements.txt` 只管桌面（PySide6）；`backend/requirements.txt` 管 FastAPI/uvicorn 等，**两边都要装**若你要同时跑前后端。

OpenAPI：`/docs`、`/redoc`。

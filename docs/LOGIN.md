# 登录与院区隔离逻辑

> 与现场一致：**中心服务器（221）** 部署 API + MySQL；**内网各医院电脑** 通过 **IP** 识别院区，**只能查本院业务库**。

---

## 1. 总体结构

```
                    ┌─────────────────────────────────────┐
                    │  中心服务器 192.168.100.221          │
                    │  · FastAPI 后端                      │
                    │  · MySQL                             │
                    │      ├─ db_gateway（网关库，配置用）   │
                    │      ├─ nanma（南马业务库）            │
                    │      ├─ nanshi（南市业务库）           │
                    │      └─ … 共 19 个在运医院各一个库     │
                    └─────────────────────────────────────┘
                                      ▲
                          HTTP :8000（仅白名单 IP）
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        │                             │                             │
   10.179.145.175              10.179.136.202              10.179.x.x
   南马办公电脑 IP               吴宁办公电脑 IP               其他医院…
```

- **没有「schema 层」**：MySQL 里就是多个 **库（DATABASE）**，每家医院一个库名（如 `nanma`）。
- 网关表 `schema_link` 里的字段 **`schema_name` = 该院区的 MySQL 库名**（历史字段名，含义就是库名）。

---

## 2. 登录流程（逐步）

### 第一步：打开客户端 → bootstrap（未登录）

1. 医院电脑发起 `GET /api/v1/auth/bootstrap`。
2. 后端读取 **请求来源 IP**（如 `10.179.145.175`）。
3. 在网关库 **`tenant_client_bind`** 查：`bind_ip` → `tenant_id`。
4. 在 **`schema_link`** 查该院区名称等信息，返回登录页展示（**不信任**客户端提交的院区）。
5. 若 IP 未绑定 → 提示「未找到与本机 IP 绑定的院区」。

### 第二步：输入用户名密码 → login

1. 再次用 **IP** 解析 `tenant_id`（与 bootstrap 相同）。
2. 在网关库 **`app_user`** 校验该 `tenant_id` 下的业务账号（bcrypt 密码）。
3. 从 **`schema_link`** 读取：
   - `schema_name` → 要连接的 **MySQL 库名**
   - `db_user` / `db_password` → **该院区已建好的 MySQL 用户**（每库可不同）
4. API 连接 **221 本机** MySQL（`.env` 里 `MYSQL_HOST=127.0.0.1`、`MYSQL_PORT=3306`），**只连这一家医院的库**。
5. 连接成功后签发 JWT，并在内存 Session 中保存「本院库连接信息」。
6. 之后所有查表、查询 **都只在该 Session 绑定的库** 上执行，**无法跨院查数据**。

### 第三步：使用中

| 操作 | 行为 |
|------|------|
| 列库表 | `information_schema.TABLES`（含 `TABLE_COMMENT` 作左侧中文名） |
| 数据查询 | 同上 + 检索/复制白名单 |
| 登出 | 撤销 Session |

---

## 3. 三张网关表分工（db_gateway）

| 表 | 作用 |
|----|------|
| `tenant_client_bind` | **IP → tenant_id**（哪家电脑属于哪家医院） |
| `schema_link` | **tenant_id → 库名 + MySQL 用户**（连哪个库、用什么账号） |
| `app_user` | **tenant_id + 用户名 + 密码**（桌面登录用的业务账号，存在网关库） |

业务数据在 **各院自己的库**（`nanma` 等）；配置、登录、IP 绑定、白名单、审计在 **db_gateway**。

---

## 4. 与字段名的对应（避免误解）

| 代码/库里写的 | 实际含义 |
|---------------|----------|
| `schema_name` | MySQL **库名**（`USE nanma` 里的 `nanma`） |
| `SessionPayload.schema` | 同上，连接参数里的 database 名 |
| API 返回的 `schema_name` | 展示/调试用，就是库名 |

**不需要**在 MySQL 里再建一层 schema；代码也不会做跨库 JOIN。

---

## 5. 安全边界

| 层级 | 机制 |
|------|------|
| 网络 | API IP 白名单（`tenant_client_bind` 中的 IP） |
| 院区 | 登录时 IP 锁定 `tenant_id`，Session 只连对应库 |
| 账号 | 网关库 `app_user`，按 `tenant_id` 隔离 |
| 子库 | 每库独立 MySQL 用户，仅 SELECT |
| 列 | 可检索/可复制白名单（网关库） |

---

## 6. 现场需保证的数据

1. **`tenant_client_bind`**：19 家医院办公电脑 IP 各一条。  
2. **`schema_link`**：每院 `schema_name`=库名，`db_user`/`db_password`=该院 MySQL 用户。  
3. **`app_user`**：每院至少一个可登录业务账号（如 `admin`）。  
4. **MySQL**：221 上确实存在 19 个业务库，且对应用户有该库的 SELECT 权限。

画水（`tenant_id=17`）已撤销：不绑 IP、不登录、不连库。

---

## 7. 传输与端口

| 项 | 约定 |
|----|------|
| 协议 | **HTTP**（客户确认不做 HTTPS/443） |
| API 端口 | **8000** |
| 客户端 | `LOOK_API_BASE` 环境变量，或与 launcher / exe 同级的 **`api_base.txt`**（一行 URL） |

---

## 8. 卫健局公卫科（跨院只读）

| 项 | 约定 |
|----|------|
| IP 绑定 | `tenant_client_bind` 中 `tenant_id=0`，可配置多台公卫科电脑 IP |
| 账号 | `app_user` 中 `tenant_id=0`、`role=bureau`（用户名现场自定） |
| 登录页 | 仅根据 IP 显示单位名称（如「东阳市卫生健康局 · 公卫科」），不选医院 |
| 主界面 | 「医院」下拉框切换 19 家在运医院，查询该院数据 |
| 权限 | 只读：可查表、可复制白名单列，**不能**修改各院白名单 |

初始化 SQL 模板见 `deploy/sql/bureau_setup.sql`；生成账号：

```bat
cd backend
python scripts/gen_app_user_sql.py 你的用户名 你的密码 --role bureau -o ..\deploy\sql\generated\app_user_bureau.sql
```

---

## 9. 相关文档

- [DEPLOY.md](./DEPLOY.md) — 221 部署步骤  
- [API.md](./API.md) — 接口说明  
- [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) — 网关库 SQL

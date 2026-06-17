# 东阳现场部署手册

> 与客户确认：**内网 HTTP**，不使用 HTTPS/443。  
> 中心服务器 **192.168.100.221**，API 端口 **8000**，MySQL **3306**（仅本机）。  
> **内网不能联网**：依赖须在有网打包机预装，见 **[OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md)**。

---

## 1. 架构速览

| 组件 | 位置 | 说明 |
|------|------|------|
| FastAPI + Web 静态页 | 221，`0.0.0.0:8000` | 内网 HTTP；**浏览器 Chrome 访问同端口** |
| 网关库 | 221 MySQL `db_gateway` | 登录、IP 绑定、白名单、审计 |
| 业务库 | 221 MySQL，**19 个库** | 如 `nanma`、`wunning`；每院独立 MySQL 用户 |
| **Web 浏览器（推荐）** | 19 台办公电脑 Chrome | 打开 `http://192.168.100.221:8000`，无需安装客户端 |
| 桌面客户端（备用） | Win10 / Win7 | `client_launcher.bat` 或 `LookSearch_Win7/` |

- **院区识别**：办公电脑固定 IP → `tenant_client_bind`  
- **数据隔离**：登录后 Session 只连本院 MySQL 库（`schema_link.schema_name` = 库名）  
- **画水**：`tenant_id=17` 已撤销，不参与  
- **吴宁**：`tenant_id=20`，IP `10.179.136.202`

---

## 2. 端口与防火墙

| 端口 | 对谁开放 | 用途 |
|------|----------|------|
| **8000** | 19 家医院办公 IP + 运维 IP | API（HTTP） |
| **3306** | 仅 221 本机 | MySQL，不对办公网开放 |

---

## 3. 221 部署步骤（后端）

> **内网无互联网**：跳过下面 3.1 的在线 `pip install`，改用 [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md) 中的 `prepare_offline_bundle.bat` + `start_production_offline.bat`。

### 3.1 Python 依赖（仅在线环境）

```bash
cd backend
pip install -r requirements.txt
```

### 3.2 配置文件

复制 `deploy/env.production.example` → `backend/.env`，填写：

- `JWT_SECRET`（长随机串）
- `GATEWAY_PASSWORD`
- 保持 `MYSQL_HOST=127.0.0.1`、`API_IP_WHITELIST_ENABLED=true`

### 3.3 启动 API

**221 Windows 离线 exe（推荐，无需 Python / Docker）：**

```bat
deploy\start_production_offline.bat
```

使用 `offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe`。打包见 [DEPLOY_221_WINDOWS.md](./DEPLOY_221_WINDOWS.md)。

**在线开发或已装 Python 时：**

```bat
deploy\start_production.bat
```

或：

```bash
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

验证：`http://127.0.0.1:8000/health` → `{"status":"ok",...}`

### 3.4 生产环境变量说明

| 变量 | 生产建议 |
|------|----------|
| `API_IP_WHITELIST_ENABLED` | `true` |
| `DISABLE_OPENAPI_DOCS` | `true` |
| `DEV_DEFAULT_TENANT_ID` | `0` |
| `ALLOW_LOCALHOST_API` | `true`（221 本机运维） |
| `HIDDEN_COLUMNS` | `id,operator_name,operate_time,title`（含运行批次字段，不在表格展示） |
| `BATCH_FILTER_COLUMN` | `title`（有该列的表启用运行批次下拉） |

### 3.5 Web 前端（与 API 同端口）

在有 Node.js 的打包机上：

```bash
cd web
npm install
npm run build
```

将生成的 **`web/dist/`** 随仓库或离线包一并复制到 221（与 `backend/` 同级）。后端启动后若检测到 `web/dist/index.html`，会自动挂载为根路径静态站点。

- 各院办公电脑 Chrome 打开：`http://192.168.100.221:8000`
- 离线 UI 演示（无需 MySQL）：`http://192.168.100.221:8000/?demo=1`
- 开发机：`start_web_dev.bat`（Vite :5173 代理 API）

浏览器兼容：**Chrome 80+**（构建目标）；不支持 IE。

---

## 4. 数据库（手动在 221 执行）

详见 [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md)。

**顺序：**

1. 备份 `db_gateway`
2. 执行 `deploy/sql/dongyang_gateway_init.sql`（替换 `@ADMIN_BCRYPT@`；按院填写 `schema_link.db_user` / `db_password`）
3. 删除画水：`DELETE FROM schema_link WHERE tenant_id = 17;`（脚本已含）
4. 确认 19 条 `tenant_client_bind`、19 条 `app_user`
5. 各业务库为英文表名设置中文备注（见下）
6. （可选）业务表白名单：参考 `deploy/sql/dongyang_table_policies_t_mb_feedback_ckeckup.sql`；**勿**将 `title` 写入可检索白名单（改用运行批次下拉）

**表中文名（左侧树）：**

```sql
ALTER TABLE 英文表名 COMMENT '中文表名';
```

**旧 audit_log 若含 client_ip：**

```sql
ALTER TABLE audit_log DROP COLUMN client_ip;
```

---

## 5. 客户端部署

### 5.1 Web 浏览器（推荐）

| 步骤 | 说明 |
|------|------|
| 1 | 221 上完成 §3.5 构建并部署 `web/dist/` |
| 2 | 各院办公电脑安装 **Chrome** |
| 3 | 打开 `http://192.168.100.221:8000`，按本院 IP 自动识别院区并登录 |

无需安装 exe、无需配置 `LOOK_API_BASE`。列宽与隐藏列偏好保存在浏览器 **localStorage**（按用户本机）。

### 5.2 桌面客户端（备用）

**内网无 Python**：

| 系统 | 打包 | 现场目录 |
|------|------|----------|
| **Win10+** | `deploy\prepare_offline_client.bat` | `LookSearch\` + `client_launcher.bat` 同级 |
| **Win7 SP1** | `LookSearch_Win7\deploy\prepare_offline_client.bat` | `LookSearch_Win7\` + 对应 launcher |

`client_launcher.bat` 会设置 `LOOK_API_BASE` 并写入同目录 **`api_base.txt`**，以便用户直接双击 exe 也能连上 API。若现场 API 为映射 IP（非 `192.168.100.221`），请改 launcher 内地址。

每台办公电脑双击 **`client_launcher.bat`** 启动（勿在 Win7 上使用 Win10 版 exe）。

登录页**不**填 API 地址。

---

## 6. 验收检查清单

| □ | 项 |
|---|-----|
| | `http://192.168.100.221:8000/health` 在白名单 IP 上可访问 |
| | 未绑定 IP 访问 API 返回 403 |
| | 吴宁电脑 bootstrap 显示吴宁院区 |
| | admin 登录成功，左侧表列表有数据（有 `TABLE_COMMENT` 显示中文） |
| | 选表查询、分页正常 |
| | 含 `title` 的表：运行批次下拉可见，默认最新批次，表格无 `title` 列 |
| | 未在白名单列不可 Ctrl+C |
| | `audit_log` 有记录且无 `client_ip` 列 |
| | 画水 tenant 无法登录 |

---

## 7. 相关文档

| 文档 | 内容 |
|------|------|
| [LOGIN.md](./LOGIN.md) | 登录与 IP→库隔离 |
| [API.md](./API.md) | 接口说明 |
| [TECH.md](./TECH.md) | 技术总览 |
| [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md) | 无 Docker 的离线 venv + exe |
| [DOCKER.md](./DOCKER.md) | 可选：Docker 仅跑 API |
| [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) | 网关库 SQL 细则 |

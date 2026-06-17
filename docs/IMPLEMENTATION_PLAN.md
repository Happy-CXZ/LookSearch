# 东阳落地实现计划

> 基于当前代码仓库 + 现场 `db_gateway.schema_link` 实际情况（20 条院区记录）+ `东阳各单位IP地址.xlsx`（19 条 IP）。  
> **画水卫生院已撤销，不在本次落地范围**；在运机构 **19 家**，与 IP 表 **一一对应**。  
> **MySQL 方案已确认：B（221 本机多库）** — 各院区 `schema_name` 在同一 MySQL 实例，API 通过 `127.0.0.1` + 库名连接。  
> 可执行脚本：`deploy/sql/dongyang_gateway_init.sql`（替换占位符后在 Navicat 运行）。

---

## 一、现状对照

### 1.1 已有（无需重建）

| 项目 | 状态 |
|------|------|
| `schema_link` 表 | ✅ 已有，**20 条**院区记录 |
| 字段 | `tenant_id`, `tenant_code`, `hospital_name`, `hospital_short_name`, `schema_name`, `created_at` |
| 桌面客户端 + API 代码 | ✅ 开发版可用 |
| 多 tenant 共用一套 API | ✅ 代码已支持 |

### 1.2 与代码不匹配（必须处理）

后端登录时从 `schema_link` 读取（见 `gateway_db.py`）：

```sql
SELECT tenant_id, tenant_code, hospital_name, hospital_short_name,
       schema_name, db_user, db_password
FROM schema_link WHERE tenant_id = ?
```

**现场需补字段：`db_user`, `db_password`**（每院已在 MySQL 中创建的用户）。  
`schema_name` = **MySQL 库名**；连接 host/port 固定为 `.env` 中 `127.0.0.1:3306`，**不必**在表内存 `db_host`/`db_port`。

### 1.3 很可能还没有的表（需在服务器上确认）

在 `db_gateway` 中执行 `SHOW TABLES;`，检查是否存在：

| 表名 | 用途 | 没有则 |
|------|------|--------|
| `tenant_client_bind` | 客户端 IP → tenant_id | **必须新建并导入 19 条**（在运机构） |
| `app_user` | 业务登录账号（bcrypt） | **必须新建并导入种子用户** |
| `table_searchable_columns` | 可检索列白名单 | **必须新建**（可先空，登录后 admin 配） |
| `table_copy_whitelist` | 可复制列白名单 | **必须新建** |
| `audit_log` | 操作审计 | **必须新建** |

建表 SQL 见：`backend/sql/gateway_schema.sql`（只执行**缺表**部分，**不要** DROP 已有 `schema_link`）。

### 1.4 IP 与院区对应（已核对）

| 情况 | 数量 |
|------|------|
| **在运机构（IP 表）** | **19** |
| IP 表与机构全称匹配 | **19/19 全部对齐** |
| `schema_link` 当前记录 | 20（含历史/已撤销院区） |
| **画水卫生院** | **已撤销，不参与落地** |

**19 与 20 差 1 的原因：** 画水医院没有了；**`tenant_id = 17` 为画水（已撤销）**，`tenant_id = 20` 为**吴宁**（在运，IP `10.179.136.202`）。  
`tenant_id` 与机构名称**不能按顺序猜**，导入 IP 时必须按 **`hospital_name` 匹配**（见步骤 1.2）。

**画水（tenant_id = 17）处理方式：**

```sql
-- 确认后删除（推荐）
DELETE FROM schema_link WHERE tenant_id = 17;

-- 或暂不删：禁止写入 tenant_client_bind / app_user
```

---

## 二、实施阶段总览

```
阶段 0  服务器摸底（只读 SQL，30 分钟）
阶段 1  网关库补结构 + 基础数据（手动 SQL，你在服务器操作）
阶段 2  各院区 MySQL 连通性（DBA / 你手动验证）
阶段 3  后端改造 + 221 部署（我们开发 + 你装服务）
阶段 4  客户端打包 + 内网分发（我们打包 + 你装 19 台）
阶段 5  联调验收
```

---

## 三、阶段 0 — 服务器摸底（先执行，只读）

在 **192.168.100.221** 的 MySQL 客户端连接 `db_gateway`，依次执行并**保存结果**：

```sql
-- 0-1 网关库有哪些表
SHOW TABLES;

-- 0-2 schema_link 结构
SHOW CREATE TABLE schema_link;

-- 0-3 确认 20 条院区
SELECT tenant_id, tenant_code, hospital_name, hospital_short_name, schema_name
FROM schema_link
ORDER BY tenant_id;

-- 0-4 是否已有 IP 绑定表
SHOW CREATE TABLE tenant_client_bind;   -- 若报错 "doesn't exist" 说明没有

-- 0-5 是否已有用户表
SHOW CREATE TABLE app_user;

-- 0-6 是否已有白名单 / 审计表
SHOW CREATE TABLE table_searchable_columns;
SHOW CREATE TABLE table_copy_whitelist;
SHOW CREATE TABLE audit_log;
```

**把 0-1～0-6 的结果发给我们**，可精确判断哪些 SQL 可以跳过。

---

## 四、阶段 1 — 网关库手动操作（核心）

> 以下在 `db_gateway` 执行。**执行前备份**：  
> `mysqldump -u... -p db_gateway > db_gateway_backup_YYYYMMDD.sql`

### 步骤 1.1 扩展 `schema_link`（必做）— **已确认方案 B**

各院区库在 **221 本机**；**每院使用各自已建好的 MySQL 用户**（非统一账号）。

**脚本：** `deploy/sql/dongyang_gateway_init.sql`

```sql
ALTER TABLE schema_link
  ADD COLUMN db_user     VARCHAR(64) NOT NULL DEFAULT '' AFTER schema_name,
  ADD COLUMN db_password VARCHAR(255) NOT NULL DEFAULT '' AFTER db_user;

DELETE FROM schema_link WHERE tenant_id = 17;

-- 每院一条，填该院 MySQL 用户（示例）
-- UPDATE schema_link SET db_user='nanma_user', db_password='...' WHERE tenant_id=1;
```

**API `.env`：** 见 `deploy/env.production.example`（`MYSQL_HOST=127.0.0.1`、`API_IP_WHITELIST_ENABLED=true`）。

**业务库表中文名：**

```sql
ALTER TABLE 英文表名 COMMENT '中文表名';
```

客户端左侧树读 `TABLE_COMMENT` 显示中文。

---

### 步骤 1.2 新建 `tenant_client_bind` 并导入 IP（必做）

**建表**（若不存在）：

```sql
CREATE TABLE IF NOT EXISTS tenant_client_bind (
  id INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  bind_ip VARCHAR(45) NOT NULL,
  UNIQUE KEY uk_bind_ip (bind_ip),
  KEY idx_tenant (tenant_id)
);
```

**导入 19 条 IP（推荐：按机构全称 JOIN，自动对齐 tenant_id）**

> 已确认：`tenant_id=20` → 吴宁，`tenant_id=17` → 画水（排除）。勿手写 tenant_id 数字，以免与现场不一致。

```sql
INSERT INTO tenant_client_bind (tenant_id, bind_ip)
SELECT s.tenant_id, v.bind_ip
FROM schema_link s
INNER JOIN (
  SELECT '东阳市吴宁街道社区卫生服务中心' AS hospital_name, '10.179.136.202' AS bind_ip UNION ALL
  SELECT '东阳市吴宁街道东岘社区卫生服务中心', '10.179.136.62' UNION ALL
  SELECT '东阳市吴宁街道南片社区卫生服务中心', '10.179.164.16' UNION ALL
  SELECT '东阳市六石街道社区卫生服务中心', '10.179.141.103' UNION ALL
  SELECT '东阳市江北街道社区卫生服务中心', '10.179.161.10' UNION ALL
  SELECT '东阳市城东街道社区卫生服务中心', '10.179.141.164' UNION ALL
  SELECT '东阳市南市街道社区卫生服务中心', '10.179.147.157' UNION ALL
  SELECT '东阳市白云街道社区卫生服务中心', '10.179.143.32' UNION ALL
  SELECT '东阳市横店镇中心卫生院', '10.179.152.194' UNION ALL
  SELECT '东阳市南马镇中心卫生院', '10.179.145.175' UNION ALL
  SELECT '东阳市千祥镇中心卫生院', '10.179.159.1' UNION ALL
  SELECT '东阳市湖溪镇中心卫生院', '10.179.146.62' UNION ALL
  SELECT '东阳市佐村镇中心卫生院', '10.179.149.20' UNION ALL
  SELECT '东阳市巍山镇中心卫生院', '10.179.139.17' UNION ALL
  SELECT '东阳市歌山镇卫生院', '10.179.155.37' UNION ALL
  SELECT '东阳市东阳江镇卫生院', '10.179.147.198' UNION ALL
  SELECT '东阳市虎鹿镇卫生院', '10.179.144.23' UNION ALL
  SELECT '东阳市马宅镇卫生院', '10.179.148.117' UNION ALL
  SELECT '东阳市三单乡卫生院', '10.179.148.197'
) v ON v.hospital_name = s.hospital_name
WHERE s.tenant_id != 17;
```

**不要**为 `tenant_id = 17`（画水）插入绑定。

**校验：**

```sql
SELECT b.tenant_id, s.hospital_short_name, s.hospital_name, b.bind_ip
FROM tenant_client_bind b
JOIN schema_link s ON s.tenant_id = b.tenant_id
ORDER BY b.tenant_id;
-- 期望：19 行，bind_ip 无重复，不含画水
```

---

### 步骤 1.3 新建 `app_user` 并导入种子账号（必做）

**建表**（若不存在）：

```sql
CREATE TABLE IF NOT EXISTS app_user (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  username VARCHAR(64) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(16) NOT NULL DEFAULT 'user',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_tenant_username (tenant_id, username),
  KEY idx_tenant (tenant_id)
);
```

**生成密码哈希与 SQL**（开发机/打包机，**不必启动 API**）：

```bash
cd backend
python scripts/gen_app_user_sql.py admin 你的初始密码
```

会输出 `password_hash` 和可直接在 Navicat 执行的 `INSERT ... SELECT`（19 家各一条 `role=admin`）。

仅生成哈希：

```bash
python scripts/hash_password.py 你的初始密码
```

**在运 19 家各至少 1 个 admin**（**排除 tenant_id=17 画水**）：

```sql
-- 将 $2b$12$... 替换为 hash_password.py 输出
INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)
SELECT tenant_id, 'admin', '$2b$12$替换', 'admin', 1
FROM schema_link
WHERE tenant_id != 17;
```

可按需增加普通用户 `role='user'`（无白名单编辑权限，仅查看白名单）。

**admin 与白名单**：每家医院至少一名 `role='admin'`；该院 IP 下用 admin 登录客户端 → 菜单「设置各列白名单」→ 保存（写入网关库，列名仍为英文字段名）。

**校验：**

```sql
SELECT tenant_id, username, role, is_active FROM app_user ORDER BY tenant_id, username;
```

---

### 步骤 1.4 新建白名单表（必做，可先空）

```sql
CREATE TABLE IF NOT EXISTS table_searchable_columns (
  tenant_id INT NOT NULL,
  table_name VARCHAR(128) NOT NULL,
  column_name VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, table_name, column_name)
);

CREATE TABLE IF NOT EXISTS table_copy_whitelist (
  tenant_id INT NOT NULL,
  table_name VARCHAR(128) NOT NULL,
  column_name VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, table_name, column_name)
);
```

**上线前**需按各院区真实表结构配置（可登录 admin 后在客户端「设置各列白名单」维护，或你手动 INSERT）。

**未配可检索列时**：能登录、能看表，但**全局模糊搜索会报错**；列条件搜索中非白名单列也会报错。

---

### 步骤 1.5 新建 `audit_log`（必做）

```sql
CREATE TABLE IF NOT EXISTS audit_log (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  tenant_id INT NOT NULL,
  user_id BIGINT NOT NULL,
  username VARCHAR(64) NOT NULL,
  action VARCHAR(64) NOT NULL,
  resource VARCHAR(255) NULL,
  detail_json TEXT NULL,
  KEY idx_tenant_time (tenant_id, created_at)
);
```

---

### 步骤 1.6 网关库操作检查清单

| # | 操作 | 完成 □ |
|---|------|--------|
| 1 | 备份 `db_gateway` | |
| 2 | `schema_link` 增加 `db_user`、`db_password` | |
| 3 | 在运 19 家逐条 UPDATE 该院 MySQL 用户（不含画水） | |
| 4 | 删除或停用 `schema_link` 中 **tenant_id=17（画水）** | |
| 5 | 创建 `tenant_client_bind` + 导入 **19 条** IP | |
| 6 | 创建 `app_user` + **19 个** admin 种子 | |
| 7 | 创建白名单两表 | |
| 8 | 创建 `audit_log` | |
| 9 | 执行校验 SQL（见下） | |

**阶段 1 收尾校验 SQL：**

```sql
-- 子库连接是否填满
SELECT tenant_id, hospital_short_name, schema_name, db_user,
       CASE WHEN db_password = '' THEN '空' ELSE '已填' END AS pwd
FROM schema_link ORDER BY tenant_id;

-- IP 绑定数量
SELECT COUNT(*) AS bind_count FROM tenant_client_bind;

-- 用户数
SELECT tenant_id, COUNT(*) AS user_count FROM app_user GROUP BY tenant_id;
```

---

## 五、阶段 2 — 221 本机多库验证（DBA / 你手动）

代码**不会**自动建院区业务库，只连接 `schema_link.schema_name` 对应的库。

### 2.1 每个 schema 需确认

| 项 | 说明 |
|----|------|
| 库已存在 | `SHOW DATABASES LIKE 'nanma';` 等与 `schema_link` 一致 |
| 只读账号 | `look_readonly`（或你定的账号）对该库 **SELECT** |
| 业务表 | 至少一张表；API 用 information_schema 列出 |

### 2.2 在 221 上批量检查 schema 是否存在

```sql
SELECT s.tenant_id, s.hospital_short_name, s.schema_name,
       IF(sch.SCHEMA_NAME IS NULL, '缺失', '存在') AS db_status
FROM db_gateway.schema_link s
LEFT JOIN information_schema.SCHEMATA sch ON sch.SCHEMA_NAME = s.schema_name
ORDER BY s.tenant_id;
```

### 2.3 在 221 上测试单库连接

```bash
mysql -h 127.0.0.1 -u look_readonly -p nanma -e "SHOW TABLES;"
```

在运 **19 个 schema** 各测一次。

### 2.4 白名单初始数据（建议）

对每个院区、每张常用表，在网关库插入可检索列（示例）：

```sql
INSERT INTO table_searchable_columns (tenant_id, table_name, column_name) VALUES
  (1, 'patient_info', 'name'),
  (1, 'patient_info', 'id_card');

INSERT INTO table_copy_whitelist (tenant_id, table_name, column_name) VALUES
  (1, 'patient_info', 'name');
```

表名、列名必须在该院区库中**真实存在**（admin 接口也会校验）。

---

## 六、阶段 3 — 后端改造与 221 部署（我们开发 + 你安装）

### 3.1 代码项（状态）

| 任务 | 状态 |
|------|------|
| API IP 白名单（`ip_allowlist.py`） | ✅ |
| 生产 `.env` 模板、`start_production.bat` | ✅ |
| `0.0.0.0:8000` HTTP | ✅ |
| 表 `TABLE_COMMENT` 中文展示 | ✅ |
| `audit_log` 不记 IP | ✅ |
| Windows 服务 NSSM | 待做 |
| 客户端 exe 打包 | 待做 |

### 3.2 221 服务器非数据库操作

| # | 操作 |
|---|------|
| 1 | 安装/确认 Python 3.10+ 与 venv |
| 2 | `pip install -r backend/requirements.txt` |
| 3 | 配置 `backend/.env`（**不要提交 git**） |
| 3b | **无网 221**：`prepare_offline_server.bat` → `LookSearchAPI.exe`；221 上 `start_production_offline.bat`（[DEPLOY_221_WINDOWS.md](./DEPLOY_221_WINDOWS.md)） |
| 4 | 注册 Windows 服务运行 uvicorn |
| 5 | 防火墙：仅允许 **19 个**客户端 IP + 运维 IP 访问 **8000** |
| 6 | 本机验证：`curl http://127.0.0.1:8000/health` |

---

## 七、阶段 4 — 客户端打包与分发

> **内网不能联网**：在有网打包机运行 `deploy/prepare_offline_bundle.bat`，详见 [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md)。

| # | 操作 |
|---|------|
| 1 | 打包机执行 `prepare_offline_bundle.bat` → `offline_bundle/client_dist/LookSearch/` |
| 2 | U 盘拷到各办公电脑；`deploy/client_launcher.bat` 启动（内置 `LOOK_API_BASE=http://192.168.100.221:8000`） |
| 3 | 在**真实 IP 的机器**上测试（不要用 221 本机测 IP 绑定，除非单独加 bind） |

---

## 八、阶段 5 — 验收用例

| # | 场景 | 期望 |
|---|------|------|
| 1 | 未绑定 IP 访问 bootstrap | 失败提示 |
| 2 | 吴宁 IP `10.179.136.202`（**tenant_id=20**）打开客户端 | 登录页显示「吴宁 / 东阳市吴宁街道…」 |
| 3 | admin 登录 | 进入主界面，左侧有表列表 |
| 4 | 查询 + 分页 | 有数据返回 |
| 5 | 未在白名单的列 Ctrl+C | 不能复制 |
| 6 | admin 修改白名单 | 网关库表更新 + audit_log 有记录 |
| 7 | 重启 API 服务 | 服务自启；客户端重新登录可用 |
| 8 | `tenant_id=17` 画水 | 无 IP 绑定、无法登录（符合预期） |

---

## 九、在运 19 家 IP 对照表（按机构全称）

> **tenant_id 以现场 `schema_link` 为准**，不可按顺序假设。已确认：**17=画水（停用）**，**20=吴宁**。  
> 导入 `tenant_client_bind` 请用步骤 1.2 的 **JOIN SQL**，不要手写 tenant_id。

| 机构全称 | 绑定 IP | 备注 |
|----------|---------|------|
| 东阳市吴宁街道社区卫生服务中心 | 10.179.136.202 | tenant_id=**20** |
| 东阳市吴宁街道东岘社区卫生服务中心 | 10.179.136.62 | |
| 东阳市吴宁街道南片社区卫生服务中心 | 10.179.164.16 | |
| 东阳市六石街道社区卫生服务中心 | 10.179.141.103 | |
| 东阳市江北街道社区卫生服务中心 | 10.179.161.10 | |
| 东阳市城东街道社区卫生服务中心 | 10.179.141.164 | |
| 东阳市南市街道社区卫生服务中心 | 10.179.147.157 | |
| 东阳市白云街道社区卫生服务中心 | 10.179.143.32 | |
| 东阳市横店镇中心卫生院 | 10.179.152.194 | |
| 东阳市南马镇中心卫生院 | 10.179.145.175 | |
| 东阳市千祥镇中心卫生院 | 10.179.159.1 | |
| 东阳市湖溪镇中心卫生院 | 10.179.146.62 | |
| 东阳市佐村镇中心卫生院 | 10.179.149.20 | |
| 东阳市巍山镇中心卫生院 | 10.179.139.17 | |
| 东阳市歌山镇卫生院 | 10.179.155.37 | |
| 东阳市东阳江镇卫生院 | 10.179.147.198 | |
| 东阳市虎鹿镇卫生院 | 10.179.144.23 | |
| 东阳市马宅镇卫生院 | 10.179.148.117 | |
| 东阳市三单乡卫生院 | 10.179.148.197 | |

**已撤销（不导入）：**

| tenant_id | 机构 | 说明 |
|-----------|------|------|
| **17** | 画水 | 删除 `schema_link` 行或不绑 IP / 不建用户 |

---

## 十、待确认项

1. **阶段 0 摸底**（`SHOW TABLES`）— 若部分表已存在，执行 init 脚本时跳过对应 CREATE 段即可。

---

## 十一、建议的下一步分工

| 谁 | 做什么 |
|----|--------|
| **你（221 服务器）** | ① MySQL 建只读账号 + GRANT（`dongyang_mysql_grants_template.sql`）→ ② 备份 → ③ 执行 `dongyang_gateway_init.sql` → ④ 配置 `backend/.env` |
| **我们（开发）** | Windows 服务、客户端打包 |
| **一起** | 吴宁 IP 电脑（tenant_id=20）联调 → 19 台验收 |

**init 脚本占位符替换清单：**

| 占位符 | 说明 |
|--------|------|
| `@ADMIN_BCRYPT@` | `python backend/scripts/hash_password.py` 输出 |
| （无） | `db_user`/`db_password` 按院手动 UPDATE，见 init 脚本注释 |

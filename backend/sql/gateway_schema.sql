-- 网关库 db_gateway 建议结构（若已有 schema_link，请对齐下列字段或修改后端 Settings 中的列名映射）
-- 执行前请备份。

CREATE TABLE IF NOT EXISTS schema_link (
  tenant_id INT NOT NULL PRIMARY KEY,
  tenant_code VARCHAR(32) NOT NULL,
  hospital_name VARCHAR(200) NOT NULL,
  hospital_short_name VARCHAR(64) NOT NULL,
  schema_name VARCHAR(64) NOT NULL,
  db_user VARCHAR(64) NOT NULL COMMENT '该院区 schema 的 MySQL 用户',
  db_password VARCHAR(255) NOT NULL COMMENT '该院区 MySQL 用户密码',
  -- 221 本机多库通常不需要下列两列；host/port 由 API .env 的 MYSQL_HOST/MYSQL_PORT 提供
  -- db_host VARCHAR(255) NULL,
  -- db_port INT NULL,
  UNIQUE KEY uk_schema (schema_name)
);

-- 业务用户（bcrypt 密码，服务端校验）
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

-- 客户端 IP 绑定院区（登录时由服务端解析，不信任客户端提交的院区）
CREATE TABLE IF NOT EXISTS tenant_client_bind (
  id INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  bind_ip VARCHAR(45) NOT NULL,
  UNIQUE KEY uk_bind_ip (bind_ip),
  KEY idx_tenant (tenant_id)
);

-- 可检索列白名单（仅这些列参与全局/列模糊条件；需在信息架构中存在）
CREATE TABLE IF NOT EXISTS table_searchable_columns (
  tenant_id INT NOT NULL,
  table_name VARCHAR(128) NOT NULL,
  column_name VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, table_name, column_name)
);

-- 可复制列白名单（非管理员仅可复制这些列；管理员可在客户端配置，见 admin 接口）
CREATE TABLE IF NOT EXISTS table_copy_whitelist (
  tenant_id INT NOT NULL,
  table_name VARCHAR(128) NOT NULL,
  column_name VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, table_name, column_name)
);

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

-- 若旧表含 client_ip 列：ALTER TABLE audit_log DROP COLUMN client_ip;

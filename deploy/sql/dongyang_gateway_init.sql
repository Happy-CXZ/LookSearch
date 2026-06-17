-- =============================================================================
-- 东阳 db_gateway 网关库初始化（方案 B：221 本机多库，每库独立 MySQL 用户）
-- =============================================================================
-- 执行前：mysqldump -u... -p db_gateway > db_gateway_backup_YYYYMMDD.sql
--
-- 连接方式：
--   · host/port 不写入 schema_link，API 读 .env 中 MYSQL_HOST=127.0.0.1、MYSQL_PORT=3306
--   · 每院区已在 MySQL 中创建独立用户 → 只填 schema_link.db_user / db_password
--
-- 占位符：
--   @ADMIN_BCRYPT@  — backend/scripts/hash_password.py 输出的 bcrypt 哈希
-- =============================================================================

USE db_gateway;

-- 1) 仅增加子库账号列（不需要 db_host / db_port）
ALTER TABLE schema_link
  ADD COLUMN db_user     VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '该院区 schema 的 MySQL 用户' AFTER schema_name,
  ADD COLUMN db_password VARCHAR(255) NOT NULL DEFAULT '' COMMENT '该院区 MySQL 用户密码' AFTER db_user;

-- 2) 删除已撤销的画水
DELETE FROM schema_link WHERE tenant_id = 17;

-- 3) 填入各院区已有 MySQL 用户（每行不同，请按现场替换）
-- UPDATE schema_link SET db_user = 'nanma_ro', db_password = '...' WHERE tenant_id = 1;
-- UPDATE schema_link SET db_user = 'nanshi_ro', db_password = '...' WHERE tenant_id = 2;
-- ... 在运 19 家各一条

-- 4) 新建网关表
CREATE TABLE IF NOT EXISTS tenant_client_bind (
  id INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  bind_ip VARCHAR(45) NOT NULL,
  UNIQUE KEY uk_bind_ip (bind_ip),
  KEY idx_tenant (tenant_id)
);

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

-- 若旧表含 client_ip：ALTER TABLE audit_log DROP COLUMN client_ip;

-- 5) IP 绑定（19 条；重复执行前先 DELETE FROM tenant_client_bind;）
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
) v ON v.hospital_name = s.hospital_name;

-- 6) 种子 admin（替换 @ADMIN_BCRYPT@；重复执行会更新密码）
INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)
SELECT tenant_id, 'admin', '@ADMIN_BCRYPT@', 'admin', 1
FROM schema_link
ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;
-- 7) 校验
SELECT 'schema_link' AS chk, COUNT(*) AS cnt FROM schema_link
UNION ALL SELECT 'tenant_client_bind', COUNT(*) FROM tenant_client_bind
UNION ALL SELECT 'app_user', COUNT(*) FROM app_user;

SELECT tenant_id, hospital_short_name, schema_name, db_user,
       CASE WHEN db_password = '' THEN '空' ELSE '已填' END AS pwd
FROM schema_link ORDER BY tenant_id;

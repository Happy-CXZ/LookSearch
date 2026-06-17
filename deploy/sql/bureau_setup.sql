-- =============================================================================
-- 卫健局公卫科：跨院查看（只读），两台电脑共用同一登录账号
-- =============================================================================
-- 现场 IP（2025）：
--   10.179.128.30  Win10   → 客户端：deploy/offline_bundle/client_dist/LookSearch/
--   10.179.128.22  Win7    → 客户端：LookSearch_Win7/deploy/offline_bundle/client_dist/LookSearch_Win7/
--
-- 步骤 1：在开发机生成 bureau 账号 SQL（用户名、密码自定，两台电脑相同）
--   deploy\gen_app_user.bat 你的用户名 你的密码 bureau
--   或: cd backend && python scripts\gen_app_user_sql.py 你的用户名 你的密码 --role bureau -o ..\deploy\sql\generated\app_user_bureau.sql
--
-- 步骤 2：在 221 的 Navicat 对 db_gateway 执行本文件 + generated\app_user_bureau.sql
-- =============================================================================

USE db_gateway;

-- 两台公卫科电脑共用 tenant_id=0（局级绑定，不对应某一家医院库）
INSERT INTO tenant_client_bind (tenant_id, bind_ip) VALUES
  (0, '10.179.128.30'),
  (0, '10.179.128.22')
ON DUPLICATE KEY UPDATE tenant_id = VALUES(tenant_id);

-- 共用账号见 deploy\sql\generated\app_user_bureau.sql（勿提交含真实密码的文件到 git）
-- 示例结构（@BUREAU_BCRYPT@ 须替换为 gen_app_user 输出）:
-- INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)
-- VALUES (0, 'gwk', '@BUREAU_BCRYPT@', 'bureau', 1)
-- ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;

-- 说明：
--   · 同一 username + tenant_id=0 可在 30、22 两台机器用同一密码登录。
--   · 登录页仅显示「东阳市卫生健康局 · 公卫科」；主界面下拉切换 19 家医院。
--   · bureau 只读，不能改各院白名单。
--   · 221 API 须为含 bureau 功能的新版；两台电脑分别装 Win10 / Win7 对应客户端包。

-- 最小示例：IP 绑定 + 业务用户（密码哈希请用 backend/scripts/hash_password.py 生成后替换）

INSERT IGNORE INTO tenant_client_bind (tenant_id, bind_ip) VALUES
  (1, '192.168.100.10');

-- password_hash 示例占位：请替换为真实 bcrypt
INSERT IGNORE INTO app_user (tenant_id, username, password_hash, role, is_active) VALUES
  (1, 'admin', '$2b$12$REPLACE_WITH_BCRYPT_HASH_OF_YOUR_PASSWORD', 'admin', 1);

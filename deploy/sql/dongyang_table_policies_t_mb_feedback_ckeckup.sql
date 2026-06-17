-- =============================================================================
-- 两张业务表白名单示例（t_mb_feedback / t_checkup_entry）
-- =============================================================================
-- 使用前：
--   1) 将 @TENANT_ID@ 换成该院区 tenant_id（每家医院各执行一套，或改 SELECT 批量插入）
--   2) id / operator_name / operate_time / title 由 API 全局隐藏，勿写入白名单
--      title 作为「运行批次」下拉精确筛选，不参与列模糊/全局模糊
--   3) 在 db_gateway 库执行
-- =============================================================================

USE db_gateway;

SET @TENANT_ID = 20;  -- 示例：吴宁，请按现场修改

-- ---------- t_mb_feedback（分级反馈）----------

DELETE FROM table_searchable_columns
WHERE tenant_id = @TENANT_ID AND table_name = 't_mb_feedback';
INSERT INTO table_searchable_columns (tenant_id, table_name, column_name) VALUES
  (@TENANT_ID, 't_mb_feedback', 'name'),
  (@TENANT_ID, 't_mb_feedback', 'id_no'),
  (@TENANT_ID, 't_mb_feedback', 'doctor_name'),
  (@TENANT_ID, 't_mb_feedback', 'grade_type'),
  (@TENANT_ID, 't_mb_feedback', 'before_mgmt_lvl'),
  (@TENANT_ID, 't_mb_feedback', 'after_mgmt_lvl'),
  (@TENANT_ID, 't_mb_feedback', 'run_result');

DELETE FROM table_copy_whitelist
WHERE tenant_id = @TENANT_ID AND table_name = 't_mb_feedback';
INSERT INTO table_copy_whitelist (tenant_id, table_name, column_name) VALUES
  (@TENANT_ID, 't_mb_feedback', 'name'),
  (@TENANT_ID, 't_mb_feedback', 'id_no'),
  (@TENANT_ID, 't_mb_feedback', 'doctor_name');

-- ---------- t_checkup_entry（体检录入）----------

DELETE FROM table_searchable_columns
WHERE tenant_id = @TENANT_ID AND table_name = 't_checkup_entry';
INSERT INTO table_searchable_columns (tenant_id, table_name, column_name) VALUES
  (@TENANT_ID, 't_checkup_entry', 'name'),
  (@TENANT_ID, 't_checkup_entry', 'id_no'),
  (@TENANT_ID, 't_checkup_entry', 'archive_no'),
  (@TENANT_ID, 't_checkup_entry', 'diagnosis'),
  (@TENANT_ID, 't_checkup_entry', 'chronic_disease'),
  (@TENANT_ID, 't_checkup_entry', 'checkup_status');

DELETE FROM table_copy_whitelist
WHERE tenant_id = @TENANT_ID AND table_name = 't_checkup_entry';
INSERT INTO table_copy_whitelist (tenant_id, table_name, column_name) VALUES
  (@TENANT_ID, 't_checkup_entry', 'name'),
  (@TENANT_ID, 't_checkup_entry', 'id_no'),
  (@TENANT_ID, 't_checkup_entry', 'archive_no');

-- 校验
SELECT table_name, column_name, 'search' AS kind
FROM table_searchable_columns
WHERE tenant_id = @TENANT_ID AND table_name IN ('t_mb_feedback', 't_checkup_entry')
UNION ALL
SELECT table_name, column_name, 'copy'
FROM table_copy_whitelist
WHERE tenant_id = @TENANT_ID AND table_name IN ('t_mb_feedback', 't_checkup_entry')
ORDER BY table_name, kind, column_name;

"""生成 app_user 的 bcrypt 哈希，并输出可粘贴到 MySQL 的 SQL。

用法（在有 Python 的机器上，无需启动 API；221 内网不要跑本脚本）:

  cd backend
  python scripts/gen_app_user_sql.py admin 你的初始密码

  # 只为某一家院区（tenant_id=20 吴宁）
  python scripts/gen_app_user_sql.py admin 你的初始密码 --tenant-id 20

  # 输出到文件
  python scripts/gen_app_user_sql.py admin 你的初始密码 -o app_user_admin.sql

  # 或用 bat（自动写到 deploy/sql/generated/）
  deploy\\gen_app_user.bat admin 你的初始密码 20

依赖: bcrypt（backend/requirements.txt）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import bcrypt
except ImportError as e:
    print("缺少 bcrypt 模块。请在开发机执行: pip install bcrypt", file=sys.stderr)
    raise SystemExit(1) from e


def hash_password(plain: str) -> str:
    if not plain.strip():
        raise ValueError("密码不能为空")
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def main() -> None:
    p = argparse.ArgumentParser(description="生成 app_user bcrypt 哈希与 INSERT SQL")
    p.add_argument("username", help="登录用户名，如 admin")
    p.add_argument("password", help="初始明文密码（仅本地输入，勿提交 git）")
    p.add_argument(
        "--tenant-id",
        type=int,
        default=0,
        help="仅生成该院区；0 表示 schema_link 中在运每家各一条 admin",
    )
    p.add_argument("--role", default="admin", choices=("admin", "user", "bureau"))
    p.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="写入 .sql 文件（不指定则只打印到屏幕）",
    )
    args = p.parse_args()

    try:
        h = hash_password(args.password)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)

    u = args.username.replace("'", "''")
    r = args.role.replace("'", "''")

    lines: list[str] = []
    lines.append("-- bcrypt password_hash（勿泄露）:")
    lines.append(h)
    lines.append("")

    if args.role == "bureau":
        lines.append("-- 公卫局查看账号（tenant_id=0，可切换查看全部医院，只读）")
        lines.append(
            f"INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)\n"
            f"VALUES (0, '{u}', '{h}', 'bureau', 1)\n"
            f"ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;"
        )
    elif args.tenant_id == 0 and args.role == "admin":
        lines.append("-- 局级测试管理员（tenant_id=0 + IP 绑 tenant_id=0：跨院查看且可改白名单）")
        lines.append(
            f"INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)\n"
            f"VALUES (0, '{u}', '{h}', 'admin', 1)\n"
            f"ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;"
        )
    elif args.tenant_id > 0:
        tid = args.tenant_id
        lines.append(f"-- 单院区 tenant_id={tid}")
        lines.append(
            f"INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)\n"
            f"VALUES ({tid}, '{u}', '{h}', '{r}', 1)\n"
            f"ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;"
        )
    else:
        lines.append("-- 19 家院区各一名（与 deploy/sql/dongyang_gateway_init.sql 一致）")
        lines.append("-- 执行前请确认 app_user 表已存在；若已有同名用户会更新密码")
        lines.append(
            f"INSERT INTO app_user (tenant_id, username, password_hash, role, is_active)\n"
            f"SELECT tenant_id, '{u}', '{h}', '{r}', 1\n"
            f"FROM schema_link\n"
            f"ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role=VALUES(role), is_active=1;"
        )

    text = "\n".join(lines) + "\n"

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"已写入: {out.resolve()}", file=sys.stderr)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()

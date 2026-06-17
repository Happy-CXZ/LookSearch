from __future__ import annotations

import bcrypt


def verify_password(plain: str, password_hash: str) -> bool:
    """与 scripts/gen_app_user_sql.py 一致，使用 bcrypt 库校验（避免 passlib+bcrypt 4.1+ 的 72 字节报错）。"""
    if not plain or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain.encode("utf-8"),
            password_hash.strip().encode("ascii"),
        )
    except (ValueError, TypeError):
        return False

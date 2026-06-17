"""生成 app_user.password_hash 用 bcrypt 哈希。用法: python hash_password.py 你的明文密码"""
from __future__ import annotations

import sys

try:
    import bcrypt
except ImportError:
    print("缺少 bcrypt。请: pip install bcrypt", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python hash_password.py <明文密码>", file=sys.stderr)
        sys.exit(1)
    plain = sys.argv[1]
    if not plain.strip():
        print("密码不能为空", file=sys.stderr)
        sys.exit(1)
    print(bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("ascii"))


if __name__ == "__main__":
    main()

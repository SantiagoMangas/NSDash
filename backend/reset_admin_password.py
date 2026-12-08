"""Actualiza la contraseña de admin@ns.com. Sale de ADMIN_INITIAL_PASSWORD o de la terminal."""

import getpass
import os
import sys

from app.auth import hash_password
from app.db import SessionLocal
from app.models import User


def reset_admin_password(email: str, new_password: str) -> int:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            print(f"Usuario con email {email!r} no existe.")
            return 1

        user.password_hash = hash_password(new_password)
        db.commit()
        print(f"Contraseña actualizada correctamente para {email}.")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _read_password() -> str:
    password = os.getenv("ADMIN_INITIAL_PASSWORD", "").strip()
    if password:
        return password
    try:
        password = getpass.getpass("Nueva contraseña para admin@ns.com: ").strip()
    except (EOFError, KeyboardInterrupt):
        password = ""
    if not password:
        print(
            "Falta la contraseña. Definí ADMIN_INITIAL_PASSWORD o ingresala por terminal.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return password


if __name__ == "__main__":
    sys.exit(reset_admin_password("admin@ns.com", _read_password()))

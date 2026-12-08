#!/usr/bin/env python3
"""Crea admin@ns.com si no existe. La contraseña sale de ADMIN_INITIAL_PASSWORD o de la terminal."""

import getpass
import os
import sys

from app.auth import hash_password
from app.db import Base, SessionLocal, engine
from app.models import User


def _read_password() -> str:
    password = os.getenv("ADMIN_INITIAL_PASSWORD", "").strip()
    if password:
        return password
    try:
        password = getpass.getpass("Contraseña para admin@ns.com: ").strip()
    except (EOFError, KeyboardInterrupt):
        password = ""
    if not password:
        print(
            "Falta la contraseña. Definí ADMIN_INITIAL_PASSWORD o ingresala por terminal.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return password


def main() -> int:
    Base.metadata.create_all(bind=engine)
    password = _read_password()
    db = SessionLocal()
    try:
        existing_user = db.query(User).filter(User.email == "admin@ns.com").first()
        if existing_user:
            print("User already exists")
            return 0
        db.add(
            User(
                email="admin@ns.com",
                password_hash=hash_password(password),
                is_admin=True,
            )
        )
        db.commit()
        print("User created successfully")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

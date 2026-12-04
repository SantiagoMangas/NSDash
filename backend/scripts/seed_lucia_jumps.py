"""Inserta baterías de salto demo para Lucía (idempotente)."""
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.db import SessionLocal
from app.demo_seed import seed_jump_logs


def main() -> None:
    db = SessionLocal()
    try:
        created = seed_jump_logs(db)
        print(f"jump_logs_new: {created}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
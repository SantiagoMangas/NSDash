Scripts manuales. Correr desde `backend/` con `PYTHONPATH=.` salvo que el comando diga otra cosa.

- `sqlite_backup.py` — copia la SQLite local. Usarlo antes de una migración manual; en Railway el backup fiable es el del arranque.
- `verify_user_migration.py` — corre la migración de usuarios sobre una copia de la DB. Usarlo para comprobar que es idempotente, nunca sobre el archivo en uso.
- `migration_idempotency_check.py` — aplica dos veces las migraciones de log_kind y dominadas sobre una copia. Usarlo al tocar esas columnas.
- `demo_inventory.py` — imprime el inventario del plantel demo (dispara el seed). Usarlo para ver qué hay en la base local.
- `db_audit_coach.py` — resume equipos y atletas del coach demo, sin borrar. Usarlo para un conteo rápido.
- `purge_showcase_plantel.py` — borra el plantel showcase del seed y deja a los atletas protegidos. Usarlo solo en una base que se quiera limpiar a propósito.
- `restore_protected_athlete_from_production.py` — trae ficha y logs de fuerza de los atletas protegidos desde el API de producción. Usarlo si esa ficha se perdió en local.

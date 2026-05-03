<<<<<<< HEAD
# Integrador Food Store — entrega 1 (en curso)

## Requisitos

- Python 3.11+
- Docker Desktop (PostgreSQL) **o** una instancia PostgreSQL local con credenciales equivalentes.

## Base de datos

En la raíz del repo:

```powershell
docker compose up -d
```

URL por defecto: `postgresql+psycopg://foodstore:foodstore@127.0.0.1:15432/foodstore` (puerto **15432** en el host; ver `docker-compose.yml`).  
Opcional: copiá `backend/.env.example` a `backend/.env` y ajustá `DATABASE_URL`.

## Backend

```powershell
cd backend
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.db.seed
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Usuario de prueba tras el seed: `admin@foodstore.local` / `Admin123!`

## Estructura

- `backend/` — FastAPI, SQLAlchemy, Alembic, módulos de dominio.
- `frontend/` — (pendiente siguiente paso) SPA con login y CRUDs.
- `2026Integrador/1_plant_uml/` — ERD de referencia.
=======
# integrador2026
>>>>>>> ea1ef255208db239a475e5520da5b3a70a697085

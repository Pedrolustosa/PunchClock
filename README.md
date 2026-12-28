# PunchClock

Time clock control system where employees clock in and out each day, registering their entry, lunch break and exit times, so HR managers can track attendance and review each employee's worked hours.

![Python](https://img.shields.io/badge/Python_3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white)
![JWT](https://img.shields.io/badge/JWT-000000?style=for-the-badge&logo=jsonwebtokens&logoColor=white)
![Swagger](https://img.shields.io/badge/Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)

![Angular](https://img.shields.io/badge/Angular_22-DD0031?style=for-the-badge&logo=angular&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=for-the-badge&logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)
![Sass](https://img.shields.io/badge/Sass-CC6699?style=for-the-badge&logo=sass&logoColor=white)

## Admin login

The first startup creates the Admin user from the `SEED_ADMIN_*` variables in `PunchClockServer/.env`:

- **Email:** `admin@punchclock.dev`, unless you change `SEED_ADMIN_EMAIL`
- **Password:** the one you set in `SEED_ADMIN_PASSWORD`

Without a password, the API starts but creates no Admin. People who sign up on their own always get the User role; an Admin grants the others.

## Server

```bash
cd PunchClockServer
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

Create the `.env` file from the example and generate a signing key:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the key into `JWT_SECRET_KEY` and choose a `SEED_ADMIN_PASSWORD`. The API does not start without the key.

```bash
pip install -e ".[dev]"
ruff check .
pytest
uvicorn punch_clock.main:app --reload --port 5000
```

Swagger: http://localhost:5000/docs

## Client

```bash
cd PunchClockClient
npm install
npm start
```

App: http://localhost:4200

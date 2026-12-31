# FastAPI Employee Management API

The API uses FastAPI, SQLAlchemy, and PostgreSQL. Alembic migrations manage
database schema changes. Local settings are read from environment variables
and, for development, from `.env`.

## Configure locally

Copy `.env.example` to `.env`, set a local database password in `DATABASE_URL`,
and install the pinned dependencies. Once PostgreSQL is running and the local
database exists, generate and apply the first Alembic migration:

```zsh
cp .env.example .env
python -m pip install -r requirements.txt
alembic revision --autogenerate -m "create employees table"
alembic upgrade head
```

Run the API from the project directory:

```zsh
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> for Swagger UI. The health endpoint checks
both the API process and its database connection at <http://127.0.0.1:8000/health>.

## Employee endpoints

- `POST /employees` creates an employee and returns `201`.
- `GET /employees?page=1&page_size=20` returns a page of employees.
- `GET /employees/{id}` reads an employee by ID.
- `PUT /employees/{id}` replaces an employee's editable fields.
- `DELETE /employees/{id}` deletes an employee and returns `204`.

Invalid input returns `422`, duplicate email returns `409`, and an unknown
employee ID returns `404`.

## Build and run the API container

The standalone Stage 3 container demonstrates FastAPI without a database
connection. Use `/health/live` to confirm the process is responding; Stage 4
adds PostgreSQL through Docker Compose.

```zsh
docker build -t fastapi-employee-api:stage3 .
docker run -d --name employee-api -p 8000:8000 fastapi-employee-api:stage3
```

Open <http://127.0.0.1:8000/docs> or
<http://127.0.0.1:8000/health/live>. The `.dockerignore` file keeps local
secrets, the virtual environment, and generated files out of the build context.

## Run the API and PostgreSQL with Docker Compose

Set `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` in `.env`. Compose
uses the service name `db` as the API's database hostname and stores PostgreSQL
data in the `postgres_data` named volume.

```zsh
docker compose up --build
```

The API service applies Alembic migrations after the database health check
passes, then starts Uvicorn. PostgreSQL is reachable from the API on the
Compose network and is not published on a host port. Use `docker compose logs
-f api` or `docker compose logs -f db` to follow individual services. Running
`docker compose down` removes containers but keeps the named volume; adding
`-v` removes the database volume and its data.

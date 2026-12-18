# Docker Quick Start

## 1. Start the application

From the project root:

```bash
cp .env.example .env
docker compose up -d --build
```

The first build may take a few minutes. The application uses a persistent
Docker volume named `ews-data` for SQLite data and uploads.

## 2. Create the first administrator
<!--  -->
After the backend is running, create an administrator interactively:

```bash
docker compose exec backend python -m app.cli create-admin
```

Enter:

1. Administrator username
2. Password
3. Password confirmation

The password is hidden while typing. There is no default administrator
password.

## 3. Access the frontend

Open this URL in a browser:

```text
http://localhost:8080
```

Log in with the administrator credentials created in step 2.

## 4. Check or stop the containers

```bash
docker compose ps
docker compose logs -f
docker compose down
```

`docker compose down` removes the containers but preserves the database and
uploads.

To remove the containers and all Docker-persisted application data:

```bash
docker compose down -v
```

Use `-v` only if you intentionally want to delete the Docker SQLite database
and uploaded files. The historical `backend/ews.db` is not used or modified by
this Docker setup.

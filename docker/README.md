# Docker stack

The Compose stack runs the API with everything around it. Run the commands from the repository
root.

| Service | Purpose | Port |
| --- | --- | ---: |
| `fastapi` | Shopping Assistant API, four Uvicorn workers | `8000` |
| `nginx` | Reverse proxy in front of the API | `80` |
| `pgvector` | PostgreSQL 18 with pgvector | `5432` |
| `prometheus` | Metrics collection | `9090` |
| `grafana` | Dashboards, provisioned from `docker/grafana/` | `3000` |
| `postgres-exporter` | PostgreSQL metrics | `9187` |
| `node-exporter` | Host metrics | `9100` |

## Start

```bash
cp .env.example .env    # add COHERE_API_KEY and GROQ_API_KEY
docker compose --env-file .env -f docker/docker-compose.yml up --build -d
curl http://localhost:8000/health/ready
```

Every service reads the repository's `.env`. The API gets all of it, with the database host set to
the `pgvector` service; the database, its exporter and Grafana get only the values they need.
`--env-file .env` is required: without it Compose looks for `docker/.env` and stops with a message
naming the missing setting.

On start the API container runs `alembic upgrade head` once (this also creates the `vector`
extension), then starts the workers. The first start takes about 40 seconds. Docker marks the API
healthy when `/health/ready` succeeds, and Nginx starts only after that.

The database starts empty. Load a catalogue as described in
[Catalogue ingestion](../docs/running.md#catalogue-ingestion), or restore a backup (below).

## Everyday commands

The same flags apply to every command: `docker compose --env-file .env -f docker/docker-compose.yml …`

| Command | What it does |
| --- | --- |
| `ps` | Service status and health. |
| `logs --tail=100 fastapi` | Recent API logs; use `pgvector` for the database. |
| `up -d --no-deps <service>` | Start or recreate one service without touching the others. Use it while an evaluation is running, so the database is not restarted. |
| `stop` | Stop everything and keep all data. |
| `down` | Remove the containers and keep the volumes. |
| `down -v` | Remove the containers **and delete the database, asset, Prometheus and Grafana volumes**. |

## Back up and restore the database

A named volume is not a backup: a Docker Desktop reset or update can remove it. Keep a dump outside
Docker.

```bash
# Back up
docker exec pgvector pg_dump -U postgres -Fc shopping_assistant > backups/shopping_assistant.dump

# Restore into a database with no tables yet: start only the database, restore, then the rest
docker compose --env-file .env -f docker/docker-compose.yml up -d pgvector
docker exec -i pgvector pg_restore -U postgres -d shopping_assistant --no-owner < backups/shopping_assistant.dump
docker compose --env-file .env -f docker/docker-compose.yml up --build -d
```

The API's migrations then apply only what is newer than the dump.

## Monitoring

- Grafana: <http://localhost:3000>, user `admin`, password `GRAFANA_ADMIN_PASSWORD` from `.env`
  (default `admin`). The Prometheus data source and the **Shopping Assistant: API and
  infrastructure** dashboard are provisioned at startup.
- Prometheus targets: <http://localhost:9090/targets>. All four jobs (`fastapi`, `postgres`,
  `node-exporter`, `prometheus`) should be `UP`.
- Health probes (`/health`, `/health/ready`) are not counted in the request metrics.

## Troubleshooting

1. **The API is unhealthy or restarting.** Read `logs --tail=100 fastapi`. The last line usually
   names the cause: a missing setting, an unreachable database, or a failed migration.
2. **"The pgvector extension is not installed in this database."** The migrations did not run
   against this database. The image runs them on start; locally, run
   `(cd src/models/db_schemes/shopping_assistant && uv run alembic upgrade head)`.
3. **"password authentication failed".** PostgreSQL keeps the password it was created with.
   Changing `POSTGRES_PASSWORD` in `.env` later does not change it inside an existing `pgvector`
   volume. Use the original password, or delete the volume (`down -v`, which deletes the data).
4. **Database connection timed out (GitHub Codespaces).** The API container restarts in a loop with
   ```
   connection to server at "pgvector" (...), port 5432 failed: Connection timed out
   ```
   while the database is reachable from the Codespace itself on `localhost:5432`.

   A Codespace shares its host's firewall, which has an older rule set that drops traffic between
   containers on a Compose network, and from containers to the internet (the API then cannot
   reach Groq, Cohere or Langfuse; DNS lookups fail). Credentials and subnets are not the cause.
   Allow both:
   ```bash
   sudo iptables-legacy -I DOCKER-USER -i br-+ -o br-+ -j ACCEPT
   sudo iptables-legacy -I DOCKER-USER -i br-+ ! -o br-+ -j ACCEPT
   sudo iptables-legacy -I DOCKER-USER -o br-+ -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
   ```
   The rules are lost when the Codespace stops, so run them again after each start.

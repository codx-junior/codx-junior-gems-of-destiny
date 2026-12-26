# API

Infinity serves a small JSON API from the same FastAPI process as the UI.
Requests and responses use JSON. All endpoints except `POST /api/auth/login`,
`GET /api/auth/me`, `/login`, and login assets require a valid session cookie.
Without configured accounts the API fails closed with `401`.

Interactive OpenAPI pages are intentionally disabled in this build. This file
and the Pydantic models in [`app/schemas.py`](../app/schemas.py) are the
contract.

## Run modes

The council, coalition, and tester endpoints accept an optional body:

```json
{ "mode": "auto" }
```

| Mode | Behavior |
| --- | --- |
| `auto` (default) | Best available: official provider, then the configured fallback provider, then the local drill engine. Mixed results are labelled hybrid. |
| `demo` | Drill only. No network fetch and no provider call. |
| `live` | Strict live. Every configured model must answer through a live route; failures are reported as expert errors rather than silently drilled. |

## Authentication

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/auth/login` | Body `{ "username": "...", "password": "..." }`. Sets the signed HttpOnly session cookie. |
| `POST` | `/api/auth/logout` | Clears the session cookie. |
| `GET` | `/api/auth/me` | Current user, role, and session expiry. |

Example:

```bash
curl -s -c cookies.txt http://127.0.0.1:8080/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<your-password>"}'

curl -s -b cookies.txt http://127.0.0.1:8080/api/overview
```

## Core resources

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness, version, and configured-model counts. No session required. |
| `GET` | `/api/overview` | Dashboard statistics, active signals, recent verdicts and coalition plans. |
| `GET` | `/api/models` | Public model roster with provider, lens, live state, and routes. Never returns key material. `/api/gems` is a compatibility alias. |
| `GET` | `/api/samples` | Security drill cases. |
| `GET` | `/api/coalition-meta` | Topic domains, intents, phases, and open-council drill samples. |
| `GET` / `POST` | `/api/incidents` | List / create a security incident. |
| `GET` / `PATCH` | `/api/incidents/{id}` | Incident detail with its latest run / change status. |
| `POST` | `/api/incidents/{id}/analyze` | Run the security council. Body `{ "mode": "auto" }`; returns the complete run. |
| `GET` | `/api/runs` | Recent security verdict summaries (`?limit=`). |
| `GET` | `/api/runs/{id}` | Full security run: routing, experts, fusion, and usage. |
| `GET` / `POST` | `/api/deliberations` | List / create an open-council topic. |
| `GET` | `/api/deliberations/{id}` | Topic with its latest coalition plan. |
| `POST` | `/api/deliberations/{id}/convene` | Run both coalition rounds. Body `{ "mode": "auto" }`; returns the plan. |
| `GET` | `/api/coalition-runs` | Recent coalition-plan summaries (`?limit=`). |
| `GET` | `/api/coalition-runs/{id}` | Full coalition plan: contributions, synthesis, and usage. |
| `GET` | `/api/tester/meta` | Tester kinds, scopes, and sample targets. |
| `GET` / `POST` | `/api/tester/targets` | List / create a tester target. |
| `GET` | `/api/tester/targets/{id}` | Target detail with its latest review. |
| `POST` | `/api/tester/targets/{id}/review` | Run a tester review. Body `{ "mode": "auto" }`; returns the report. |
| `GET` | `/api/tester/runs` | Recent tester report summaries (`?limit=`). |
| `GET` | `/api/tester/runs/{id}` | Full tester run: evidence, contributions, and synthesis. |

## Administration

All routes below require the `admin` role.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/admin/accounts` | Account overview and active session metadata. Passwords are never returned. |
| `GET` | `/api/admin/providers` | Provider key status, official endpoints, route metadata, and custom provider definitions. |
| `PUT` | `/api/admin/providers/{id}` | Save or replace a provider key. Refused when the matching environment variable is set. |
| `DELETE` | `/api/admin/providers/{id}` | Remove a saved provider key. |
| `POST` | `/api/admin/providers` | Add a custom provider definition. |
| `PUT` / `DELETE` | `/api/admin/providers/{id}/config` | Edit or remove a custom provider; built-ins are protected. |
| `GET` / `POST` | `/api/admin/models` | List built-in and custom models / add a custom model. |
| `PUT` / `DELETE` | `/api/admin/models/{id}` | Edit or remove a custom model; built-ins are protected. |

## Examples

Run a seeded security case in drill mode:

```bash
curl -s -b cookies.txt \
  -X POST http://127.0.0.1:8080/api/incidents/inc_seed_intrusion/analyze \
  -H 'Content-Type: application/json' \
  -d '{"mode":"demo"}'
```

Create an open topic and convene the coalition:

```bash
TOPIC_ID=$(curl -s -b cookies.txt http://127.0.0.1:8080/api/deliberations \
  -H 'Content-Type: application/json' \
  -d '{"title":"Should we rewrite our billing service?","domain":"engineering","intent":"decide","question":"We need to decide whether to rewrite or refactor. What is the best approach?"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["deliberation"]["id"])')

curl -s -b cookies.txt \
  -X POST "http://127.0.0.1:8080/api/deliberations/$TOPIC_ID/convene" \
  -H 'Content-Type: application/json' \
  -d '{"mode":"demo"}'
```

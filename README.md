# Gems of Destiny

**Seven minds. One defense.**  
A defensive-security **mixture of experts** that convenes seven frontier AI model families as one
council, weighs their specialised judgment, and hands a human one inspectable verdict.

Every gem keeps a permanent security lens. Every gem answers every incident. The router decides
how much each lens counts; the **fusion core** merges their findings, shows where they disagree,
and turns the result into a prioritized — never automatic — playbook.

The project runs out of the box with **no API keys** in a clearly labelled local drill mode. Add
provider keys to let individual gems answer with their real models.

![Gems of Destiny command deck](docs/screenshots/command-deck.png)

![A council record with a fused verdict and routing weights](docs/screenshots/council-record.png)

---

## The council

| Gem | Model family | Default model | Provider key | Permanent lens |
| --- | --- | --- | --- | --- |
| **Diamond** | OpenAI GPT | `gpt-5` | `OPENAI_API_KEY` | Incident command and attack-chain reasoning |
| **Sapphire** | Anthropic Claude | `claude-sonnet-4-5` | `ANTHROPIC_API_KEY` | Containment, policy, and reversible response |
| **Emerald** | Google Gemini | `gemini-2.5-pro` | `GEMINI_API_KEY` | OSINT, identity correlation, and supply chain |
| **Ruby** | DeepSeek | `deepseek-reasoner` | `DEEPSEEK_API_KEY` | Code, payload, and vulnerability analysis |
| **Topaz** | Mistral AI | `mistral-large-latest` | `MISTRAL_API_KEY` | Network telemetry and lateral movement |
| **Amethyst** | xAI Grok | `grok-4` | `XAI_API_KEY` | Adversary tradecraft and likely next moves |
| **Opal** | Meta Llama via Groq | `llama-3.3-70b-versatile` | `GROQ_API_KEY` | Privacy, evidence handling, and local intelligence |

Model names move quickly. Override any default with `GEMS_<ID>_MODEL`, e.g.
`GEMS_DIAMOND_MODEL=<current-gpt-model-id>` or `GEMS_OPAL_MODEL=<current-llama-model-id>`. All
live adapters use ordinary provider APIs and configurable base URLs.

## How it works

1. **Route.** The gate profiles the incident (kind, severity, data sensitivity) and computes a
   soft mixture over seven lenses. It never removes an expert. A small baseline keeps every gem
   in the room; the gem's own lens is squared so a network intrusion genuinely leans on the
   network specialist. High data sensitivity lifts Opal; critical severity lifts the response lens.
2. **Deliberate.** Every gem gets the same evidence and a defensive-only prompt. Output is forced
   into a strict schema: verdict, confidence, severity, attack stage, findings, indicators,
   defensive actions, reasoning, and caveats.
3. **Fuse.** Verdicts are chosen by weighted vote, not a headcount. Confidence is the
   model-weighted average discounted when the council is split. Findings and actions are
   deduplicated while preserving supporters. Severity and attack stage are weighted.
4. **Preserve dissent.** Any gem that reaches a different verdict is shown as a first-class
   disagreement — not averaged away.
5. **Decide.** The playbook is prioritized for a human. **Nothing is isolated, blocked, or
   executed by the application.**

For the exact formulas and data contracts, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What is in the box

| Layer | Where | Notes |
| --- | --- | --- |
| API + council engine | `app/` | FastAPI. Live provider adapters, local drill engine, MoE router, fusion core |
| Frontend | `web/` | Dependency-free vanilla JS SPA. No build step. |
| Seed content | `app/seed.py` | Six realistic signals and three historical verdicts on first run |
| Storage | `app/storage.py` | Two atomic JSON documents: incidents and council runs |
| Tests | `tests/` | 49 pytest cases: routing, fusion, API, parse/schema hardening, live fallback, all drill scenarios |
| Packaging | `Dockerfile`, `docker-compose.yaml` | codx-junior workspace with Traefik labels |
| Docs | `docs/` | Architecture and security model |

## Quick start

```bash
cd /shared/codx-junior-gems-of-destiny
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8080
# open http://127.0.0.1:8080/
```

No keys, no network, no database. On first start the app seeds `data/incidents.json` and
`data/runs.json`; delete `data/` to get the seed content back.

`./scripts/dev.sh` does the same thing and creates `.venv` / installs dependencies if needed.

Run the checks:

```bash
.venv/bin/pytest -q          # 49 passed
node --check web/app.js
```

## Going live

```bash
export OPENAI_API_KEY=...    # add any subset of the seven keys
# export ANTHROPIC_API_KEY=...
# export GEMINI_API_KEY=...
# export DEEPSEEK_API_KEY=...
# export MISTRAL_API_KEY=...
# export XAI_API_KEY=...
# export GROQ_API_KEY=...
.venv/bin/uvicorn app.main:app --reload --port 8080
```

The app reads the process environment. `.env.example` is a reference and can be copied to `.env`
for Docker Compose interpolation; for a local shell, export the key variables (or load them with
`set -a; source .env; set +a`) before starting uvicorn. Never commit a real `.env`.

The UI offers two modes:

- **Best available** (default) — use each gem's live model when its key exists, otherwise fall
  back to the drill engine. A run with a mix is labelled **Hybrid**. A failed live call falls back
  transparently, and the affected expert card says so.
- **Drill only** — never contact an external model provider.

The API also accepts `mode: "live"` for a strict live-only run: a missing key or provider failure
becomes an explicit expert error instead of a drill fallback.

Every expert card and every record is labelled **Live**, **Drill mode**, or **Hybrid**. Results
from the drill engine are synthetic reasoning written for the scenario; they are never presented
as live intelligence.

Optional runtime variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMS_DATA_DIR` | `./data` | Incident and run storage |
| `GEMS_DEMO_DELAY_MS` | `900` | Simulated deliberation delay in drill mode. Set `0` to disable. |
| `GEMS_REQUEST_TIMEOUT_S` | `45` | Live provider request timeout |
| `GEMS_<ID>_MODEL` | per gem | Override a model |
| `GEMS_<ID>_BASE_URL` | per gem | Override an OpenAI-compatible/Anthropic/Gemini base URL |

OpenAI-compatible base URLs can point at a gateway or an Ollama instance; the API key env for that
gem still controls whether the live path is considered configured. For example, point Diamond at a
gateway with `GEMS_OPENAI_BASE_URL=http://gateway:4000/v1`.

## The application

- **Command deck** — active signals, council roster, recent verdicts, and the seven-gem orbit.
- **Council chamber** — describe a signal or load a drill case, choose a mode, convene all seven
  gems, and watch the session progress.
- **Incident queue** — filter, search, open details, change status, reconvene the council, and
  jump to the latest verdict.
- **The seven gems** — each model family's lens, live/drill state, and capability profile.
- **Council record** — fused verdict, confidence/consensus rings, routing weights, merged
  findings, prioritized playbook, dissenting views, and every expert's full reasoning.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness and configured-gem count |
| `GET` | `/api/overview` | Dashboard stats, active signals, recent runs |
| `GET` | `/api/gems` | Public gem roster. Never returns key material. |
| `GET` | `/api/samples` | Drill cases for the form |
| `GET` / `POST` | `/api/incidents` | List / create an incident |
| `GET` / `PATCH` | `/api/incidents/{id}` | Detail with latest run / change status |
| `POST` | `/api/incidents/{id}/analyze` | Body `{ "mode": "auto" \| "demo" \| "live" }`; returns the complete council run |
| `GET` | `/api/runs` | Recent verdict summaries (`?limit=`) |
| `GET` | `/api/runs/{id}` | Full run: routing, experts, fusion, usage |

Example:

```bash
curl -s http://127.0.0.1:8080/api/incidents/inc_seed_intrusion/analyze \
  -H 'Content-Type: application/json' -d '{"mode":"demo"}' | python -m json.tool
```

Interactive API docs are disabled in this build; the endpoint table above covers the surface.

## Deploying as a workspace

```bash
docker compose up -d --build
# https://<CODX_JUNIOR_DOMAIN>/gems-of-destiny/
```

The compose file publishes through the existing `codx-junior-internal` Traefik network, strips the
`/gems-of-destiny` prefix, adds the trailing slash, and persists `/data` in the `gems-data` volume.
Provider keys are passed through from the shell/`.env`; model overrides can be added to the service
environment if needed.

The app has no user accounts of its own. Run it inside the codx-junior workspace/SSO boundary, not
directly on the public internet.

## Safety model

- **Defensive-only prompts.** Gems are told not to produce malware, exploit steps, persistence
  techniques, or attacks against any system.
- **Prompt-injection boundary.** Incident content is wrapped as untrusted evidence and explicitly
  excluded from instruction-following.
- **Human in the loop.** Recommendations are display-only. There is no tool executor, no network
  quarantine, no credential action, no endpoint control.
- **No fabricated enrichment.** Live prompts prohibit invented attribution and telemetry. The drill
  engine says so in its own caveats. It contains no real organization data.
- **Strict output validation.** Untrusted JSON is parsed, clamped, and coerced into the expert
  contract; malformed responses never reach fusion untouched.
- **Security headers.** CSP, `nosniff`, frame restrictions, and no-store API responses are applied.

Read [docs/SECURITY.md](docs/SECURITY.md) before exposing this to real incident data.

## Honest limits

This is a working prototype, not an autonomous SOC. It does **not** fetch external threat
intelligence, inspect binaries, query a SIEM, or run tools. Live quality depends entirely on the
configured providers. "All seven top models" is a roster choice, not a benchmark claim — model
names and rankings age quickly, which is why they are environment-configurable. The default JSON
store is single-process and has no authentication, rate limiting, or multi-tenancy; put it behind
the workspace boundary and back up `data/`.

Obvious next steps: SIEM/EDR ingest, an approval-gated action runner with an allow-list, per-org
RBAC and audit exports, real retrieval over local runbooks, and an evaluation harness that scores
fusion against labelled incidents.

## License

MIT — see [LICENSE](LICENSE).

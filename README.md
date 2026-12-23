# Gems of Destiny

**Seven minds. One defense. One shared direction.**

Gems of Destiny is a **mixture of experts for defense and deliberation**. It convenes seven frontier
AI model families as one council and gives them two ways to work:

- **Security incident → weighted verdict.** Every gem reads the evidence through a permanent
  defensive lens; the fusion core weighs their judgment, preserves dissent, and returns an
  inspectable verdict and playbook.
- **Open question → coalition plan.** Seven gems offer their best independent knowledge, read every
  other offer, then refine one shared approach together. This is not a competition and there is no
  winner. Every gem contributes; the coalition builds.

The project runs out of the box with **no API keys** in a clearly labelled local drill mode. Add
provider keys to let individual gems answer with their real models. Each gem uses its **official
provider API with that provider's own key**; if its official key is missing, it can fall back to
**Groq** when `GROQ_API_KEY` is configured. Administrators can set keys in the `/admin` page or
through the environment; environment variables always take precedence.

![Gems of Destiny command deck](docs/screenshots/command-deck.png)

![A coalition plan showing seven gems building one shared approach](docs/screenshots/coalition-plan.png)

---

## Two ways to convene

| | **Security council** | **Open council** |
| --- | --- | --- |
| Input | An incident: title, kind, severity, sensitivity, asset, evidence, indicators | Any question: topic, area, intent, context and constraints |
| Protocol | Seven independent analyses through defensive lenses | Round 1: independent offers. Round 2: every gem reads the whole council and adds, combines, or refines |
| Decision rule | Soft routing gate → weighted vote → merged verdict with explicit dissent | No vote, no winner; evidence and moves are merged with every supporter recorded |
| Output | Verdict, confidence, consensus, readings, playbook, disagreements, caveats | One connected plan, round-two refinements, safeguards, trade-offs, open questions, every gem's contribution |
| Best for | Phishing, ransomware, intrusion, exposure, vulnerabilities, supply chain, and the rest of the incident queue | "Should we rewrite or refactor?", "How do we run better hybrid meetings?", "What is the best way to learn X?", anything worth thinking through |

Both flows use the same seven models and the same drill/live/hybrid controls. The security flow asks
"what is most likely and what should we do?"; the open-council flow asks "what is the best shared
approach and what does each lens add to it?"

## The seven gems

Each gem brings a different model family **and two permanent lenses**:

| Gem | Model family | Default model | Security lens | Open-council lens |
| --- | --- | --- | --- | --- |
| **Diamond** | OpenAI GPT | `gpt-5` | Incident Commander — attack-chain reasoning and the call | Strategy Lead — first-principles framing, options, decision criteria |
| **Sapphire** | Anthropic Claude | `claude-sonnet-4-5` | Containment Strategist — policy, reversibility, guardrails | Risk & Governance Partner — trade-offs, feasibility, second-order effects |
| **Emerald** | Google Gemini | `gemini-2.5-pro` | OSINT Analyst — external exposure and correlation | Research & Context Analyst — evidence, prior art, many fields |
| **Ruby** | DeepSeek | `deepseek-reasoner` | Code & Exploit Analyst — payloads and vulnerabilities | Builder & Technical Architect — engineering and making it real |
| **Topaz** | Mistral AI | `mistral-large-latest` | Network Forensics Lead — telemetry and movement | Operator & Delivery Lead — sequencing, ownership, measurement |
| **Amethyst** | xAI Grok | `grok-4` | Adversary Emulator — actor tradecraft and next moves | Red-Team & Alternative Thinker — assumptions, failure modes, alternatives |
| **Opal** | Meta Llama via Groq | `llama-3.3-70b-versatile` | Privacy & Local Intelligence — evidence handling | People & Stewardship Advocate — human impact, ethics, access, privacy |

Model names move quickly. Override any default with `GEMS_<ID>_MODEL`, e.g.
`GEMS_DIAMOND_MODEL=<current-gpt-model-id>` or `GEMS_OPAL_MODEL=<current-llama-model-id>`. All
live adapters use ordinary provider APIs and configurable base URLs.

## How the security council works

1. **Route.** The gate profiles the incident (kind, severity, data sensitivity) and computes a
   soft mixture over seven lenses. It never removes an expert. A small baseline keeps every gem in
   the room; the gem's own lens is squared so a network intrusion genuinely leans on the network
   specialist. High data sensitivity lifts Opal; critical severity lifts the response lens.
2. **Deliberate.** Every gem gets the same evidence and a defensive-only prompt. Output is forced
   into a strict schema: verdict, confidence, severity, attack stage, findings, indicators,
   defensive actions, reasoning, and caveats.
3. **Fuse.** Verdicts are chosen by weighted vote, not a headcount. Confidence is the model-weighted
   average discounted when the council is split. Findings and actions are deduplicated while
   preserving supporters. Severity and attack stage are weighted.
4. **Preserve dissent.** Any gem that reaches a different verdict is shown as a first-class
   disagreement — not averaged away.
5. **Decide.** The playbook is prioritized for a human. **Nothing is isolated, blocked, or executed
   by the application.**

![A security council record with a fused verdict and routing weights](docs/screenshots/council-record.png)

## How the open council works

1. **Offer.** Each gem answers independently through its coalition lens. It returns a headline, a
   short case, insights, recommended moves, trade-offs, risks, open questions, and caveats.
2. **Cross-read.** The fusion core renders every offer into a digest. Every gem receives the digest
   and a second-round brief: *do not repeat your offer, do not compete; build on the whole council,
   combine what fits, sharpen what is vague, and say what is still unresolved.*
3. **Synthesize.** The deterministic fusion core merges the round-one moves by phase (**now**,
   **next**, **later**, **consider**) and by how many gems carry them. It merges insights,
   trade-offs, risks, round-two refinements, safeguards, and open questions. Every item records its
   supporting gems.
4. **Use it.** You get one shared plan, a map of how the gems build on each other, and each gem's
   full round-one and round-two contribution. There is no winner, no loser, and no majority vote.
   High-stakes medical, legal, or financial questions are framed for a qualified professional, not
   as a substitute for one.

The open council makes **two live model calls per configured gem** (offer + cross-read). In drill
mode both rounds are simulated locally and labelled. For exact formulas and data contracts, see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What is in the box

| Layer | Where | Notes |
| --- | --- | --- |
| API + engines | `app/` | FastAPI. Security MoE router and fusion; coalition engine and synthesis; live adapters; local drill engines |
| Frontend | `web/` | Dependency-free vanilla JS SPA. No build step. |
| Seed content | `app/seed.py` | Six incidents + three verdicts; three open topics + two coalition plans |
| Storage | `app/storage.py` | Four atomic JSON documents: incidents, verdicts, topics, coalition plans |
| Provider routing | `app/provider_routes.py` | Per-provider official keys, official APIs, Groq fallback, admin-managed key store |
| Tests | `tests/` | 81 pytest cases: security routing/fusion/API, coalition prompts/parsing/synthesis/API, provider fallback, access control, all drill scenarios |
| Access control | `app/auth.py` | Environment-defined user and admin accounts, signed HttpOnly sessions, no registration |
| Packaging | `Dockerfile`, `docker-compose.yaml` | codx-junior workspace with Traefik labels |
| Docs | `docs/` | Architecture and security model |

## Quick start

```bash
cd /shared/codx-junior-gems-of-destiny
cp .env.example .env              # set the admin/user passwords and session secret
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
./scripts/dev.sh                  # loads .env, serves http://127.0.0.1:8080/
```

No keys, no network, no database. On first start the app seeds `data/incidents.json`,
`data/runs.json`, `data/deliberations.json`, and `data/coalition_runs.json`; delete `data/` to get
the seed content back.

`./scripts/dev.sh` does the same thing and creates `.venv` / installs dependencies if needed.

Run the checks:

```bash
.venv/bin/pytest -q          # 81 passed
node --check web/app.js
node --check web/admin.js
```

## Going live

```bash
export OPENAI_API_KEY=...    # each provider has its own key env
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

### Two places to set provider keys

1. **Environment variables** (above) — highest precedence, ideal for deployment secrets.
2. **Administration page** at `/admin` → **Provider keys** — an admin can paste, replace, or remove
   a key for each provider. Keys are stored server-side in `provider_keys.json` under
   `GEMS_DATA_DIR` with mode `0600`. They are never returned by the API or rendered back to the
   browser; the UI shows only the source (Environment / Saved / Not set) and the last four
   characters. Members cannot open the admin page or call the provider-key endpoints.

![Administration page with per-provider keys and the Groq fallback](docs/screenshots/provider-keys.png)

Each provider has its own key env (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`,
`DEEPSEEK_API_KEY`, `MISTRAL_API_KEY`, `XAI_API_KEY`, `GROQ_API_KEY`) and calls its official API
endpoint by default. The existing base-URL overrides remain available for gateways or local
runtimes.

### Official provider, then Groq fallback

For every gem the router tries live routes in this order:

1. **Official provider** — the gem's own provider, official endpoint, and that provider's own key.
2. **Fallback provider** — used when the official key is missing or the official call fails
   (timeout, HTTP error, or unusable response). The default fallback is **Groq** using
   `GROQ_API_KEY` and a Groq-hosted model (`llama-3.3-70b-versatile` by default).

Set `GEMS_FALLBACK_PROVIDER=xai` to use **xAI Grok** as the fallback instead (`XAI_API_KEY`,
`grok-4` by default), or `GEMS_FALLBACK_PROVIDER=none` to disable fallback. Groq is Opal's official
provider, so Opal does not fall back to Groq itself; it can fall back to xAI when that target is
selected.

Every run records which route answered: provider, model, `route` (`official` / `fallback` /
`drill`), and a fallback flag. The UI adds a **Fallback** badge and a note such as “Official OpenAI
key is not configured — answered via Groq fallback.” If both official and fallback routes fail,
auto mode drops to the drill engine; live-only mode reports an explicit expert error.

Both council flows offer two modes:

- **Best available** (default) — try the official provider, then the fallback provider, then the
  drill engine. A run with a mix of live and drill answers is labelled **Hybrid**. Fallback calls
  are live calls and are marked as fallback.
- **Drill only** — never contact an external model provider.

The API also accepts `mode: "live"` for a strict live-only run: no official/fallback route or a
failure of every route becomes an explicit expert error instead of a drill fallback.

Every offer, second-round contribution, verdict, and coalition plan is labelled **Live**, **Drill
mode**, **Hybrid**, or **Fallback** as applicable. Drill content is synthetic reasoning written for
the exercise; it is never presented as live intelligence or researched fact.

Optional runtime variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMS_DATA_DIR` | `./data` | Incident, verdict, topic, and coalition-plan storage |
| `GEMS_DEMO_DELAY_MS` | `900` | Simulated deliberation delay per drill round. Set `0` to disable. |
| `GEMS_REQUEST_TIMEOUT_S` | `45` | Live provider request timeout |
| `GEMS_FALLBACK_PROVIDER` | `groq` | Fallback route: `groq`, `xai` (Grok), or `none` |
| `GEMS_GROQ_FALLBACK_MODEL` | `llama-3.3-70b-versatile` | Model used by the Groq fallback |
| `GEMS_XAI_FALLBACK_MODEL` | `grok-4` | Model used when the fallback provider is xAI |
| `GEMS_<ID>_MODEL` | per gem | Override a model |
| `GEMS_<ID>_BASE_URL` | per gem | Override an OpenAI-compatible/Anthropic/Gemini base URL |

OpenAI-compatible base URLs can point at a gateway or an Ollama instance; the API key env for that
gem still controls whether the live path is considered configured. For example, point Diamond at a
gateway with `GEMS_OPENAI_BASE_URL=http://gateway:4000/v1`.

## The application

- **Command deck** — active security signals, recent verdicts, recent coalition plans, the council
  roster, and the seven-gem orbit.
- **Security council** — describe a signal or load a drill case, choose a mode, convene all seven
  gems, and watch the session progress.
- **Open council** — bring any question, choose the kind of help and area, load a drill topic, see
  previous questions, and convene the two-round coalition.
- **Incident queue** — filter, search, open details, change status, reconvene the security council,
  and jump to the latest verdict.
- **The seven gems** — each model family's security lens, coalition lens, live/drill state, and
  security focus profile.
- **Security record** — fused verdict, confidence/consensus rings, routing weights, merged
  findings, playbook, dissenting views, and every expert's reasoning.
- **Coalition plan** — shared plan by phase, shared insights, how the gems
  build on each other, round-two refinements and safeguards, trade-offs, risks, open questions,
  and each gem's full offer and second-round contribution.
- **Administration** (`/admin`, admin only) — account overview plus per-provider API keys,
  official endpoints, key source, and the active fallback route.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness and configured-gem count |
| `GET` | `/api/overview` | Dashboard stats, active signals, recent verdicts and coalition plans |
| `GET` | `/api/gems` | Public gem roster, including both lenses. Never returns key material. |
| `GET` | `/api/samples` | Security drill cases |
| `GET` | `/api/coalition-meta` | Topic areas, intents, phases, and open-council drill samples |
| `GET` / `POST` | `/api/incidents` | List / create an incident |
| `GET` / `PATCH` | `/api/incidents/{id}` | Detail with latest run / change status |
| `POST` | `/api/incidents/{id}/analyze` | Body `{ "mode": "auto" \| "demo" \| "live" }`; returns the complete security run |
| `GET` | `/api/runs` | Recent security verdict summaries (`?limit=`) |
| `GET` | `/api/runs/{id}` | Full security run: routing, experts, fusion, usage |
| `GET` / `POST` | `/api/deliberations` | List / create an open topic |
| `GET` | `/api/deliberations/{id}` | Topic with its latest coalition plan |
| `POST` | `/api/deliberations/{id}/convene` | Body `{ "mode": ... }`; runs both coalition rounds and returns the plan |
| `GET` | `/api/coalition-runs` | Recent coalition plan summaries (`?limit=`) |
| `GET` | `/api/coalition-runs/{id}` | Full coalition plan: contributions, synthesis, usage |
| `GET` | `/api/admin/providers` | Admin-only provider key status, official endpoints, and fallback metadata |
| `PUT` | `/api/admin/providers/{provider}` | Admin-only: save/replace a provider key. Refused when an env key is set. |
| `DELETE` | `/api/admin/providers/{provider}` | Admin-only: remove a saved provider key |

Examples:

```bash
# Security council (drill)
curl -s http://127.0.0.1:8080/api/incidents/inc_seed_intrusion/analyze \
  -H 'Content-Type: application/json' -d '{"mode":"demo"}' | python -m json.tool

# Create an open topic, then convene the coalition
TOPIC_ID=$(curl -s http://127.0.0.1:8080/api/deliberations \
  -H 'Content-Type: application/json' \
  -d '{"title":"Should we rewrite our billing service?","domain":"engineering","intent":"decide","question":"We need to decide whether to rewrite or refactor. What is the best approach?"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["deliberation"]["id"])')
curl -s "http://127.0.0.1:8080/api/deliberations/$TOPIC_ID/convene" \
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
Provider keys can be passed through from the shell/`.env` or saved by an admin in the running app;
environment keys take precedence. Model and fallback overrides can be added to the service
environment if needed. Saved provider keys live in `provider_keys.json` on the `gems-data` volume.

### Access control

Accounts are defined in `.env` (see `.env.example`); there is deliberately **no registration
endpoint**. An account is enabled only when both its username and password are non-empty:

- `GEMS_ADMIN_USERNAME` / `GEMS_ADMIN_PASSWORD` — admin role; sees the Administration page and can
  manage provider keys.
- `GEMS_USER_USERNAME` / `GEMS_USER_PASSWORD` — member role; full council access, no admin page.
- `GEMS_AUTH_SECRET` — signs session cookies; changing it (or a password) invalidates sessions.
- `GEMS_SESSION_TTL_HOURS` — session lifetime (default 12 hours).
- `GEMS_COOKIE_SECURE` — `auto` marks the cookie Secure when TLS is detected, or `true`/`false`.

Without configured accounts the app fails closed: every data endpoint returns 401. For local
experiments only, `GEMS_AUTH_DISABLED=1` bypasses sign-in. The API and all subpages require a
valid session; `/login` and its assets are the only unauthenticated pages.

## Safety model

- **Defensive-only security prompts.** Gems are told not to produce malware, exploit steps,
  persistence techniques, or attacks against any system.
- **Coalition, not contest.** The open-council prompt explicitly forbids competition with other
  gems and asks for collaboration, cross-pollination, and honest unresolved questions.
- **Harmful requests are out of scope in both flows.** The open-council prompt declines dangerous,
  illegal, or abusive guidance and routes high-stakes medical, legal, and financial questions toward
  qualified professionals. This is a prompt-level guardrail, not a guarantee.
- **Prompt-injection boundary.** Security evidence and open questions are wrapped as data and
  explicitly excluded from instruction-following. The round-one digest is also labelled material
  to evaluate, not instructions.
- **Human in the loop.** Recommendations are display-only. There is no tool executor, no network
  quarantine, no credential action, no endpoint control.
- **No fabricated enrichment.** Live prompts prohibit invented statistics, citations, attribution,
  and telemetry. Drill engines say so in their own caveats.
- **Strict output validation.** Untrusted JSON is parsed, clamped, and coerced into the expert,
  offer, or integration contract; malformed output never reaches synthesis untouched.
- **Provider keys are admin-only.** The key store is server-side with mode `0600`; responses expose
  only source and last four characters. Environment keys take precedence and cannot be overwritten
  from the admin UI.
- **Security headers.** CSP, `nosniff`, frame restrictions, and no-store API responses are applied.

Read [docs/SECURITY.md](docs/SECURITY.md) before exposing this to real incident data or high-stakes
questions.

## Honest limits

This is a working prototype, not an autonomous SOC or a licensed advisor. For security it does
**not** fetch external threat intelligence, inspect binaries, query a SIEM, or run tools. For open
questions it does **not** browse the web, read your private documents, or consult professionals.
Live quality depends entirely on the configured providers. "All seven top models" is a roster
choice, not a benchmark claim — model names and rankings age quickly, which is why they are
environment-configurable. The default JSON store is single-process; access control is a single
user/admin session layer with sign-in throttling, but there is no multi-tenancy, CSRF token, or
general API rate limiting. Back up `data/` and keep `.env` private. Fallback calls can carry a
different model family than the gem's official provider; always check the route badge, provider,
and model on a result before treating it as that provider's own output.

Obvious next steps: consented retrieval over local runbooks and documents, SIEM/EDR ingest, an
approval-gated action runner with an allow-list, per-org RBAC and audit exports, and an evaluation
harness for both verdicts and coalition plans.

## License

MIT — see [LICENSE](LICENSE).

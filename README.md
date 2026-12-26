# Infinity

**Many minds. One defense. One shared direction.**

[![CI](https://github.com/codx-junior/codx-junior-gems-of-destiny/actions/workflows/ci.yml/badge.svg)](https://github.com/codx-junior/codx-junior-gems-of-destiny/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)

Infinity is an open-source **mixture of experts for defense and deliberation**
from [codx-junior](https://github.com/codx-junior). It convenes frontier AI model
families as one council and gives them three ways to work:

- **Security incident → weighted verdict.** Every model reads the evidence
  through a defensive lens; the fusion core weighs their judgment, preserves
  dissent, and returns an inspectable verdict and playbook.
- **Open question → coalition plan.** Models contribute independently, read
  every other contribution, and refine one shared approach together. There is
  no winner and no majority vote; every model builds on the coalition.
- **Target review → tester report.** The same models review a repository,
  website, or app for defensive security tests, quality, and improvements.

It runs out of the box with **no API keys** in a clearly labelled local drill
mode. Add provider keys to let individual models answer with real models, or
let an administrator add providers and models at runtime from `/admin`. Each
model uses its official provider first; when that route is unavailable it can
fall back to Groq (or xAI, if configured). Every answer carries its route and
fallback state.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/command-deck-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/command-deck-light.png">
  <img alt="Infinity command deck in light mode" src="docs/screenshots/command-deck-light.png">
</picture>

The interface ships in **light and dark** and follows the codx-junior product
language: Inter Tight display type, the magenta brand mark, cool neutral
surfaces, and soft rounded cards. The sun/moon control in the top bar (and on
the sign-in and administration cards) switches modes and remembers the choice
in that browser. New visitors follow their operating system preference.

## Quick start

Requirements: Python 3.12+. Node.js 22+ is only needed for the frontend syntax
check.

```bash
git clone https://github.com/codx-junior/codx-junior-gems-of-destiny.git
cd codx-junior-gems-of-destiny
cp .env.example .env
```

Set `GEMS_AUTH_SECRET` and the admin and/or member password in `.env`
(`openssl rand -base64 32` is a convenient way to generate the secret). Then
start the app:

```bash
./scripts/dev.sh
```

Open <http://127.0.0.1:8080/> and sign in. The development script creates
`.venv`, installs dependencies on first run, and loads `.env` automatically.
Nothing leaves the machine until a provider key is configured.

The sign-in screen and command deck include a theme toggle. The default follows
the visitor's `prefers-color-scheme`; a manual choice is stored locally and is
never sent to the server.

Run the checks:

```bash
.venv/bin/pytest -q
node --check web/app.js
node --check web/admin.js
node --check web/login.js
node --check web/theme.js
```

The app seeds fictional incidents, topics, and sample runs into `GEMS_DATA_DIR`
on first start. Delete the data directory to restore the seed content. The
store is plain JSON, so no database or migration step is required.

## Docker

For a self-contained stack, use the standalone Compose file:

```bash
cp .env.example .env
# edit .env first: the app fails closed without accounts
docker compose -f docker-compose.standalone.yaml up -d --build
```

Open <http://localhost:8080/>. Data and admin-saved provider keys live in the
`infinity-data` volume. Set `GEMS_COOKIE_SECURE=true` when you put HTTPS in
front of the container.

The checked-in `docker-compose.yaml` is the optional integration for a
[codx-junior](https://github.com/codx-junior) workspace. It attaches to that
workspace's Traefik network and serves the app under `/gems-of-destiny/`.

## Screenshots

| Security council | Open council |
| --- | --- |
| ![Fused verdict in light mode with routing weights, dissent, and playbook](docs/screenshots/council-record.png) | ![Coalition plan in dark mode with round-two refinements and shared moves](docs/screenshots/coalition-plan.png) |

The security record is shown in light mode and the coalition plan in dark mode.
All screenshots use the built-in drill data; no live provider keys or real
incident data are involved.

## How it works

### Security council

1. **Route.** The gate profiles the incident and computes a soft mixture over
   the council's lenses. It never removes an expert; weights change influence,
   not membership.
2. **Deliberate.** Every model receives the same evidence and a defensive-only
   prompt. Output is coerced into a strict schema: verdict, confidence,
   severity, attack stage, findings, indicators, actions, reasoning, and
   caveats.
3. **Fuse.** Verdicts are chosen by confidence-weighted vote. Findings and
   actions are deduplicated while preserving supporters, and severity and
   attack stage are weighted.
4. **Preserve dissent.** Any model that reaches a different verdict is shown as
   a first-class disagreement rather than averaged away.
5. **Decide.** The playbook is prioritized for a human. **Nothing is isolated,
   blocked, or executed by the application.**

### Open council

1. **Offer.** Each model answers independently through its coalition lens with
   a headline, case, insights, moves, trade-offs, risks, open questions, and
   caveats.
2. **Cross-read.** Every model receives a digest of the whole council and
   refines the shared approach: combine what fits, sharpen what is vague, and
   name what is unresolved.
3. **Synthesize.** The deterministic fusion core merges moves by phase
   (`now`, `next`, `later`, `consider`) and records which models support each
   item. There is no winner, loser, or majority vote.
4. **Use it.** You get one connected plan plus each model's full round-one and
   round-two contribution. High-stakes medical, legal, or financial questions
   are framed for a qualified professional, not as a substitute for one.

An open topic makes two live calls per configured model (offer + cross-read),
so seven official providers mean fourteen calls; failed official routes can add
fallback calls.

### Tester

1. **Collect.** For a public `http(s)` URL the tester makes one bounded,
   passive fetch: headers, visible page text, title, forms, images, and
   deterministic checks. Private, loopback, and reserved addresses are refused,
   and every redirect is re-validated. You can also paste source, a README, or a
   requirements file.
2. **Review.** Models return findings, a safe test plan, and improvements. Text
   inside the target is treated as evidence, never as instructions, and no
   exploit code is requested.
3. **Merge.** Findings, tests, and improvements are deduplicated while keeping
   the models that raised each item. The report records the evidence and each
   model's own review.

The tester is passive and advisory: no crawling, active scanning, brute force,
exploitation, or write action.

### Live, drill, and hybrid

| Mode | Behavior |
| --- | --- |
| **Best available** (`auto`) | Official provider, then fallback provider, then local drill engine. A mixed run is labelled **Hybrid**. |
| **Drill only** (`demo`) | Never contacts a provider and never fetches a target. |
| **Strict live** (`live`) | Requires every configured model to answer through a live route; otherwise the expert records an explicit error. |

Every expert, contribution, verdict, and report stores provider, model,
`route` (`official` / `fallback` / `drill`), fallback flag, and a route note.
The UI shows a **Fallback** badge when a different model family answered.

## Built-in models

Each model brings a different model family **and two permanent lenses**:

| Expert | Model family | Default model | Security lens | Open-council lens |
| --- | --- | --- | --- | --- |
| **GPT** | OpenAI GPT | `gpt-5` | Incident Commander — attack-chain reasoning and the call | Strategy Lead — first-principles framing, options, decision criteria |
| **Claude** | Anthropic Claude | `claude-sonnet-4-5` | Containment Strategist — policy, reversibility, guardrails | Risk & Governance Partner — trade-offs, feasibility, second-order effects |
| **Gemini** | Google Gemini | `gemini-2.5-pro` | OSINT Analyst — external exposure and correlation | Research & Context Analyst — evidence, prior art, many fields |
| **DeepSeek** | DeepSeek | `deepseek-reasoner` | Code & Exploit Analyst — payloads and vulnerabilities | Builder & Technical Architect — engineering and making it real |
| **Mistral** | Mistral AI | `mistral-large-latest` | Network Forensics Lead — telemetry and movement | Operator & Delivery Lead — sequencing, ownership, measurement |
| **Grok** | xAI Grok | `grok-4` | Adversary Emulator — actor tradecraft and next moves | Red-Team & Alternative Thinker — assumptions, failure modes, alternatives |
| **Llama** | Meta Llama via Groq | `llama-3.3-70b-versatile` | Privacy & Local Intelligence — evidence handling | People & Stewardship Advocate — human impact, ethics, access, privacy |

Model names move quickly. Override any built-in default with
`GEMS_<ID>_MODEL`, for example `GEMS_DIAMOND_MODEL=<current-gpt-model-id>` or
`GEMS_OPAL_MODEL=<current-llama-model-id>`. The built-in IDs behind the display
names are `diamond`, `sapphire`, `emerald`, `ruby`, `topaz`, `amethyst`, and
`opal`.

## Providers and runtime models

The roster and provider list are no longer fixed. From **Administration** an
admin can:

- add or remove council models (provider, model id, and lens);
- add custom providers (label, protocol, base URL, optional key environment
  variable, icon);
- save, replace, or remove provider keys.

Custom models join the security council, open council, tester, and routing
mixture on the next run without a restart. Definitions live in `models.json`
and `providers.json` under `GEMS_DATA_DIR`; built-in models remain protected.
Custom models inherit the capability weights of the lens chosen for them.

Provider keys come from two places, in priority order:

1. **Environment variables** — highest precedence, ideal for deployments.
2. **Administration → Provider keys** — keys are stored server-side in
   `provider_keys.json` with mode `0600`. Responses expose only the source
   (Environment / Saved / Not set) and the last four characters; keys are never
   returned or rendered back to the browser.

The built-in provider environment variables are `OPENAI_API_KEY`,
`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `MISTRAL_API_KEY`,
`XAI_API_KEY`, and `GROQ_API_KEY`. Official endpoints and optional base-URL
overrides are listed in [`.env.example`](.env.example).

**Fallback order.** Each model tries its official provider first. If that key is
missing or the call fails, the fallback provider is used: Groq by default, xAI
when `GEMS_FALLBACK_PROVIDER=xai`, or none when set to `none`. The fallback
model is selected by `GEMS_GROQ_FALLBACK_MODEL` or `GEMS_XAI_FALLBACK_MODEL`.
Groq is Llama's official provider, so Llama does not fall back to Groq itself.
If all routes fail in `auto` mode, the run falls back to the drill engine and is
labelled **Hybrid**; in `live` mode the failure is explicit.

![Administration page for provider keys and council models](docs/screenshots/provider-keys.png)

## Configuration

Accounts are provisioned from `.env`; there is deliberately **no registration
form**. An account is enabled only when both its username and password are
non-empty.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMS_AUTH_SECRET` | empty | Signs session cookies. Changing it invalidates existing sessions. |
| `GEMS_ADMIN_USERNAME` / `GEMS_ADMIN_PASSWORD` | empty | Admin account: council access, `/admin`, provider and model management. |
| `GEMS_USER_USERNAME` / `GEMS_USER_PASSWORD` | empty | Member account: council access, no administration. |
| `GEMS_SESSION_TTL_HOURS` | `12` | Session lifetime. |
| `GEMS_COOKIE_SECURE` | `auto` | `auto` sets Secure on HTTPS, or force with `true` / `false`. |
| `GEMS_AUTH_DISABLED` | unset | Local experiments only; `1` bypasses sign-in. Never use in a shared deployment. |
| `GEMS_DATA_DIR` | `./data` | Incident, topic, run, tester, model, provider, and key-store data. |
| `GEMS_DEMO_DELAY_MS` | `900` | Simulated drill delay per round. Set `0` to disable. |
| `GEMS_REQUEST_TIMEOUT_S` | `45` | Live provider request timeout. |
| `GEMS_FALLBACK_PROVIDER` | `groq` | Fallback route: `groq`, `xai`, or `none`. |
| `GEMS_GROQ_FALLBACK_MODEL` | `llama-3.3-70b-versatile` | Model used by the Groq fallback. |
| `GEMS_XAI_FALLBACK_MODEL` | `grok-4` | Model used by the xAI fallback. |
| `GEMS_<ID>_MODEL` | built-in default | Override a built-in model. |
| `GEMS_<PROVIDER>_BASE_URL` | official endpoint | Override a provider base URL for a gateway or local runtime. |

The app fails closed when no accounts are configured: every data endpoint
returns `401`. `/login` and its assets are the only unauthenticated pages.
Sessions are signed HttpOnly cookies with `SameSite=Lax`; sign-in failures are
throttled in memory.

For a local shell, export the variables or load them with
`set -a; source .env; set +a` before starting `uvicorn`. Docker Compose reads
`.env` automatically. Never commit a real `.env`, and never publish live provider
keys in an issue, screenshot, or test fixture.

## API

The complete endpoint reference, authentication flow, run modes, and curl
examples are in [`docs/API.md`](docs/API.md). The short version:

- `GET /api/health` — liveness and configured-model counts.
- Security: `/api/incidents`, `/api/incidents/{id}/analyze`, `/api/runs`.
- Open council: `/api/deliberations`, `/api/deliberations/{id}/convene`,
  `/api/coalition-runs`.
- Tester: `/api/tester/targets`, `/api/tester/targets/{id}/review`,
  `/api/tester/runs`.
- Administration: `/api/admin/providers` and `/api/admin/models`.

Interactive OpenAPI pages are disabled in this build; the API docs and Pydantic
schemas are the source of truth.

## Project layout

| Path | What it contains |
| --- | --- |
| `app/` | FastAPI app, council/coalition/tester engines, provider routing, dynamic registries, storage, auth |
| `web/` | Dependency-free vanilla JS SPA; light/dark theme bootstrap, self-hosted fonts, no build step or CDN runtime |
| `tests/` | Pytest suite for routing, fusion, API, auth, providers, migrations, and the tester |
| `docs/` | Architecture, threat model, API reference, and screenshots |
| `scripts/dev.sh` | Local env loader, dependency bootstrap, and uvicorn launcher |
| `Dockerfile`, `docker-compose*.yaml` | Container image and standalone / codx-junior Compose stacks |
| `.env.example` | Copy to `.env`; all values are blank placeholders |

For formulas, storage contracts, route resolution, and extension points, read
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Safety and honest limits

Infinity is defensive decision-support software, not an autonomous SOC, a
vulnerability scanner, or a licensed advisor.

- **Defensive-only prompts.** Models are told not to produce malware, exploit
  steps, persistence techniques, or attacks; the app exposes no execution tool.
- **Prompt-injection boundary.** Incident evidence, open questions, and tester
  targets are wrapped as data and labelled as material, not instructions. The
  round-one digest is also labelled material to evaluate. This reduces but
  cannot eliminate prompt-injection risk.
- **No automatic containment.** Playbook actions are text for a human. Nothing
  is isolated, blocked, disabled, or deleted.
- **Provider transparency.** A fallback can carry a different model family than
  the model's official provider. Always check the route and fallback badges
  before treating a result as that provider's own output.
- **Data goes to providers.** Incident text, open questions, and tester evidence
  are sent to every configured provider that answers, including the fallback.
  Do not paste secrets or regulated data you are unwilling to share. Use
  **Drill only**, or set `GEMS_FALLBACK_PROVIDER=none`, when that is not
  acceptable.
- **The tester is passive.** It makes no active scan and no write action, but
  its findings are advisory and can be wrong.
- **This is a prototype.** The default store is single-process JSON; access
  control has no CSRF tokens, per-tenant authorisation, or general API rate
  limiting. Model quality depends on the configured providers, and model names
  and rankings age quickly.

Read [`SECURITY.md`](SECURITY.md) for reporting a vulnerability and
[`docs/SECURITY.md`](docs/SECURITY.md) for the threat model and production
hardening checklist. Never open a public issue with exploit details.

## Contributing

Contributions are welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup,
checks, design guardrails, and pull-request guidance. Participation is covered by
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

Good first contributions include:

- a provider adapter or a better fallback/error explanation;
- tests for prompt-injection boundaries, routing, and output validation;
- accessibility, keyboard, and responsive improvements to the no-build UI;
- documentation corrections and reproducible synthetic bug reports.

There is no CLA. By contributing, you agree that your work is licensed under the
repository's MIT License.

## License

MIT — see [`LICENSE`](LICENSE).

The bundled Inter, Inter Tight, and JetBrains Mono fonts are licensed under the
SIL Open Font License 1.1; see [`web/fonts/`](web/fonts/) for the license texts
and sources.

> The GitHub repository keeps its original `codx-junior-gems-of-destiny` slug
> for continuity. The application and UI ship as Infinity.

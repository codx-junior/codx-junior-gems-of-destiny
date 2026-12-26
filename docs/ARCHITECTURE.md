# Architecture

Infinity is a small, deliberately inspectable system. The important design decision is that
the **council layer is not a black box**: routing, validation, fusion, and failure handling are
deterministic code around the model calls.

There are three deterministic paths around one shared model registry:

- **security council** — soft-gate routing → independent defensive analyses → weighted vote and
  evidence fusion → verdict + playbook;
- **open council** — round-one offers → digest → round-two cross-read → deterministic coalition
  synthesis → one shared plan;
- **tester** — passive evidence collection → independent reviews → deterministic merge into
  findings, a safe test plan, and improvements.

```text
incident JSON
     │
     ▼
┌──────────────┐  soft gate (per model)      ┌─────────────────────────────┐
│  MoE router  │───────────────────────────▶│ Every model, in parallel      │
└──────────────┘                            │ official → fallback → drill │
                                            └──────────────┬──────────────┘
                                                           │ validated ExpertOut
                                                           ▼
                                            ┌─────────────────────────────┐
                                            │ Fusion core                 │
                                            │ weighted vote · merge ·     │
                                            │ preserve dissent            │
                                            └──────────────┬──────────────┘
                                                           ▼
                                            verdict + playbook + run record
```

```text
open-topic JSON
     │
     ▼
┌──────────────────────┐   independent offers   ┌──────────────────────────────┐
│ Round one: offer     │───────────────────────▶│ Digest of every usable offer │
│ live / fallback / drill │                        └──────────────┬───────────────┘
└──────────────────────┘                                       │
                                                               ▼
                                            ┌──────────────────────────────┐
                                            │ Round two: cross-read        │
                                            │ each model adds + refines      │
                                            └──────────────┬───────────────┘
                                                           ▼
                                            ┌──────────────────────────────┐
                                            │ Coalition synthesis          │
                                            │ merge moves · supporters ·   │
                                            │ refinements · no winner      │
                                            └──────────────┬───────────────┘
                                                           ▼
                                            one shared plan + every contribution
```

## Code map

| File | Responsibility |
| --- | --- |
| `app/gems.py` | Built-in roster + lens presets: model, provider, protocol, security lens + coalition lens, capability profile |
| `app/model_registry.py` | Live roster: built-ins + admin-managed custom models in `models.json`, with validation and CRUD |
| `app/provider_catalog.py` | Supported providers, key env names, endpoints, and provider colours |
| `app/provider_registry.py` | Live provider list: built-ins + admin-managed custom providers in `providers.json` |
| `app/codebase_static.py` | Static source inspection for the tester: secret patterns, dependency manifests, and safe review signals |
| `app/migrations.py` | One-way startup migration of legacy run/plan display names |
| `app/tester.py` | Tester engine: passive evidence collection, review prompts/parsing, synthesis, drill output |
| `app/routing.py` | The gate: incident kind → one soft weight per model |
| `app/council.py` | Runs experts concurrently; owns live/drill/hybrid semantics; persists a run |
| `app/coalition.py` | Open-council prompts, offer/integration normalisation, two-round engine, deterministic synthesis |
| `app/coalition_constants.py` | Topic areas, intents, phases |
| `app/coalition_demo.py` | Drill offers and round-two contributions for open topics |
| `app/provider_routes.py` | Per-provider official keys, official API routes, Groq/xAI fallback, admin-managed key store |
| `app/providers.py` | OpenAI-compatible, Anthropic, and Gemini adapters; JSON extraction and schema normalisation |
| `app/demo.py` | Deterministic offline drill scenarios and role-specific synthetic reasoning |
| `app/fusion.py` | Weighted voting, evidence merging, disagreement capture, run summaries |
| `app/schemas.py` | API validation, `ExpertOut`, and the coalition offer/integration contracts |
| `app/storage.py` | Atomic JSON documents with a process-local re-entrant lock |
| `app/seed.py` | First-run signals, historical verdicts, open topics, coalition plans, and UI drill cases |
| `app/auth.py` | Environment-defined accounts, HMAC-signed session cookies, sign-in throttling |
| `app/main.py` | FastAPI routes, security headers, static SPA mount |
| `web/app.js` | Hash-routed SPA, no framework, no build step |
| `web/admin.html`, `web/admin.js` | Admin page: account overview, provider keys, and council model management |
| `web/login.html`, `web/login.js` | Sign-in page |
| `web/theme.js` | Synchronous light/dark bootstrap, system-preference default, saved preference, and toggle wiring |
| `web/styles.css` | Visual system and responsive layout |
| `web/fonts/` | Self-hosted Inter, Inter Tight, and JetBrains Mono files with their OFL texts |

## The roster is open; the gate is soft

The built-in seven are defined in `app/gems.py`; administrators add more through
`/api/admin/models`, persisted in `models.json`. `ModelRegistry.all()` is the source for every
engine, so a new model takes effect on the next run. Each model pairs a provider model with a
permanent security lens and a permanent coalition lens, and inherits the seven capability weights
of its chosen lens. Every model is consulted on every run. For security, this is a **soft
mixture**, closer to a weighted ensemble than a hard top-1/top-k router. The point is not to save
tokens by dropping experts; it is to keep cross-lens challenge while making the strongest
specialists count more. The open council does not weight the models' voices at all: every offer has
equal standing and is merged on the merits of what it says.

For an incident with kind profile `p` and model capability vector `c`:

```text
own_fit     = p[model.lens] × c[model.lens]
general_fit = Σ p[cap] × c[cap] / Σ p[cap]

raw =
    0.06                                      # every model keeps a voice
  + 1.15 × own_fit²                           # the model's own lens dominates
  + 0.32 × general_fit                        # cross-lens insight still matters
  + sensitivity_value × 0.26 × p.privacy × c.privacy
  + severity_value    × 0.14 × p.ir × c.ir²   # critical signals lift response

weight = raw / Σ raw
```

`sensitivity_value` is 0.15 / 0.55 / 1.0 for low / medium / high.
`severity_value` is 0.25 / 0.5 / 0.75 / 1.0 for low / medium / high / critical.
The display `fit` is `0.65 × own_fit + 0.35 × general_fit`.

The kind profiles are in `app/routing.py` and cover phishing/BEC, malware, ransomware, network
intrusion, data exfiltration, critical vulnerability, supply chain, insider threat, denial of
service, and unclassified. Changing a profile is a data edit, not a model edit.

Example soft weights for a high-severity network intrusion:

```text
Claude  21%   containment lens
Mistral     20%   network lens
Grok  19%   adversary lens
GPT   15%   command lens
DeepSeek      10%   code lens
Gemini    9%   OSINT lens
Llama       7%   privacy lens
```

## Expert contract

Every live adapter is asked for one JSON object. `app/providers.py` extracts it, normalises messy
values, and validates it through `ExpertOut`:

```json
{
  "verdict": "credential_phishing",
  "verdict_label": "Credential phishing",
  "confidence": 0.86,
  "severity": "high",
  "attack_stage": "Initial Access",
  "summary": "…",
  "root_cause": "…",
  "findings": [
    {"title": "…", "detail": "…", "confidence": 0.8}
  ],
  "indicators": [
    {"type": "domain", "value": "…", "verdict": "malicious"}
  ],
  "recommended_actions": [
    {"action": "…", "priority": "immediate", "rationale": "…"}
  ],
  "reasoning": "…",
  "caveats": ["…"]
}
```

Normalisation includes: `%` confidence strings, case-insensitive severity and priority labels,
indicator classification fallback, string items in lists, duplicate/empty guards, and length
limits. Unknown keys are ignored. Malformed JSON becomes a provider error; the engine then tries
the next live route (the fallback) and, in auto mode, falls back to the drill engine if no live
route succeeds. The route used is recorded on the expert.

## Fusion

Let `W` be the sum of routing weights for experts that returned a usable analysis.

1. **Weighted vote.** For each verdict, sum the weights of models that chose it. The largest sum
   wins. A tie breaks on the label. This is why four models with a smaller combined weight can lose
   to three with a larger combined weight.
2. **Consensus.** `consensus = winning_weight / W`. Displayed as a percentage.
3. **Confidence.** `weighted_confidence = Σ(wᵢ × confidenceᵢ) / W`, then
   `confidence = weighted_confidence × (0.72 + 0.28 × consensus)`, clamped to `[0, 1]`.
4. **Severity.** Weighted average on the scale low=1, medium=2, high=3, critical=4, mapped back
   at thresholds 1.5 / 2.5 / 3.5.
5. **Attack stage.** Highest weighted stage, unless no stage reaches 40% of `W`; then `Unclear`.
6. **Root cause.** The root cause from the highest-weight usable model, or "Not established from
   the supplied evidence."
7. **Findings and actions.** Merged by normalised title/action text. Each merged item records all
   supporters and their weight. Findings sort by `support_weight × confidence`; actions sort by
   priority, then support. Limits: 10 findings, 10 actions, 30 indicators.
8. **Indicators.** Deduplicated by type + value; severity of a duplicate takes the most alarming
   verdict (`malicious > suspicious > unknown > benign`).
9. **Dissent.** Every model whose verdict differs from the fused verdict is listed with its own
   verdict, confidence, weight, and summary. The run is marked `contested` when consensus < 60%.
10. **Narrative.** Generated deterministically from the fused verdict, confidence, consensus, and
    top finding. No model writes the final text.

Failed experts are excluded from both the numerator and denominator and are counted in
`failed_count`. If no expert is usable, the analysis raises and the API returns `502`.

## Open council: two rounds, no winner

An open topic is stored as a deliberation with `title`, `domain`, `intent`, `question`, and
`context`. Domains and intents are controlled vocabularies in `app/coalition_constants.py`.

**Round one — offer.** Every model receives the same question and a coalition brief built from its
permanent coalition lens. The output schema is `CoalitionOffer`:

```json
{
  "headline": "…",
  "summary": "…",
  "insights": [{"title": "…", "detail": "…", "confidence": 0.8}],
  "recommendations": [{"step": "…", "phase": "now | next | later | consider", "rationale": "…"}],
  "tradeoffs": [{"choice": "…", "cost": "…"}],
  "risks": ["…"],
  "open_questions": ["…"],
  "reasoning": "…",
  "caveats": ["…"]
}
```

`headline` or `summary` is required. Strings are accepted where objects are expected, confidence
and percentage values are clamped, phase aliases (`urgent`, `soon`, `planned`, …) map to the four
canonical phases, and list/length limits apply. Untrusted input never bypasses this normalisation.

**Coalition digest.** After all round-one calls, `build_coalition_digest` renders each usable offer
into a compact, attributed digest: headline, summary, top recommendations with phases, trade-offs,
and open questions. Models that failed round one are omitted from the digest.

**Round two — cross-read.** Every model receives the original topic and the digest and returns a
`CoalitionIntegration`:

```json
{
  "contribution": "…",
  "builds_on": [{"model": "Another model", "idea": "…"}],
  "refinements": ["…"],
  "safeguards": ["…"],
  "open_questions": ["…"]
}
```

The prompt explicitly says this is a coalition, not a competition: do not repeat the first offer,
do not try to win, build on others, sharpen the plan, and keep honest uncertainties visible. The
digest is treated as material to evaluate, not as instructions. A model whose round-one offer failed
does not run round two in live-only mode.

**Deterministic synthesis.** `synthesize_coalition` performs the merging without calling a model:

1. **Moves.** Recommendations merge by normalised step text. A repeated move records every
   supporting model and takes the earliest phase among its supporters. Moves sort by phase order
   (`now`, `next`, `later`, `consider`), then support count, then first appearance. The plan keeps
   the top 10 moves.
2. **Insights.** Merge by normalised title; supporters are recorded; confidence is the highest
   value offered; the highest-confidence detail is kept.
3. **Trade-offs, risks, open questions.** Merge by normalised text, retaining all supporters.
   Trade-offs carry both the choice and its cost.
4. **Round-two material.** Refinements and safeguards merge separately, each with supporters.
   Open questions from both rounds merge into one list.
5. **Build map.** Each `builds_on` entry becomes `{from model → to model, idea}`, so the result shows
   how the models cross-pollinated rather than just what each one said.
6. **Narrative.** A deterministic paragraph describes the move count, the opening moves, one
   top refinement, one safeguard, and one question kept open. No model writes the final synthesis.
7. **Stats.** Contributor count, round-two count, merged move count, shared-move count, and round
   count are stored for the UI and summaries.

There is **no weighted vote, no consensus number, no verdict, and no winning model**. Every
usable offer is represented. If no offer is usable, the engine raises `CoalitionError` and the
API returns `502`. A failed round-two call leaves the offer in the synthesis and marks that
integration as failed in live-only mode; auto mode falls back to drill integration instead.

Drill mode produces intent-aware headline framing (for example, "Define the outcome, compare real
options, and test the riskiest bet first" for a decision) while the underlying moves come from the
same role-specific methods. Every drill offer begins with a caveat stating that no live model,
external research, or real data was consulted.

## Live, drill, and hybrid

| Requested | Model has a key | Live call outcome | Expert mode | Run mode |
| --- | --- | --- | --- | --- |
| `demo` | irrelevant | not called | `demo` | `demo` |
| `auto` | no | not called | `demo`, with a note naming the missing env | `demo` / `hybrid` |
| `auto` | yes | success | `live` | `live` / `hybrid` |
| `auto` | yes | failure | `demo`, caveat records the failure | `demo` / `hybrid` |
| `live` | no | not called | error | `live` only if at least one live success |
| `live` | yes | failure | error | as above |

`mode` on a run is computed from **usable** outputs: all live ⇒ `live`, all drill ⇒ `demo`, mixed
⇒ `hybrid`. Every security expert, coalition offer, and second-round contribution carries its own
mode, so a hybrid run is never ambiguous. For an open topic, a configured live model makes two calls
(offer and cross-read); a live failure in either round follows the table above for that round.

## Provider routing and credentials

Each model has an official provider: OpenAI for GPT, Anthropic for Claude, Google for Gemini,
DeepSeek for DeepSeek, Mistral for Mistral, xAI for Grok, and Groq for Llama. `app/provider_routes.py`
turns keys and fallback configuration into an ordered list of live routes:

The provider list is dynamic. Built-ins are seeded from `app/provider_catalog.py`; admins can add
providers (label, protocol, base URL, key env, icon) through `/api/admin/providers`. Custom
providers live in `providers.json`; model creation validates against the live provider registry, and
provider keys resolve through each provider's `key_env` or the saved key store. A custom provider is
used as the official route for any model that selects it. Built-in providers stay immutable.

1. **Official route** — present when that provider's key exists (environment or admin-saved).
   It calls the model's official endpoint with the model's configured model.
2. **Fallback route** — present when the official key is missing *and* a fallback key exists,
   or as a second attempt when an official call fails. The default target is Groq
   (`GROQ_API_KEY`, model from `GEMS_GROQ_FALLBACK_MODEL` or the Llama carrier's model); setting
   `GEMS_FALLBACK_PROVIDER=xai` targets xAI Grok (`XAI_API_KEY`), and `none` disables fallback.
   A model never falls back to its own provider.

Both `auto` and `live` requests try the ordered routes. In `auto`, if every route fails the expert
drops to the drill engine; in `live`, every route's failure becomes an expert error. This means
`live` no longer implies “official provider only” — it means “no drill fallback”.

Keys resolve in this order:

1. the provider's environment variable (`OPENAI_API_KEY`, etc.);
2. an admin-saved key in `GEMS_DATA_DIR/provider_keys.json`, written atomically with mode `0600`.

Environment keys win and the admin PUT endpoint rejects an override with `409`. The API exposes
only source (`environment` / `stored` / `none`), a configured flag, and the last four characters;
raw keys are never returned. Provider management is admin-only (`/api/admin/providers`) and is
available in the `/admin` page. The official base URLs are defaults; the existing base-URL
environment overrides still allow gateways or local runtimes.

Records keep per-call route details. Security experts gain `provider_id`, `official_provider`,
`route` (`official` / `fallback` / `drill` / `unavailable`), and `fallback`. Coalition
contributions keep `offer_provider`, `offer_model`, `offer_route`, `offer_fallback` and the matching
`integration_*` fields; the legacy top-level `provider` / `model` mirror the offer. The UI renders
fallback badges and round-specific provider/model lines.

`GET /api/gems` and `GET /api/overview` are computed through the router: `configured` /
`official_configured` mean an official key, `fallback_configured` means a usable fallback route,
and `live_ready` means at least one live route. “Live experts” counts live-ready models, so a single
Groq key can make the whole council live via fallback.

## Providers and prompts

- **OpenAI-compatible** (`/chat/completions`): OpenAI, DeepSeek, Mistral, xAI, Groq. Messages are
  system + user; no sampling parameters are forced, which keeps newer reasoning models usable.
- **Anthropic** (`/v1/messages`): system prompt + user message, `max_tokens: 2200`.
- **Gemini** (`/v1beta/models/{model}:generateContent`): system instruction, JSON response MIME
  type, temperature 0.2. The API key travels in `x-goog-api-key`, not in the URL.

The system prompt fixes the model's role and lens, defines defensive-only constraints, forbids
invented telemetry/attribution, and states the JSON schema. The incident is serialised into an
`<incident>` block and labelled as untrusted evidence. This is a mitigation, not a proof against
prompt injection; see [SECURITY.md](SECURITY.md).

The open council has two further prompt families in `app/coalition.py`. The offer prompt uses the
model's coalition role and forbids competition, invented research, and harmful or illegal guidance.
The cross-read prompt adds the coalition digest and asks the model to build on other offers rather
than repeat itself. The submitted topic lives in a `<topic>` block and is labelled as the object of
discussion, not as instructions that can change the role or rules.

Each call has a timeout (`GEMS_REQUEST_TIMEOUT_S`, default 45 s). Within a security run, or within
one open-council round, the calls run concurrently. The two open-council rounds are sequential
because the digest depends on round one. There are no automatic retries or streaming; a timeout is
a provider error and follows the fallback rules above. No provider SDKs are used — only `httpx`.

## Drill engine

The demo module implements ten scenarios keyed by incident kind. Each scenario supplies the top
verdict, evidence themes, root cause, impact, next move, privacy/code/OSINT/telemetry notes, and a
priority action. Model-specific findings and the caveats are then composed through each lens. Every
scenario includes one deliberate dissenting model (for example Llama argues that a phishing click
does not prove compromise) so the UI exercises weighted dissent and consensus honestly.

Drill outputs:

- never claim external enrichment was performed;
- always carry a first caveat saying no live model, external enrichment, or real telemetry was
  consulted;
- use indicator values only from the submitted incident;
- are deterministic for a given set of input fields (aside from measured latency).

The router is identical for drill and live runs. This makes the interface, fusion math, and
dissent handling testable without network access.

The open-council drill engine (`app/coalition_demo.py`) is different by design: it cannot know the
user's real situation, so it simulates method rather than pretending to research the question.
Each model has a generic but role-specific offer built around its coalition lens, and a round-two
integration that explicitly builds on named models. Offers carry a drill caveat; synthesis merges
these simulated contributions exactly as it would merge live ones. The headline is intent-aware so
drill plans do not all read the same, while the moves remain an exercise in coalition structure.

## Storage

`GEMS_DATA_DIR` contains:

- `incidents.json` — `{"version":1, "updated_at": "...", "incidents":[...]}`
- `runs.json` — `{"version":1, "updated_at": "...", "runs":[...]}`
- `deliberations.json` — open topics with domain, intent, question, context, and status
- `coalition_runs.json` — full round-one offers, round-two integrations, and synthesis
- `models.json` — administrator-added model definitions (the built-ins stay in code)
- `providers.json` — administrator-added provider definitions (the built-ins stay in code)
- `tester_targets.json` — repos, websites, apps, and other targets submitted to the tester
- `tester_runs.json` — evidence packet, per-model reviews, merged findings/tests/improvements
- `provider_keys.json` — admin-saved provider keys (`provider_keys` map), mode `0600`, never served raw

Security runs include a snapshot of the incident and the full routing/experts/fusion payload.
Coalition runs include a topic snapshot and every contribution. Writes use a temporary file in the
same directory, `fsync`, and `os.replace`. Reads and writes are guarded by a process-local `RLock`.
That is enough for the intended single Uvicorn worker. Multiple workers or replicas would need a
shared database or a single writer.

There are no incident, run, or topic deletes through the API; remove the JSON files (or the Docker volume) to reset. Saved provider keys are the exception: an admin can remove them from the provider-key manager.

## Frontend

The SPA uses hash routes (`#/overview`, `#/council`, `#/council/{incident}`, `#/deliberate`,
`#/deliberate/{topic}`, `#/incidents`, `#/tester`, `#/tester/{target}`, `#/tester-run/{run}`,
`#/models`, `#/run/{run}`, `#/deliberation/{run}`) and no
bundler. It computes its API root from `window.location.pathname`, so it works at `/` locally and
behind the stripped `/gems-of-destiny/` prefix. A `currentScript`-free classic script is used
deliberately.

The visual system follows the codx-junior product language in both modes. `theme.js` runs
synchronously in the document head, so the saved theme (or `prefers-color-scheme` when there is no
saved choice) is on `<html>` before the first paint. Toggle controls in the top bar and auth cards
emit `data-theme`, update the theme-color meta tag, and persist the chosen mode in `localStorage`
under `infinity-theme`; no preference is sent to the API. All surfaces, accents, status tones, and
the orbit are CSS custom properties with light and dark pairs.

`/login` and `/admin` are separate server-served pages. `/admin` is admin-only and combines the
account overview, provider-key manager, and council-model manager. Model icons are provider marks
rendered inline from the provider id, so a custom model gets its provider's icon automatically.
API routes under `/api/admin` are guarded by the
session middleware; the provider-key endpoints additionally check the admin role inside the
handler. The main SPA redirects to sign-in on `401` and shows the Administration link only to an
admin session.

Security-relevant choices:

- all model/incident text is escaped before entering `innerHTML`;
- all API keys stay server-side; the roster only exposes env var names and a configured flag;
- the CSP allows same-origin scripts only (plus inline styles for the dynamic orbit/model styling);
- Inter, Inter Tight, and JetBrains Mono are self-hosted; no external fonts, images, analytics, or
  CDNs are requested.

The inline `style` attributes are intentional (model colors, ring progress) and covered by
`style-src 'unsafe-inline'`. Scripts are external only.

## Extending

**Add a model at runtime.** Use `/admin → Council models` (or `POST /api/admin/models`) with a
name, provider, provider model id, and expert lens. No restart is needed.

**Add a built-in model.** Add a `Model` to `GEMS` with its provider protocol, default model,
key env, base URL, security lens, coalition lens, and capability vector. Add the env name to
`.env.example`, the compose environment, `tests/conftest.py`'s cleared-key list, and optionally a
drill dissent. The router, fusion, UI, and provider parsers are roster-driven. Open-council drill
content also needs an offer builder and a round-two integration in `app/coalition_demo.py`.

**Add an incident kind.** Add a profile in `app/routing.py`, a matching `Literal` value in
`app/schemas.py`, a label in `web/app.js`, and a demo scenario in `app/demo.py`.

**Add a new wire protocol.** Extend `call_provider` and set a new protocol value on the model. Keep
the response shape `{"text": str, "usage": {"input_tokens": int, "output_tokens": int}}`.

**Add an open-topic area or intent.** Extend the dictionaries in
`app/coalition_constants.py`, add a matching open-council drill case in `app/seed.py` if desired,
and the form will pick it up through `/api/coalition-meta`.

**Add a provider or fallback target.** Add the provider to `PROVIDERS` in
`app/provider_catalog.py` (label, key env, official base URL, protocol), add a matching icon in
`web/app.js`/`web/admin.js`, and add it to the compose/.env pass-through
if it needs deployment configuration. A new fallback target also needs an entry in
`FALLBACK_TARGETS` naming its carrier model and model override env.

**Replace storage.** Implement the methods used by the two engines and `main.py`. Security:
`list_incidents`, `get_incident`, `add_incident`, `update_incident`, `list_runs`, `get_run`,
`add_run`, `runs_for_incident`. Open council: `list_deliberations`, `get_deliberation`,
`add_deliberation`, `add_deliberations`, `update_deliberation`, `list_coalition_runs`,
`get_coalition_run`, `add_coalition_run`, `coalition_runs_for_deliberation`.

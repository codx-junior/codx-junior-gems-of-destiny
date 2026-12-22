# Architecture

Gems of Destiny is a small, deliberately inspectable system. The important design decision is that
the **council layer is not a black box**: routing, validation, fusion, and failure handling are
deterministic code around the model calls.

```text
incident JSON
     │
     ▼
┌──────────────┐    soft gate (7 weights)   ┌─────────────────────────────┐
│  MoE router  │───────────────────────────▶│ Seven gems, all in parallel │
└──────────────┘                            │  live provider or drill     │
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

## Code map

| File | Responsibility |
| --- | --- |
| `app/gems.py` | Roster: model, provider, protocol, security lens, capability profile |
| `app/routing.py` | The gate: incident kind → seven soft weights |
| `app/council.py` | Runs experts concurrently; owns live/drill/hybrid semantics; persists a run |
| `app/providers.py` | OpenAI-compatible, Anthropic, and Gemini adapters; JSON extraction and schema normalisation |
| `app/demo.py` | Deterministic offline drill scenarios and role-specific synthetic reasoning |
| `app/fusion.py` | Weighted voting, evidence merging, disagreement capture, run summaries |
| `app/schemas.py` | API validation and the `ExpertOut` contract |
| `app/storage.py` | Atomic JSON documents with a process-local re-entrant lock |
| `app/seed.py` | First-run signals, historical verdicts, and UI drill cases |
| `app/main.py` | FastAPI routes, security headers, static SPA mount |
| `web/app.js` | Hash-routed SPA, no framework, no build step |
| `web/styles.css` | Visual system and responsive layout |

## The roster is fixed; the gate is soft

Each gem pairs a model family with one permanent lens. All seven are consulted on every run. This
is a **soft mixture**, closer to a weighted ensemble than a hard top-1/top-k router. The point is
not to save tokens by dropping experts; it is to keep cross-lens challenge while making the
strongest specialists count more.

For an incident with kind profile `p` and gem capability vector `c`:

```text
own_fit     = p[gem.lens] × c[gem.lens]
general_fit = Σ p[cap] × c[cap] / Σ p[cap]

raw =
    0.06                                      # every gem keeps a voice
  + 1.15 × own_fit²                           # the gem's own lens dominates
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
Sapphire  21%   containment lens
Topaz     20%   network lens
Amethyst  19%   adversary lens
Diamond   15%   command lens
Ruby      10%   code lens
Emerald    9%   OSINT lens
Opal       7%   privacy lens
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
limits. Unknown keys are ignored. Malformed JSON becomes a provider error, which in auto mode
falls back to the drill engine and is marked on the expert record.

## Fusion

Let `W` be the sum of routing weights for experts that returned a usable analysis.

1. **Weighted vote.** For each verdict, sum the weights of gems that chose it. The largest sum
   wins. A tie breaks on the label. This is why four gems with a smaller combined weight can lose
   to three with a larger combined weight.
2. **Consensus.** `consensus = winning_weight / W`. Displayed as a percentage.
3. **Confidence.** `weighted_confidence = Σ(wᵢ × confidenceᵢ) / W`, then
   `confidence = weighted_confidence × (0.72 + 0.28 × consensus)`, clamped to `[0, 1]`.
4. **Severity.** Weighted average on the scale low=1, medium=2, high=3, critical=4, mapped back
   at thresholds 1.5 / 2.5 / 3.5.
5. **Attack stage.** Highest weighted stage, unless no stage reaches 40% of `W`; then `Unclear`.
6. **Root cause.** The root cause from the highest-weight usable gem, or "Not established from
   the supplied evidence."
7. **Findings and actions.** Merged by normalised title/action text. Each merged item records all
   supporters and their weight. Findings sort by `support_weight × confidence`; actions sort by
   priority, then support. Limits: 10 findings, 10 actions, 30 indicators.
8. **Indicators.** Deduplicated by type + value; severity of a duplicate takes the most alarming
   verdict (`malicious > suspicious > unknown > benign`).
9. **Dissent.** Every gem whose verdict differs from the fused verdict is listed with its own
   verdict, confidence, weight, and summary. The run is marked `contested` when consensus < 60%.
10. **Narrative.** Generated deterministically from the fused verdict, confidence, consensus, and
    top finding. No model writes the final text.

Failed experts are excluded from both the numerator and denominator and are counted in
`failed_count`. If no expert is usable, the analysis raises and the API returns `502`.

## Live, drill, and hybrid

| Requested | Gem has a key | Live call outcome | Expert mode | Run mode |
| --- | --- | --- | --- | --- |
| `demo` | irrelevant | not called | `demo` | `demo` |
| `auto` | no | not called | `demo`, with a note naming the missing env | `demo` / `hybrid` |
| `auto` | yes | success | `live` | `live` / `hybrid` |
| `auto` | yes | failure | `demo`, caveat records the failure | `demo` / `hybrid` |
| `live` | no | not called | error | `live` only if at least one live success |
| `live` | yes | failure | error | as above |

`mode` on a run is computed from **usable** experts: all live ⇒ `live`, all drill ⇒ `demo`,
mixed ⇒ `hybrid`. Every expert carries its own mode, so a hybrid run is never ambiguous.

## Providers and prompts

- **OpenAI-compatible** (`/chat/completions`): OpenAI, DeepSeek, Mistral, xAI, Groq. Messages are
  system + user; no sampling parameters are forced, which keeps newer reasoning models usable.
- **Anthropic** (`/v1/messages`): system prompt + user message, `max_tokens: 2200`.
- **Gemini** (`/v1beta/models/{model}:generateContent`): system instruction, JSON response MIME
  type, temperature 0.2. The API key travels in `x-goog-api-key`, not in the URL.

The system prompt fixes the gem's role and lens, defines defensive-only constraints, forbids
invented telemetry/attribution, and states the JSON schema. The incident is serialised into an
`<incident>` block and labelled as untrusted evidence. This is a mitigation, not a proof against
prompt injection; see [SECURITY.md](SECURITY.md).

Each call has a timeout (`GEMS_REQUEST_TIMEOUT_S`, default 45 s). The seven calls run
concurrently. There are no automatic retries or streaming; a timeout is a provider error and follows
the fallback rules above. No provider SDKs are used — only `httpx`.

## Drill engine

The demo module implements ten scenarios keyed by incident kind. Each scenario supplies the top
verdict, evidence themes, root cause, impact, next move, privacy/code/OSINT/telemetry notes, and a
priority action. Gem-specific findings and the caveats are then composed through each lens. Every
scenario includes one deliberate dissenting gem (for example Opal argues that a phishing click
does not prove compromise) so the UI exercises weighted dissent and consensus honestly.

Drill outputs:

- never claim external enrichment was performed;
- always carry a first caveat saying no live model, external enrichment, or real telemetry was
  consulted;
- use indicator values only from the submitted incident;
- are deterministic for a given set of input fields (aside from measured latency).

The router is identical for drill and live runs. This makes the interface, fusion math, and
dissent handling testable without network access.

## Storage

`GEMS_DATA_DIR` contains:

- `incidents.json` — `{"version":1, "updated_at": "...", "incidents":[...]}`
- `runs.json` — `{"version":1, "updated_at": "...", "runs":[...]}`

Runs include a snapshot of the incident and the full routing/experts/fusion payload. Writes use a
temporary file in the same directory, `fsync`, and `os.replace`. Reads and writes are guarded by
a process-local `RLock`. That is enough for the intended single Uvicorn worker. Multiple workers or
replicas would need a shared database or a single writer.

There are no deletes through the API. Remove the JSON files (or the Docker volume) to reset.

## Frontend

The SPA uses hash routes (`#/overview`, `#/council`, `#/council/{incident}`, `#/incidents`,
`#/gems`, `#/run/{run}`) and no bundler. It computes its API root from `window.location.pathname`,
so it works at `/` locally and behind the stripped `/gems-of-destiny/` prefix. A
`currentScript`-free classic script is used deliberately.

Security-relevant choices:

- all model/incident text is escaped before entering `innerHTML`;
- all API keys stay server-side; the roster only exposes env var names and a configured flag;
- the CSP allows same-origin scripts only (plus inline styles for the dynamic orbit/gem styling);
- no external fonts, images, analytics, or CDNs are requested.

The inline `style` attributes are intentional (gem colors, ring progress) and covered by
`style-src 'unsafe-inline'`. Scripts are external only.

## Extending

**Add a family to the council.** Add a `Gem` to `GEMS` with its provider protocol, default model,
key env, base URL, lens, and capability vector. Add the env name to `.env.example`, the compose
environment, `tests/conftest.py`'s cleared-key list, and optionally a drill dissent. The router,
fusion, UI, and provider parsers are roster-driven.

**Add an incident kind.** Add a profile in `app/routing.py`, a matching `Literal` value in
`app/schemas.py`, a label in `web/app.js`, and a demo scenario in `app/demo.py`.

**Add a new wire protocol.** Extend `call_provider` and set a new protocol value on the gem. Keep
the response shape `{"text": str, "usage": {"input_tokens": int, "output_tokens": int}}`.

**Replace storage.** Implement the handful of methods used by `CouncilEngine` and `main.py`:
`list_incidents`, `get_incident`, `add_incident`, `update_incident`, `list_runs`, `get_run`,
`add_run`, `runs_for_incident`.

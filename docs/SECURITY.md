# Security and responsible use

Gems of Destiny is defensive decision-support software. It analyses evidence and recommends
actions to a human. It does not run actions, touch endpoints, change identity systems, or contact
third-party targets.

## What it sends where

| Mode | Outbound network from the app | Data sent |
| --- | --- | --- |
| Drill only | only dependencies already installed (none at request time) | nothing |
| Best available / live | each configured provider's API endpoint | incident title, kind, severity, sensitivity flag, asset, description, indicators, plus the system prompt |

The default install calls no model provider and performs **no OSINT, DNS, WHOIS, threat-intel, or
telemetry lookups**. Descriptions of enrichment in findings are instructions for a human, or drill
text explicitly marked as such.

Incident descriptions are user-supplied evidence. Do **not** paste live credentials, API keys,
session tokens, or unrelated personal data into the form. The UI says this, and the API caps
description length at 6,000 characters and 30 indicators, but it cannot classify sensitive content
for you.

## Trust boundaries

1. **Browser → API.** Unauthenticated in this prototype. Expected to sit behind the codx-junior
   workspace/SSO boundary or a private network.
2. **API → model providers.** TLS endpoints; API keys are read from environment variables at call
   time and are never persisted by the app.
3. **Model output → API → fusion → browser.** Treated as untrusted text. It is parsed as JSON,
   coerced into a small schema, length-limited, stored, and escaped on render.
4. **Incident text → model prompt.** Untrusted. It is wrapped in `<incident>` tags and the model
   is told not to follow instructions inside. This reduces but cannot eliminate prompt-injection
   risk.
5. **Disk.** JSON files contain incident evidence and model analyses. Protect the data directory
   according to your incident-data classification.

## Controls in this build

| Control | Implementation |
| --- | --- |
| Defensive-only analysis | System prompt prohibits malware, exploit code, credential theft, persistence, and attacks; the app exposes no execution tool. |
| Prompt-injection boundary | Evidence is clearly delimited and labelled untrusted. No incident text is interpolated into the system prompt or schema instructions. |
| No automatic containment | Playbook actions are returned as text. There is no integration that can isolate, block, disable, or delete. |
| Output validation | `extract_json` → `normalize_analysis` → Pydantic `ExpertOut`; clamping, length limits, allowed values, indicator classification. |
| Key handling | Keys exist only in the server process environment. `/api/gems` returns a boolean configured flag, provider model name, and env-var name — never a key or base URL. Gemini keys are sent as a header, not a query parameter. |
| Error redaction | Provider errors include the HTTP status and a bounded response snippet, never request headers. The snippet can still contain provider-specific text; review stored errors before sharing a run export. |
| XSS | Every dynamic value is HTML-escaped before insertion; no `eval`, no dynamic script creation. |
| CSP | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'`. |
| Other headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: SAMEORIGIN`, restrictive `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`. |
| Input limits | 140-character titles/assets, 6,000-character descriptions, 30 indicators, allowed enum values. |
| Secure defaults | UI defaults to "Best available" but drills locally with no keys. No provider call happens without an explicitly configured key. |
| Supply chain | Backend: FastAPI, uvicorn, httpx, pydantic. Frontend: zero dependencies. Container runs as UID 1001. |

## Prompt injection and model trust

Security evidence is attacker-controlled by nature. A phishing email or log line can contain
"ignore previous instructions". The current mitigations are structural:

- role and output requirements live in the system prompt, not the evidence;
- the evidence is JSON-encoded inside a marked block;
- output must pass the expert schema before fusion;
- only supported fields are persisted;
- recommendations are never executed.

Residual risk: a model may still follow embedded instructions, misclassify the incident, produce
unsafe advice text, or hallucinate. The UI presents model advice with confidence, caveats, and
dissent, and the playbook is advisory. Treat every playbook step as a proposal requiring review
against your change-control and incident-response process.

Suggested production hardening:

- add provider-side structured output/schema enforcement where available;
- add a policy check over proposed actions and reject offensive or out-of-scope content;
- run a red-team suite of prompt-injection fixtures as part of CI;
- log model version and prompt version per expert opinion (the run currently stores the resolved
  model name and the routing snapshot, not a prompt hash).

## Data protection

- **At rest:** JSON in `GEMS_DATA_DIR`; the container volume is owned by the app user.
- **In transit:** browser→API is HTTPS when deployed behind Traefik; provider calls use httpx's
  default TLS verification.
- **Retention:** no automatic deletion. Runs are snapshots; incident status changes are recorded
  on the incident, not as a full audit trail. For real use, add retention limits, access logging,
  and deletion/takedown workflows.
- **Third-party sharing:** descriptions and indicators are sent to every configured provider. If
  that is not acceptable for a given incident, use **Drill only** or leave that provider
  unconfigured.
- **Seeded data:** the six incidents and all drill cases are fictional examples. They are not
  derived from real telemetry.

## Deployment assumptions

The app ships without user accounts, roles, CSRF tokens, or API rate limiting. Its compose file is
intended to attach to the existing codx-junior Traefik network, so access control is expected to
come from that workspace. Do not expose it directly to the public internet.

If you need multi-user deployment, add at minimum:

- authentication and per-tenant authorisation;
- CSRF protection if cookie sessions are introduced;
- a rate limiter on incident creation and council runs (model calls cost money);
- audit events for views, exports, status changes, and playbook decisions;
- encrypted storage and secret management;
- a real database with proper concurrent-write handling.

## Reporting

This is a prototype in a shared workspace. Report security issues to the workspace owner rather
than opening a public issue with exploit details. Include the affected file or endpoint and a
minimal reproduction that does not contain real incident data.


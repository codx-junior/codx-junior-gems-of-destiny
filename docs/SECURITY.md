# Security and responsible use

Gems of Destiny is decision-support software for defensive security and open questions. It
analyses evidence or a question and recommends an approach to a human. It does not run actions,
touch endpoints, change identity systems, or contact third-party targets. The open council is not
a licensed medical, legal, financial, or mental-health professional, and it does not browse the
web or read private documents.

## What it sends where

| Mode | Outbound network from the app | Data sent |
| --- | --- | --- |
| Drill only | only dependencies already installed (none at request time) | nothing |
| Best available / live — security | each configured provider's API endpoint | incident title, kind, severity, sensitivity flag, asset, description, indicators, plus the system prompt |
| Best available / live — open council | each configured provider's API endpoint, twice per configured gem | topic title, domain label/hint, intent label/charge, question, context, plus the offer prompt; then the same topic plus the round-one digest for the cross-read |

The default install calls no model provider and performs **no OSINT, DNS, WHOIS, threat-intel, or
telemetry lookups** and no web browsing. Descriptions of enrichment or research are instructions
for a human, or drill text explicitly marked as such.

Incident descriptions are user-supplied evidence. Do **not** paste live credentials, API keys,
session tokens, or unrelated personal data into the form. The UI says this, and the API caps
description length at 6,000 characters and 30 indicators, but it cannot classify sensitive content
for you.

Open-council questions and context are also sent to every configured provider. Open questions can
contain personal or confidential information; the app cannot classify that for you. The API caps
the title at 160 characters, the question at 6,000, and context at 4,000.

## Trust boundaries

1. **Browser → API.** Unauthenticated in this prototype. Expected to sit behind the codx-junior
   workspace/SSO boundary or a private network.
2. **API → model providers.** TLS endpoints; API keys are read from environment variables at call
   time and are never persisted by the app.
3. **Model output → API → fusion/synthesis → browser.** Treated as untrusted text. It is parsed as
   JSON, coerced into a small schema, length-limited, stored, and escaped on render.
4. **Incident or topic text → model prompt.** Untrusted. It is wrapped in `<incident>` or `<topic>`
   tags and the model is told not to follow instructions inside. The open-council digest is also
   labelled material to evaluate, not instructions. This reduces but cannot eliminate
   prompt-injection risk.
5. **Model-to-model digest → round two.** One gem's offer becomes input to the other six. A
   manipulated offer can try to inject instructions into the coalition. This is mitigated by
   system-level coalition rules and output validation, not eliminated.
6. **Disk.** JSON files contain incident evidence, open questions, and model analyses. Protect the
   data directory according to your data classification.

## Controls in this build

| Control | Implementation |
| --- | --- |
| Defensive-only analysis | System prompt prohibits malware, exploit code, credential theft, persistence, and attacks; the app exposes no execution tool. |
| Coalition safety | The open-council prompt forbids harmful, illegal, and abusive guidance, asks for qualified professionals on high-stakes topics, and explicitly forbids competing with other gems. |
| Prompt-injection boundary | Evidence, questions, and round-one digests are clearly delimited and labelled as material, not instructions. No task text is interpolated into the system prompt or schema instructions. |
| No automatic containment | Playbook actions are returned as text. There is no integration that can isolate, block, disable, or delete. |
| No winner pressure | The open council has no weighted vote or consensus score; every offer is merged and its supporters recorded. |
| Output validation | `extract_json` → normalisers → Pydantic `ExpertOut`, `CoalitionOffer`, and `CoalitionIntegration`; clamping, length limits, allowed values, indicator classification. |
| Key handling | Keys exist only in the server process environment. `/api/gems` returns a boolean configured flag, provider model name, and env-var name — never a key or base URL. Gemini keys are sent as a header, not a query parameter. |
| Error redaction | Provider errors include the HTTP status and a bounded response snippet, never request headers. The snippet can still contain provider-specific text; review stored errors before sharing a run export. |
| XSS | Every dynamic value is HTML-escaped before insertion; no `eval`, no dynamic script creation. |
| CSP | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'`. |
| Other headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: SAMEORIGIN`, restrictive `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`. |
| Input limits | Security: 140-character titles/assets, 6,000-character descriptions, 30 indicators. Open council: 160-character title, 6,000-character question, 4,000-character context. Allowed enum values. |
| Secure defaults | UI defaults to "Best available" but drills locally with no keys. No provider call happens without an explicitly configured key. |
| Supply chain | Backend: FastAPI, uvicorn, httpx, pydantic. Frontend: zero dependencies. Container runs as UID 1001. |

## Prompt injection and model trust

Security evidence is attacker-controlled by nature. A phishing email, log line, or submitted
question can contain "ignore previous instructions". Model-generated offers can contain them too.
The current mitigations are structural:

- role and output requirements live in the system prompt, not the evidence;
- the evidence is JSON-encoded inside a marked block;
- output must pass the expert schema before fusion;
- only supported fields are persisted;
- the coalition digest is explicitly labelled as proposals to evaluate, not instructions;
- high-stakes questions are routed to a qualified professional rather than answered as if the
  model were one;
- recommendations are never executed.

Residual risk: a model may still follow embedded instructions, misclassify the incident, produce
unsafe advice text, give a confidently wrong answer to an open question, or hallucinate. The UI
presents model advice with confidence, caveats, trade-offs, open questions, and dissent, and the
playbook is advisory. Treat every playbook step or suggested move as a proposal requiring review
against your change-control, values, and professional advice where relevant.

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
- **Retention:** no automatic deletion. Runs and coalition plans are snapshots; incident status
  changes are recorded on the incident, not as a full audit trail. For real use, add retention
  limits, access logging, and deletion/takedown workflows.
- **Third-party sharing:** incident descriptions/indicators and open questions/context are sent to
  every configured provider. If that is not acceptable for an incident or question, use **Drill
  only** or leave that provider unconfigured.
- **Cost and disclosure:** an open topic with all seven keys configured makes fourteen live model
  calls. Questions should not contain data you are unwilling to share under each provider's terms.
- **Seeded data:** the six incidents, open topics, and all drill cases are fictional examples.
  They are not derived from real telemetry or real people.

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

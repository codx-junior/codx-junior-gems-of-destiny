# Security and responsible use

Infinity is decision-support software for defensive security and open questions. It
analyses evidence or a question and recommends an approach to a human. It does not run actions,
change identity systems, exploit, scan, or modify third-party targets. The tester may make one
bounded passive GET to a public http(s) URL when the user supplies one; it refuses private,
loopback, and reserved addresses. The council is not a licensed medical, legal, financial, or
mental-health professional, and it does not browse beyond that requested fetch or read private
documents.

## What it sends where

| Mode | Outbound network from the app | Data sent |
| --- | --- | --- |
| Drill only | only dependencies already installed (none at request time) | nothing |
| Best available / live — security | each configured provider's API endpoint | incident title, kind, severity, sensitivity flag, asset, description, indicators, plus the system prompt |
| Best available / live — open council | each configured provider's API endpoint, twice per configured model | topic title, domain label/hint, intent label/charge, question, context, plus the offer prompt; then the same topic plus the round-one digest for the cross-read |
| Tester — auto/live | the requested public target URL (one bounded passive GET) and each configured provider's API endpoint | target description, supplied source, and the passive evidence packet (headers, visible page text, deterministic checks) |

“Configured provider” includes the **fallback provider**: when a model's official key is missing or its
official call fails, the same prompt can be sent to Groq (or xAI when configured as the fallback).
The official key and provider are always tried first.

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

Tester targets and supplied source are sent to every configured provider. The passive fetch is
bounded to 300 KB, follows at most three redirects, re-validates each hop, and rejects non-text
content types. It never runs JavaScript, never authenticates, and never sends credentials. Drill
mode neither fetches the target nor contacts a provider. The target page is untrusted evidence and
may contain prompt-injection text; the review prompt says so explicitly and the app does not act on
the target.

## Trust boundaries

1. **Browser → API.** Cookie-session authenticated. Accounts are provisioned from `.env` with a
   `user` or `admin` role; there is no registration endpoint. Cookies are HttpOnly, SameSite=Lax,
   HMAC-signed, and Secure on HTTPS. Sign-in failures are throttled in memory. The app still
   expects TLS at the edge and a private deployment boundary.
2. **API → model providers.** TLS endpoints; keys come from provider-specific environment variables
   or the admin-managed `provider_keys.json` file (mode `0600`). They are used at call time and
   never returned raw by the API. When an official route is unavailable, the prompt can go to the
   configured fallback provider instead.
3. **Model output → API → fusion/synthesis → browser.** Treated as untrusted text. It is parsed as
   JSON, coerced into a small schema, length-limited, stored, and escaped on render.
4. **Incident or topic text → model prompt.** Untrusted. It is wrapped in `<incident>` or `<topic>`
   tags and the model is told not to follow instructions inside. The open-council digest is also
   labelled material to evaluate, not instructions. This reduces but cannot eliminate
   prompt-injection risk.
5. **Model-to-model digest → round two.** One model's offer becomes input to the other six. A
   manipulated offer can try to inject instructions into the coalition. This is mitigated by
   system-level coalition rules and output validation, not eliminated.
6. **Disk.** JSON files contain incident evidence, open questions, model analyses, and admin-saved
   provider keys. Protect the data directory according to your data classification.

## Controls in this build

| Control | Implementation |
| --- | --- |
| Defensive-only analysis | System prompt prohibits malware, exploit code, credential theft, persistence, and attacks; the app exposes no execution tool. |
| Coalition safety | The open-council prompt forbids harmful, illegal, and abusive guidance, asks for qualified professionals on high-stakes topics, and explicitly forbids competing with other models. |
| Prompt-injection boundary | Evidence, questions, and round-one digests are clearly delimited and labelled as material, not instructions. No task text is interpolated into the system prompt or schema instructions. |
| No automatic containment | Playbook actions are returned as text. There is no integration that can isolate, block, disable, or delete. |
| Passive tester fetch | http(s) only; host and every resolved address must be public; redirects re-validated; bounded response size, redirects, and timeout; text/HTML only; no JavaScript execution or authentication. |
| Tester prompt boundary | Target text, fetched page, and supplied source are delimited as untrusted evidence; findings and tests are advisory and schema-normalised. |
| No winner pressure | The open council has no weighted vote or consensus score; every offer is merged and its supporters recorded. |
| Output validation | `extract_json` → normalisers → Pydantic `ExpertOut`, `CoalitionOffer`, and `CoalitionIntegration`; clamping, length limits, allowed values, indicator classification. |
| Key handling | Environment keys take precedence over admin-saved keys in `provider_keys.json` (mode `0600`). The API returns only configured/source flags, env-var names, official endpoints, and the last four characters — never raw keys or custom gateway URLs. `/api/admin/providers` is admin-only; an environment key cannot be overridden through it. Gemini keys are sent as a header, not a query parameter. |
| Fallback transparency | Every live record stores `route` (official/fallback/drill), `fallback`, provider, model, and an explanatory note. Each expert/contribution displays a Fallback badge so a different model family is never passed off as the official provider. |
| Error redaction | Provider errors include the HTTP status and a bounded response snippet, never request headers. The snippet can still contain provider-specific text; review stored errors before sharing a run export. |
| XSS | Every dynamic value is HTML-escaped before insertion; no `eval`, no dynamic script creation. |
| CSP | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'`. |
| Other headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: SAMEORIGIN`, restrictive `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`. |
| Input limits | Security: 140-character titles/assets, 6,000-character descriptions, 30 indicators. Open council: 160-character title, 6,000-character question, 4,000-character context. Allowed enum values. |
| Secure defaults | UI defaults to "Best available": official provider → fallback provider → drill. No provider call happens without a configured official or fallback key. |
| Supply chain | Backend: FastAPI, uvicorn, httpx, pydantic. Frontend: zero JS dependencies; self-hosted fonts. Container runs as UID 1001. |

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
- keep provider keys in an external secret manager and encrypt the local key file at rest; rotation
  is a key replacement, but existing session cookies and run records do not need to change.

## Data protection

- **At rest:** JSON in `GEMS_DATA_DIR`; the container volume is owned by the app user. Provider keys
  saved through the admin page live in `provider_keys.json` with mode `0600`; environment keys are
  not written to disk by the app. The file is plaintext, so rely on volume permissions and disk
  encryption where available.
- **In transit:** browser→API is HTTPS when deployed behind Traefik; provider calls use httpx's
  default TLS verification.
- **Retention:** no automatic deletion. Runs and coalition plans are snapshots; incident status
  changes are recorded on the incident, not as a full audit trail. For real use, add retention
  limits, access logging, and deletion/takedown workflows.
- **Third-party sharing:** incident descriptions/indicators and open questions/context are sent to
  every provider that answers; that includes a fallback provider when an official key is missing or
  its call fails. If that is not acceptable for an incident or question, use **Drill only**, set
  `GEMS_FALLBACK_PROVIDER=none`, or leave the relevant keys unconfigured.
- **Cost and disclosure:** an open topic with all seven built-in official keys makes fourteen live
  model calls; extra models and fallback attempts add further calls. Questions should not contain
  data you are unwilling to share under each provider's terms.
- **Seeded data:** the six incidents, open topics, and all drill cases are fictional examples.
  They are not derived from real telemetry or real people.

## Deployment assumptions

The app ships with environment-defined user and admin accounts, signed session cookies, and a
small user/admin role split (admin-only access overview and provider key management). The
standalone Compose file publishes port 8080; the optional `docker-compose.yaml` attaches to an
existing codx-junior Traefik network, where TLS is terminated at the edge. There is still no CSRF
token, per-tenant authorisation, or general API rate limiting, so do not treat it as a hardened
multi-tenant service.

For a production multi-user deployment, add at minimum:

- CSRF protection for cookie-authenticated mutations;
- per-tenant authorisation;
- a rate limiter on incident creation and council runs (model calls cost money);
- audit events for views, exports, status changes, and playbook decisions;
- encrypted storage and secret management;
- a real database with proper concurrent-write handling.

## Reporting

This is a prototype. Report security issues privately through the repository's
[security policy](../SECURITY.md) rather than opening a public issue with exploit details. Include
the affected file or endpoint and a minimal reproduction that does not contain real incident data,
credentials, or provider keys.

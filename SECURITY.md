# Security policy

Infinity is defensive decision-support software. It is not an autonomous SOC,
a vulnerability scanner, or a licensed professional advisor. Reports about
authentication, provider-key handling, prompt-injection boundaries, the passive
tester fetch, or unsafe default behavior are welcome.

## Reporting a vulnerability

Please **do not** open a public issue with exploit details. Use GitHub's
private vulnerability reporting:

<https://github.com/codx-junior/codx-junior-gems-of-destiny/security/advisories/new>

Include:

- the affected commit or version, and the run mode (drill, best available, or
  strict live);
- the affected file or endpoint;
- a minimal reproduction using synthetic data;
- the impact you believe is possible.

Never include real API keys, session cookies, credentials, customer data, or
unredacted incident evidence. If a credential may already be exposed, revoke it
first.

We aim to acknowledge a report within three business days and will coordinate
disclosure and a fix with the reporter. These are best-effort targets for a
small maintainer team.

## Scope

In scope:

- authentication, session handling, and the admin-only provider key API;
- the provider key store and the guarantee that keys are not returned raw;
- the prompt-injection boundary, output validation, and XSS handling;
- the passive tester fetch and private-address validation;
- unsafe behavior in the default deployment configuration.

Out of scope:

- vulnerabilities in third-party model providers or their APIs;
- findings that require a real API key or real incident data to demonstrate;
- denial-of-service from an intentionally unbounded local load test;
- the inherent risk that an LLM can give a wrong or unsafe answer. Treat model
  output as untrusted and review it before acting.

## Safe research

Do not access data that is not yours, do not test against third-party systems,
and do not send real credentials to a model provider through this application.
Use the local drill mode or a synthetic fixture where possible.

## More detail

For the data-flow map, trust boundaries, controls in this build, and known
limits, read [docs/SECURITY.md](docs/SECURITY.md).

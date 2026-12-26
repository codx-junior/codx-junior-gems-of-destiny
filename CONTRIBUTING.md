# Contributing to Infinity

Thanks for considering a contribution. Infinity is a small, dependency-light
project, so it is a good place to work on multi-model orchestration, defensive
security tooling, prompt contracts, and an accessible no-build frontend.

## Good ways to help

- Report a bug with a minimal, synthetic reproduction.
- Improve the security, accessibility, or clarity of the interface.
- Add a provider adapter or improve the routing and fallback behavior.
- Add tests for live/drill/hybrid behavior, prompt-injection boundaries, or
  output validation.
- Improve the architecture, security, or contributor documentation.
- Try an unusual, non-security use for the open council and share what broke.

Please do not post real incident data, personal information, API keys, or
private hostnames in an issue, pull request, test fixture, or screenshot.

## Development setup

Requirements: Python 3.12+ and Node.js 22+ (Node is only used for frontend
syntax checks).

```bash
git clone https://github.com/codx-junior/codx-junior-gems-of-destiny.git
cd codx-junior-gems-of-destiny
cp .env.example .env
```

Edit `.env` and set `GEMS_AUTH_SECRET` plus the admin and/or member account.
For a quick local secret:

```bash
openssl rand -base64 32
```

Then start the app. The script creates `.venv` and installs dependencies on
first run:

```bash
./scripts/dev.sh
```

Open <http://127.0.0.1:8080/>. Drill mode needs no provider keys and makes no
outbound model calls.

## Checks before opening a pull request

```bash
.venv/bin/pytest -q
node --check web/app.js
node --check web/admin.js
node --check web/login.js
node --check web/theme.js
```

If you touched provider configuration or Docker files, also verify that
`.env.example`, `docker-compose.standalone.yaml`, and the related README tables
still agree.

## Design guardrails

These constraints keep the project useful and trustworthy:

1. **Drill mode never calls a provider.** A fresh install must work offline.
2. **Be explicit about routing.** Keep the official/fallback/drill route and
   fallback flag attached to every model response.
3. **Never execute recommendations.** Security playbooks and tester steps are
   advisory text for a human.
4. **Treat model output as untrusted input.** Parse, validate, clamp, and
   escape it before display or storage.
5. **Keep the failure mode safe.** Do not silently turn a failed live call into
   unlabeled "live" output or imply that a fallback model is the official one.
6. **Keep the frontend build-free.** The UI is plain HTML, CSS, and JavaScript
   served by FastAPI, with no runtime CDN dependency.
7. **Design for both themes.** Use the CSS custom properties in `web/styles.css`
   instead of literal colours, and check the light and dark modes before opening
   a pull request. Theme choice is local to the browser and must never be sent to
   the API.

Architecture details live in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md); the
threat model and data-flow notes are in [docs/SECURITY.md](docs/SECURITY.md).

## Pull requests

- Keep a pull request focused on one problem when possible.
- Add or update tests for behavior changes.
- Update the README or docs when configuration, routes, or contracts change.
- Use synthetic data in screenshots and fixtures.
- Describe the user-visible effect and the checks you ran.

There is no CLA. By contributing, you agree that your contribution is licensed
under the repository's [MIT License](LICENSE).

## Security reports

Do not open a public issue for a vulnerability. Follow [SECURITY.md](SECURITY.md)
instead, and never include real credentials or sensitive incident data.

## Code of conduct

Participation is covered by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

"""First-run content: a small, realistic incident queue and council history."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .coalition import CoalitionEngine
from .coalition_constants import DOMAINS, INTENTS
from .council import CouncilEngine
from .storage import Store


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def build_seed_incidents(now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or datetime.now(timezone.utc)

    def incident(
        incident_id: str,
        *,
        minutes_ago: int,
        title: str,
        kind: str,
        severity: str,
        sensitivity: str,
        status: str,
        asset: str,
        description: str,
        indicators: list[str],
    ) -> dict[str, Any]:
        created = _iso(now - timedelta(minutes=minutes_ago))
        return {
            "id": incident_id,
            "title": title,
            "kind": kind,
            "severity": severity,
            "sensitivity": sensitivity,
            "asset": asset,
            "description": description,
            "indicators": indicators,
            "status": status,
            "created_at": created,
            "updated_at": created,
        }

    return [
        incident(
            "inc_seed_phish",
            minutes_ago=56,
            title="Finance mailbox steering fraud",
            kind="phishing",
            severity="high",
            sensitivity="high",
            status="triaging",
            asset="Microsoft 365 · Finance shared mailbox",
            description=(
                "Three finance staff received an email from a lookalike payroll domain asking them to "
                "confirm a supplier bank-detail change before an end-of-day payment run. The link "
                "opens a cloned Microsoft sign-in page that then redirects to the real portal. One "
                "recipient entered a password before reporting it; identity logs show a successful "
                "sign-in from a new location shortly afterwards."
            ),
            indicators=[
                "payroll-secure-check.example",
                "https://payroll-secure-check.example/sso/verify",
                "finance@payroll-secure-check.example",
            ],
        ),
        incident(
            "inc_seed_ransomware",
            minutes_ago=44,
            title="Ransomware canary triggered on file server",
            kind="ransomware",
            severity="critical",
            sensitivity="high",
            status="open",
            asset="fs-03 · Finance shared storage",
            description=(
                "A file-integrity canary on fs-03 fired after files were renamed with a new extension. "
                "Backup logs show volume shadow copies were deleted two minutes earlier. The encryption "
                "process originated from a service account that should not be interactive. Staff report "
                "shared drives disconnecting and a README file appearing in several folders."
            ),
            indicators=[
                "203.0.113.77",
                "invoice-update-2026.top",
            ],
        ),
        incident(
            "inc_seed_intrusion",
            minutes_ago=31,
            title="Workstation beaconing to unknown CDN",
            kind="intrusion",
            severity="high",
            sensitivity="medium",
            status="triaging",
            asset="ws-118 · Elena Marsh (Engineering)",
            description=(
                "EDR flagged a help-desk utility spawning PowerShell and creating a new service. The "
                "same host makes a periodic HTTPS request to a rarely seen domain every 63 seconds. "
                "Authentication logs show the user's credentials were used from a cloud VPS ten "
                "minutes before the process activity."
            ),
            indicators=[
                "cdn-metrics-sync.net",
                "198.51.100.24",
                "4f1c2a7d9e8b6a5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c",
            ],
        ),
        incident(
            "inc_seed_exfil",
            minutes_ago=19,
            title="Public object storage exposes customer exports",
            kind="data-exfiltration",
            severity="high",
            sensitivity="high",
            status="triaging",
            asset="s3://northstar-exports-prod",
            description=(
                "A routine exposure scan found that a customer export bucket is publicly listable. "
                "Access logs show a 14 GB outbound transfer from an internal analytics host to an "
                "unapproved storage provider the previous night. Access logging on the bucket was "
                "disabled shortly before the transfer."
            ),
            indicators=[
                "s3://northstar-exports-prod",
                "exports.northstar-customers.net",
            ],
        ),
        incident(
            "inc_seed_vpn",
            minutes_ago=1920,
            title="Critical auth bypass in internet-facing VPN",
            kind="vulnerability",
            severity="critical",
            sensitivity="medium",
            status="contained",
            asset="vpn-gw-01 · Main office edge",
            description=(
                "The vendor advisory confirms an authentication bypass in the VPN gateway version "
                "running on vpn-gw-01. The management interface is reachable from the internet. "
                "No exploitation attempts have been found in the WAF or VPN logs so far. The gateway "
                "was upgraded and management access restricted during the initial response."
            ),
            indicators=[
                "203.0.113.15",
                "vpn.northstar.example",
            ],
        ),
        incident(
            "inc_seed_supply",
            minutes_ago=180,
            title="Unexpected post-install script in CI dependency",
            kind="supply-chain",
            severity="high",
            sensitivity="high",
            status="open",
            asset="GitHub Actions · release-runner",
            description=(
                "A patch release of a build dependency appeared outside the maintainer's normal release "
                "window. The package's post-install script resolves an unfamiliar domain and sends a "
                "short outbound request. The release runner can read production deployment secrets and "
                "signing keys. Two release jobs installed the version before the pipeline was frozen."
            ),
            indicators=[
                "pkg-mirror-telemetry.dev",
                "https://registry.npmjs.org/@northstar/build-tools",
            ],
        ),
    ]


SAMPLES: list[dict[str, Any]] = [
    {
        "id": "sample-bec",
        "label": "Supplier payment diversion",
        "title": "Supplier payment diversion via lookalike finance domain",
        "kind": "phishing",
        "severity": "high",
        "sensitivity": "high",
        "asset": "Microsoft 365 · Accounts Payable",
        "description": (
            "Accounts Payable received a thread-style email from a domain that differs from a known "
            "supplier by one character. It asks for an urgent bank-account change and links to a "
            "cloned sign-in page. Two staff opened the message, and one entered credentials. The mail "
            "gateway shows similar messages to four other finance users."
        ),
        "indicators": [
            "supplier-portal-billing.example",
            "https://supplier-portal-billing.example/login",
            "billing@supplier-portal-billing.example",
        ],
    },
    {
        "id": "sample-ransomware",
        "label": "Ransomware canary",
        "title": "Canary encrypted and shadow copies deleted",
        "kind": "ransomware",
        "severity": "critical",
        "sensitivity": "high",
        "asset": "fs-07 · Shared project storage",
        "description": (
            "A file canary was renamed with a ransomware extension. EDR shows a service process "
            "deleting shadow copies and launching an unknown binary from ProgramData. The service "
            "account had backup privileges. Users report files on shared drives are no longer opening."
        ),
        "indicators": [
            "198.51.100.66",
            "shadow-recovery-check.xyz",
        ],
    },
    {
        "id": "sample-exfil",
        "label": "Customer data exposure",
        "title": "Customer export bucket exposed and copied",
        "kind": "data-exfiltration",
        "severity": "high",
        "sensitivity": "high",
        "asset": "Google Cloud Storage · analytics-exports",
        "description": (
            "A security scanner found an export bucket that lists customer records without "
            "authentication. Data-transfer logs show a 9 GB upload from an internal analyst "
            "workstation to a personal cloud drive the same morning. The analyst has not responded "
            "to the on-call page."
        ),
        "indicators": [
            "storage.googleapis.com/analytics-exports",
            "analyst-personal-drive.example",
        ],
    },
    {
        "id": "sample-ci",
        "label": "Compromised CI package",
        "title": "CI dependency contacts unknown domain during install",
        "kind": "supply-chain",
        "severity": "high",
        "sensitivity": "high",
        "asset": "buildkite · release pipeline",
        "description": (
            "A dependency published a new patch version at 02:14 with a post-install script that "
            "contacts a domain not seen in previous releases. The install ran in two release jobs. "
            "Those jobs can read production API keys and publish signed artifacts. Deployment has "
            "been paused."
        ),
        "indicators": [
            "pkg-mirror-telemetry.dev",
            "https://pypi.org/project/northstar-buildtools/",
        ],
    },
]


DELIBERATION_SAMPLES: list[dict[str, Any]] = [
    {
        "id": "sample-rewrite",
        "label": "Refactor or rewrite?",
        "title": "Should we rewrite the legacy billing service or refactor it?",
        "domain": "engineering",
        "intent": "decide",
        "question": (
            "Our billing service is seven years old and slowing us down. We have a team of six "
            "engineers. Should we spend the next two quarters rewriting it from scratch, or refactor "
            "it incrementally while continuing to ship? What would make one clearly better?"
        ),
        "context": (
            "Payments run through three providers. The existing test suite is thin, but production "
            "has been reliable. We cannot pause billing for a migration."
        ),
    },
    {
        "id": "sample-hybrid",
        "label": "Hybrid meetings",
        "title": "How can our 12-person team run hybrid meetings people do not dread?",
        "domain": "business",
        "intent": "plan",
        "question": (
            "Half the team works remotely and half comes to the office. Meetings are uneven: remote "
            "voices get skipped and decisions are unclear. What is the best way to redesign our "
            "meeting habits?"
        ),
        "context": (
            "We use Slack, Google Meet, and a shared Notion workspace. Managers are willing to change "
            "norms but cannot add another tool."
        ),
    },
    {
        "id": "sample-language",
        "label": "Learning a language",
        "title": "What is the best way to learn a new language as an adult?",
        "domain": "research",
        "intent": "learn",
        "question": (
            "I want to become conversational in Spanish within a year, with 30–45 minutes a day. What "
            "is the best way to learn, and how should I know whether it is working?"
        ),
        "context": (
            "I have no Spanish-speaking colleagues nearby, but I can do voice calls and use apps. I "
            "have failed at apps in the past because I stopped after a month."
        ),
    },
    {
        "id": "sample-friend",
        "label": "Supporting a friend",
        "title": "How do I support a friend who seems to be burning out?",
        "domain": "life",
        "intent": "plan",
        "question": (
            "My closest friend is withdrawn, sleeping badly, and has stopped answering most messages. "
            "I want to help without diagnosing, taking over, or making them feel like a project. "
            "What is the best approach?"
        ),
        "context": (
            "They have not asked for help explicitly. I live nearby. I can offer practical help and "
            "time, but I am not a mental health professional."
        ),
    },
]


def _topic_view(sample: dict[str, Any], *, topic_id: str, created_at: str, status: str) -> dict[str, Any]:
    return {
        "id": topic_id,
        "label": sample["label"],
        "title": sample["title"],
        "domain": sample["domain"],
        "domain_label": DOMAINS[sample["domain"]]["label"],
        "intent": sample["intent"],
        "intent_label": INTENTS[sample["intent"]]["label"],
        "question": sample["question"],
        "context": sample["context"],
        "status": status,
        "created_at": created_at,
        "updated_at": created_at,
    }


def seed_deliberations_if_empty(store: Store, engine: CoalitionEngine, now: datetime | None = None) -> None:
    """Populate first-run open topics and two historical coalition plans."""
    if store.list_deliberations():
        return
    now = now or datetime.now(timezone.utc)
    by_id = {sample["id"]: sample for sample in DELIBERATION_SAMPLES}
    specs = [
        ("topic_rewrite", "sample-rewrite", timedelta(days=2), "explored"),
        ("topic_hybrid", "sample-hybrid", timedelta(hours=5), "explored"),
        ("topic_language", "sample-language", timedelta(hours=20), "open"),
    ]
    topics: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    for topic_id, sample_id, age, status in specs:
        sample = by_id[sample_id]
        record = _topic_view(sample, topic_id=topic_id, created_at=_iso(now - age), status=status)
        topics[topic_id] = record
        records.append(record)
    store.add_deliberations(records)

    history = [
        ("coal_seed_rewrite", "topic_rewrite", timedelta(hours=47), 2480),
        ("coal_seed_hybrid", "topic_hybrid", timedelta(hours=4, minutes=40), 1820),
    ]
    for run_id, topic_id, age, duration_ms in history:
        engine.seed_demo_run(
            topics[topic_id],
            run_id=run_id,
            created_at=_iso(now - age),
            duration_ms=duration_ms,
        )


def seed_if_empty(store: Store, engine: CouncilEngine) -> None:
    """Populate a first-run queue and three historical council runs."""
    if store.list_incidents():
        return
    now = datetime.now(timezone.utc)
    incidents = build_seed_incidents(now)
    store.add_incidents(incidents)

    by_id = {incident["id"]: incident for incident in incidents}
    history = [
        ("run_seed_phish", "inc_seed_phish", 38, 2130),
        ("run_seed_intrusion", "inc_seed_intrusion", 18, 1490),
        ("run_seed_exfil", "inc_seed_exfil", 4, 870),
    ]
    for run_id, incident_id, minutes_ago, duration_ms in history:
        engine.seed_demo_run(
            by_id[incident_id],
            run_id=run_id,
            created_at=_iso(now - timedelta(minutes=minutes_ago)),
            duration_ms=duration_ms,
        )

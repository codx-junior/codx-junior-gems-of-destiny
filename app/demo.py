"""The drill engine: a deterministic, offline simulation of the council.

It exists so the product is useful before any model keys are configured. Every
output it produces is clearly labelled as drill mode, and the content is
deliberately generic about real-world telemetry: it never invents live
enrichment results. The same structured contract is used by the live adapters,
which means the fusion core can be exercised end to end without the network.
"""

from __future__ import annotations

from typing import Any

from .gems import CAPABILITY_LABELS, GEMS_BY_ID, Gem
from .routing import KINDS
from .text import classify_indicator, clamp, truncate

CONFIDENCE_OFFSET = {
    "diamond": 0.03,
    "sapphire": 0.0,
    "emerald": -0.04,
    "ruby": -0.02,
    "topaz": -0.01,
    "amethyst": -0.035,
    "opal": -0.06,
}

SCENARIOS: dict[str, dict[str, Any]] = {
    "phishing": {
        "verdict": "credential_phishing",
        "verdict_label": "Credential phishing",
        "headline": "Credential-harvesting phishing campaign",
        "stage": "Initial Access",
        "confidence": 0.86,
        "summary": (
            "The messages impersonate the finance team and steer staff to a lookalike "
            "identity-provider page built to harvest passwords and session cookies."
        ),
        "root_cause": (
            "A lookalike sign-in page is harvesting credentials and session cookies, then "
            "redirecting victims to the real identity provider. The sender domain and the "
            "landing page appear to belong to the same campaign."
        ),
        "impact": (
            "At least one finance mailbox may already be accessible; payment fraud and "
            "follow-on phishing to suppliers are the likely next harms."
        ),
        "next_move": (
            "Use any captured session to read finance mail, register a new MFA method, and "
            "send payment-redirect messages to suppliers."
        ),
        "privacy_note": (
            "Finance mailboxes contain supplier bank details and staff personal data. Limit "
            "evidence exports to the messages and identity events needed, record who accessed "
            "them, and avoid forwarding live phishing links."
        ),
        "code_note": (
            "No binary was supplied. The lure should still be opened only in an isolated "
            "browser: cloned sign-in pages often collect credentials server-side and may "
            "profile the victim's browser."
        ),
        "osint_note": (
            "The sender domain, reply-to domain, and landing-page host should be pivoted "
            "together through passive DNS, certificate history, and mail-authentication data. "
            "Matching infrastructure across other recipients would turn a single report into a campaign."
        ),
        "telemetry": (
            "Join mail-gateway delivery logs, URL-click signals, and identity-provider sign-in "
            "logs. The decisive pivot is a successful login from an unusual location or a new "
            "MFA method registered in the hours after the click."
        ),
        "evidence": [
            "Lookalike sender domain impersonating the finance team",
            "Urgent payment language with a compressed deadline",
            "At least one recipient reported a credential prompt at a cloned login page",
        ],
        "control": (
            "Reset the affected credentials, revoke active sessions, require phishing-resistant "
            "MFA, and quarantine matching messages from all mailboxes."
        ),
        "dissent": {
            "opal": {
                "verdict": "suspicious_phishing",
                "label": "Suspicious phishing (compromise unconfirmed)",
                "confidence": 0.64,
                "caveat": (
                    "One reported click does not prove credential submission. Confirm the "
                    "campaign is not an approved simulation and check identity-provider logs "
                    "before declaring an account compromised."
                ),
            }
        },
    },
    "malware": {
        "verdict": "malware_execution",
        "verdict_label": "Malware execution with C2",
        "headline": "Endpoint malware with command-and-control",
        "stage": "Execution / Command and Control",
        "confidence": 0.82,
        "summary": (
            "An endpoint ran a suspicious loader outside change control that established "
            "periodic outbound command-and-control. The pattern is consistent with a commodity "
            "loader and possible infostealer activity."
        ),
        "root_cause": (
            "A user-mode loader resolved a rarely seen domain and began beaconing. The initial "
            "access vector is not yet established from the supplied endpoint telemetry."
        ),
        "impact": (
            "The host may expose browser sessions, saved credentials, and mounted file shares. "
            "No lateral movement is visible in the supplied evidence."
        ),
        "next_move": (
            "Harvest browser credentials and cookies, then try the same credentials against "
            "remote-access and file-share services."
        ),
        "privacy_note": (
            "Endpoint evidence can contain personal browser data and unrelated files. Export "
            "only the artifacts needed, hash them before analysis, and log every copy."
        ),
        "code_note": (
            "The process chain suggests an unsigned loader with in-memory execution. No payload "
            "sample was provided, so static conclusions about capability remain provisional."
        ),
        "osint_note": (
            "Pivot the C2 domain and any file hashes through passive DNS, certificate history, "
            "and trusted threat-intelligence feeds. A recent registration with shared "
            "infrastructure would raise confidence, but that requires live enrichment."
        ),
        "telemetry": (
            "Join EDR process lineage with DNS and proxy logs on the C2 domain. The decisive "
            "pivots are the parent process, the user account, and any other host resolving the "
            "same domain."
        ),
        "evidence": [
            "Unsigned binary spawned from a user-writable temp path",
            "Periodic outbound connection to a newly seen domain",
            "Credential-access telemetry near the same process tree",
        ],
        "control": (
            "Isolate the endpoint, preserve volatile evidence, block the C2 indicators, and "
            "reset every credential used from that host."
        ),
        "dissent": {
            "ruby": {
                "verdict": "suspicious_execution",
                "label": "Suspicious execution (payload not sampled)",
                "confidence": 0.66,
                "caveat": (
                    "No payload sample was supplied. The command line and process chain are "
                    "suspicious, but static code conclusions need the preserved binary."
                ),
            }
        },
    },
    "ransomware": {
        "verdict": "ransomware_staging",
        "verdict_label": "Ransomware staging and encryption",
        "headline": "Ransomware staging with recovery inhibition",
        "stage": "Impact",
        "confidence": 0.9,
        "summary": (
            "Canary files were modified with a known ransomware extension and shadow copies were "
            "deleted minutes earlier. The evidence strongly suggests active ransomware staging, "
            "with encryption beginning on the file server."
        ),
        "root_cause": (
            "An interactive process with backup and service permissions deleted recovery points "
            "and began encrypting shared storage. The identity and entry vector behind that "
            "process are not yet confirmed."
        ),
        "impact": (
            "Shared finance data and backups are at immediate risk; encryption may spread to "
            "domain-joined hosts and mounted volumes."
        ),
        "next_move": (
            "Encrypt remaining volumes, disable recovery services, and push a ransom note to "
            "accessible shares before the organization can isolate the network segment."
        ),
        "privacy_note": (
            "File contents and backups include employee and customer records. Keep recovery "
            "copies under restricted access and preserve the ransom note as evidence without "
            "executing it."
        ),
        "code_note": (
            "No ransomware binary was supplied. The extension and shadow-copy deletion are "
            "behavioral indicators; a sample would be needed to attribute the family."
        ),
        "osint_note": (
            "Once a ransom-note hash or file extension is available, pivot it through trusted "
            "malware-intelligence services. Check family matches, but never contact the actor "
            "through links in a ransom note."
        ),
        "telemetry": (
            "Correlate file-server audit logs, EDR process lineage, and backup-service logs. "
            "Identify the account and process that deleted shadow copies; that is the pivot to "
            "the entry point."
        ),
        "evidence": [
            "Canary file renamed with a known ransomware extension",
            "Volume shadow copies deleted minutes before encryption",
            "Encryption process spawned from a service context",
        ],
        "control": (
            "Disconnect affected hosts and shares from the network, preserve recovery points "
            "that still exist, revoke privileged sessions, and activate the recovery plan "
            "before rebuilding anything."
        ),
        "dissent": {
            "amethyst": {
                "verdict": "pre_ransomware_staging",
                "label": "Pre-ransomware staging (impact unconfirmed)",
                "confidence": 0.68,
                "caveat": (
                    "Canary modifications can come from an authorized backup or encryption test. "
                    "Verify the process identity, change record, and backup status before "
                    "declaring widescale impact."
                ),
            }
        },
    },
    "intrusion": {
        "verdict": "intrusion_with_c2",
        "verdict_label": "Intrusion with C2 beaconing",
        "headline": "Intrusion with command-and-control beaconing",
        "stage": "Command and Control",
        "confidence": 0.84,
        "summary": (
            "A workstation is beaconing to a rare external endpoint while remote-management "
            "activity and credential-access telemetry share the same time window. This is "
            "consistent with an active intrusion in command-and-control."
        ),
        "root_cause": (
            "An attacker likely obtained valid credentials and is using a remote-management tool "
            "for access while a separate process beacons for tasking. The initial access vector "
            "remains unconfirmed."
        ),
        "impact": (
            "The host and the compromised identity may provide a path to file shares and "
            "administrative systems; no data loss is confirmed."
        ),
        "next_move": (
            "Move laterally with the compromised identity, establish a second access path, and "
            "stage data from shares the account can reach."
        ),
        "privacy_note": (
            "Network and EDR evidence may capture user content. Retain only the relevant "
            "sessions and avoid broad packet capture unless the incident requires it."
        ),
        "code_note": (
            "No implant sample was supplied. The beacon and service-creation indicators are "
            "behavioral; tooling identification needs the binary and its command line."
        ),
        "osint_note": (
            "Pivot the rare destination through passive DNS and certificate data, then compare "
            "it with the remote-management service's expected provider ranges. Infrastructure "
            "overlap with other alerts would raise confidence."
        ),
        "telemetry": (
            "Join EDR process lineage, DNS, and proxy logs around the beacon interval with "
            "authentication and remote-management logs. The decisive pivot is where the valid "
            "credentials were first used."
        ),
        "evidence": [
            "Periodic HTTPS beacon to a domain rarely seen in the environment",
            "New service created through a remote-management tool",
            "Credential-dumping telemetry near the same time window",
        ],
        "control": (
            "Isolate the workstation, disable the compromised identity, terminate unauthorized "
            "remote-management sessions, and hunt for the same beacon and persistence on other hosts."
        ),
        "dissent": {
            "sapphire": {
                "verdict": "suspicious_beaconing",
                "label": "Suspicious beaconing (intrusion unconfirmed)",
                "confidence": 0.7,
                "caveat": (
                    "Beaconing alone can be a sanctioned remote-management or software-update "
                    "service. Confirm the tool's ownership and the user's expected activity "
                    "before declaring an intrusion."
                ),
            }
        },
    },
    "data-exfiltration": {
        "verdict": "data_exfiltration",
        "verdict_label": "Data exfiltration",
        "headline": "Likely data exfiltration and public exposure",
        "stage": "Exfiltration",
        "confidence": 0.82,
        "summary": (
            "A large outbound transfer left for an unapproved storage service while a public "
            "object listing exposed a customer export archive. Together these indicate likely "
            "data exfiltration or exposure requiring immediate scoping."
        ),
        "root_cause": (
            "An internal identity or service account used a permitted egress path to copy "
            "customer export data to external storage, and the archive was also left publicly "
            "listable. The actor and the credentials used are not yet established."
        ),
        "impact": (
            "Customer records and possibly regulated personal data may be outside the "
            "organization's control. The full record count is not established by the supplied evidence."
        ),
        "next_move": (
            "Download the exposed objects, remove them from the organization's environment, and "
            "use them for leverage. Third parties may also discover the exposure at any time."
        ),
        "privacy_note": (
            "The exported archive likely contains names, contact details, and account data. "
            "Identify record categories and legal notification obligations before sharing "
            "evidence widely."
        ),
        "code_note": (
            "No malicious code is required for this pattern. Review the export job, API keys, "
            "and access policy to distinguish misconfiguration from deliberate misuse."
        ),
        "osint_note": (
            "Search for the archive's bucket or domain in public exposure indexes and "
            "search-engine caches. If objects are still reachable, preserve a small sample of "
            "headers and URLs before takedown."
        ),
        "telemetry": (
            "Join storage audit logs, data-transfer logs, and identity sessions for the "
            "exporting account. The decisive pivots are who initiated the transfer and what "
            "credentials or tokens were used."
        ),
        "evidence": [
            "Large outbound transfer to an unapproved storage service",
            "Customer export archive is publicly listable",
            "Access logging was disabled shortly before the exposure",
        ],
        "control": (
            "Remove public access, rotate the credentials used for the export, block the "
            "external destination, and preserve transfer and access logs before remediation."
        ),
        "dissent": {
            "opal": {
                "verdict": "possible_data_exposure",
                "label": "Possible data exposure (exfiltration unconfirmed)",
                "confidence": 0.67,
                "caveat": (
                    "A public archive proves exposure, not who accessed it or whether the "
                    "outbound transfer carried the same data. Establish access-log coverage and "
                    "record categories before notifying."
                ),
            }
        },
    },
    "vulnerability": {
        "verdict": "critical_vulnerability",
        "verdict_label": "Critical exploitable vulnerability",
        "headline": "Critical authentication bypass on an internet-facing gateway",
        "stage": "Potential Initial Access",
        "confidence": 0.88,
        "summary": (
            "An internet-facing VPN gateway contains an authentication bypass reachable without "
            "credentials. Supplied logs show no exploitation attempts yet, but the exposure is "
            "critical and patch urgency is immediate."
        ),
        "root_cause": (
            "The service accepts a crafted request path that reaches administrative functions "
            "before authentication, and that code path is exposed to the internet."
        ),
        "impact": (
            "An unauthenticated attacker could gain administrative access to the VPN gateway "
            "and its protected network. No successful exploitation is visible in the supplied logs."
        ),
        "next_move": (
            "Scan for the vulnerable version, exploit the bypass, and establish persistence "
            "through a local account before defenders patch."
        ),
        "privacy_note": (
            "Exploit-success logs and internal IP addresses are sensitive. Share them only with "
            "responders and record who accessed them."
        ),
        "code_note": (
            "The vulnerable request path bypasses the authentication check. This is a code-level "
            "flaw rather than a malware behavior; patching or disabling the feature is the priority."
        ),
        "osint_note": (
            "Check the vendor advisory and exposed-version data, and review external scanning "
            "reports for the vulnerable service. Do not probe third-party systems to validate exposure."
        ),
        "telemetry": (
            "Review WAF, VPN, and reverse-proxy logs for requests whose path reaches the admin "
            "function without an authenticated session. The decisive pivot is any successful "
            "response to that pattern."
        ),
        "evidence": [
            "Internet-facing VPN gateway runs a version named in a critical advisory",
            "Unauthenticated request reaches an administrative function",
            "No exploitation attempts visible in the supplied logs",
        ],
        "control": (
            "Apply the vendor fix or disable the affected feature immediately, restrict "
            "management access, rotate VPN credentials and certificates, and review logs for exploitation."
        ),
        "dissent": {
            "topaz": {
                "verdict": "unverified_vulnerability",
                "label": "Unverified vulnerability (no exploitation observed)",
                "confidence": 0.64,
                "caveat": (
                    "No exploitation traffic appears in the supplied logs. Confirm the version "
                    "and reproduction against the actual configuration, and get the logs' time "
                    "coverage before assuming the service is untouched."
                ),
            }
        },
    },
    "supply-chain": {
        "verdict": "supply_chain_compromise",
        "verdict_label": "Supply-chain compromise",
        "headline": "Likely supply-chain compromise in the build path",
        "stage": "Initial Access",
        "confidence": 0.8,
        "summary": (
            "A dependency version published outside the project's normal release window runs a "
            "post-install script that contacts an unknown domain, and the build runner holds "
            "production secrets. This is consistent with a supply-chain compromise."
        ),
        "root_cause": (
            "A compromised or malicious package release executed during installation in CI, "
            "where it could access build credentials and artifacts. The distribution path and "
            "scope of secret exposure are not yet established."
        ),
        "impact": (
            "Production secrets, signing keys, and build artifacts may be exposed; downstream "
            "customers could receive tampered builds."
        ),
        "next_move": (
            "Use the build credentials to publish a tampered version or read production data "
            "before credential rotation."
        ),
        "privacy_note": (
            "CI logs and artifacts may contain secrets and customer data. Restrict access to "
            "the build investigation and redact credentials from any shared excerpts."
        ),
        "code_note": (
            "The package's post-install script makes outbound network calls and runs outside "
            "expected install behavior. Treat the package and lockfile as untrusted until reviewed."
        ),
        "osint_note": (
            "Compare the package's publication history, maintainer accounts, and repository "
            "provenance with prior releases. Check registry advisories for the exact version and hash."
        ),
        "telemetry": (
            "Join CI job logs, package-manager network telemetry, and registry audit data. The "
            "decisive pivots are which jobs installed the version and which secrets those jobs "
            "could read."
        ),
        "evidence": [
            "Dependency post-install script contacts an unknown domain",
            "Package version published outside the normal release window",
            "Build runner can read production secrets",
        ],
        "control": (
            "Freeze deployments, block the package version and domain, rotate CI and production "
            "secrets reachable from the build runner, and rebuild artifacts from a clean baseline."
        ),
        "dissent": {
            "ruby": {
                "verdict": "suspicious_dependency",
                "label": "Suspicious dependency (compromise unconfirmed)",
                "confidence": 0.68,
                "caveat": (
                    "A post-install network call can be legitimate telemetry. Review the script, "
                    "package provenance, and registry metadata fully before declaring the build "
                    "supply chain compromised."
                ),
            }
        },
    },
    "insider": {
        "verdict": "insider_data_misuse",
        "verdict_label": "Insider data access or misuse",
        "headline": "Suspected insider data misuse",
        "stage": "Collection / Exfiltration",
        "confidence": 0.79,
        "summary": (
            "An employee downloaded bulk customer records outside normal hours and synced them "
            "to a personal cloud destination from a corporate device. The pattern is consistent "
            "with insider data misuse."
        ),
        "root_cause": (
            "A user with legitimate access to customer records used approved tools for an "
            "unusual bulk export, then moved data to a personal destination. Intent and "
            "authorization are not established by the evidence alone."
        ),
        "impact": (
            "Customer personal data may be outside company control; other records and users' "
            "data could be at risk if access is not contained."
        ),
        "next_move": (
            "Move the data off company systems, delete local traces, and avoid further bulk "
            "exports until access is revoked."
        ),
        "privacy_note": (
            "This case involves employee monitoring and customer personal data. Limit access to "
            "HR, legal, and investigators, and avoid broad mailbox searches without authorization."
        ),
        "code_note": (
            "No malware is suggested. Review export tooling, DLP policy, and data-access "
            "permissions for control gaps."
        ),
        "osint_note": (
            "No external infrastructure pivot is central here. Check whether the personal "
            "destination is a sanctioned service and whether the employee's role required bulk access."
        ),
        "telemetry": (
            "Join data-access logs, endpoint DLP events, and cloud-sync logs. The decisive "
            "pivots are the record count, the destination owner, and whether the export matched "
            "a legitimate business task."
        ),
        "evidence": [
            "Bulk customer-record export outside the employee's peer-group baseline",
            "Corporate endpoint sent an archive to a personal cloud service",
            "Download occurred outside the employee's normal working hours",
        ],
        "control": (
            "Preserve logs and device evidence under legal hold, restrict the account's access, "
            "involve HR and legal, and avoid tipping off the employee before evidence is secured."
        ),
        "dissent": {
            "opal": {
                "verdict": "policy_violation",
                "label": "Policy violation (malicious intent unproven)",
                "confidence": 0.65,
                "caveat": (
                    "Intent is not established by usage data. A legitimate project or an "
                    "unapproved-but-benign workflow could produce the same pattern; involve HR "
                    "and legal before drawing conclusions about the employee."
                ),
            }
        },
    },
    "ddos": {
        "verdict": "ddos_attack",
        "verdict_label": "Distributed denial of service",
        "headline": "Volumetric denial-of-service against the edge",
        "stage": "Impact",
        "confidence": 0.9,
        "summary": (
            "Edge traffic is arriving from a wide spread of source networks, and SYN-flood "
            "patterns are exhausting connection state. The pattern is consistent with a "
            "distributed denial-of-service attack."
        ),
        "root_cause": (
            "A large set of coordinated sources is flooding the edge with connection requests. "
            "The botnet's composition and the actor behind it are not established by the supplied data."
        ),
        "impact": (
            "Public services may become unavailable; legitimate users and upstream providers "
            "may be affected by mitigation actions."
        ),
        "next_move": (
            "Sustain the flood while probing for a weaker application-layer target or a "
            "misconfigured origin that bypasses the scrubbing layer."
        ),
        "privacy_note": (
            "Flow records can identify individual users, including source addresses. Share only "
            "aggregated indicators with third parties and retain raw records under restricted access."
        ),
        "code_note": (
            "No code execution or payload is involved in the supplied evidence; the behavior is "
            "volumetric at the network layer."
        ),
        "osint_note": (
            "Check whether the traffic aligns with a known stress-test service or a declared "
            "test window, and characterize source ASNs through reputation data. Do not retaliate "
            "against source networks."
        ),
        "telemetry": (
            "Join edge flow logs, load-balancer metrics, and origin logs. The decisive pivots "
            "are attack vector, source distribution, and whether any request reaches the origin directly."
        ),
        "evidence": [
            "Traffic spike from a broad spread of source networks",
            "SYN-flood pattern exhausting connection state at the edge",
            "Attack synchronized with peak business hours",
        ],
        "control": (
            "Enable upstream scrubbing, rate-limit and challenge at the edge, protect the "
            "origin from direct access, and validate that legitimate traffic is restored before "
            "lifting controls."
        ),
        "dissent": {
            "amethyst": {
                "verdict": "possible_stress_test",
                "label": "Possible stress test (authorization unknown)",
                "confidence": 0.62,
                "caveat": (
                    "A stress test can look exactly like an attack. Confirm whether a load test "
                    "or provider exercise was authorized before attributing the traffic to an adversary."
                ),
            }
        },
    },
    "other": {
        "verdict": "needs_investigation",
        "verdict_label": "Needs investigation",
        "headline": "Unclassified signal requiring investigation",
        "stage": "Unknown",
        "confidence": 0.55,
        "summary": (
            "The submitted signal does not fit a known pattern. I would investigate it as "
            "suspicious activity until the asset owner can explain the observed behavior."
        ),
        "root_cause": "Not established from the supplied evidence.",
        "impact": "Unknown; scope depends on what the investigation confirms.",
        "next_move": (
            "Before acting broadly, establish whether the behavior corresponds to an approved "
            "administrative task or an authorized test."
        ),
        "privacy_note": (
            "Collect only the telemetry needed to scope the event and track access to any "
            "user-identifying evidence."
        ),
        "code_note": "No code or artifact was provided for review.",
        "osint_note": (
            "Enrich any supplied indicators with passive DNS and reputation data, but treat the "
            "results as leads rather than conclusions."
        ),
        "telemetry": (
            "Join identity, endpoint, and network logs for the affected asset over the period "
            "before and after the signal. The decisive pivot is the earliest unexplained change."
        ),
        "evidence": [
            "A signal was reported outside the normal baseline",
            "The asset owner has not yet confirmed an approved change",
            "No corroborating telemetry has been supplied yet",
        ],
        "control": (
            "Preserve the available evidence, confirm the asset owner and change record, and "
            "escalate to an incident manager if the activity cannot be explained."
        ),
        "dissent": {
            "amethyst": {
                "verdict": "insufficient_evidence",
                "label": "Insufficient evidence for a verdict",
                "confidence": 0.45,
                "caveat": (
                    "There is not enough evidence to call this malicious. Treat it as an "
                    "investigation lead and avoid disruptive containment unless new facts justify it."
                ),
            }
        },
    },
}

_GENERIC_FINDINGS: dict[str, tuple[str, str]] = {
    "strategy": (
        "Decision confidence",
        "I would revisit this verdict if the primary evidence were explained by an approved "
        "test or a known benign control. Until then I treat it as decision-grade.",
    ),
    "ir": (
        "Containment guardrails",
        "Containment should be reversible and evidence-preserving. Prefer scoped isolation, "
        "session revocation, and control changes that can be rolled back if the cause is benign.",
    ),
    "osint": (
        "Enrichment boundary",
        "No external enrichment was performed in drill mode. The pivots in my primary finding "
        "describe checks to run, not confirmed facts.",
    ),
    "code": (
        "Artifact confidence",
        "No sample was executed or reverse-engineered in drill mode. The artifact view is a "
        "hypothesis to validate against preserved evidence.",
    ),
    "network": (
        "Telemetry gaps",
        "This assessment trusts the supplied telemetry. Gaps in DNS, proxy, or EDR coverage "
        "could hide an earlier stage of the chain.",
    ),
    "adversary": (
        "Alternative hypothesis",
        "Before acting on the next-move prediction, rule out authorized testing and routine "
        "administration. The prediction is a planning aid, not an observed fact.",
    ),
    "privacy": (
        "Evidence custody",
        "Collect only what the response needs, hash and log artifacts, and delete extra copies "
        "when the case closes.",
    ),
}

_LENS_ACTIONS: dict[str, tuple[str, str]] = {
    "strategy": (
        "Stand up one incident command post and confirm decision rights before containment.",
        "The signal spans more than one discipline; uncoordinated containment creates gaps and "
        "destroys evidence.",
    ),
    "osint": (
        "Pivot and block supplied indicators across mail, DNS, proxy, and endpoint controls.",
        "Indicators become useful only when they are joined and actioned consistently across controls.",
    ),
    "code": (
        "Preserve relevant binaries, scripts, and build artifacts and review them in an isolated sandbox.",
        "Artifacts are fragile and may be needed to scope the incident; review must not alter them.",
    ),
    "network": (
        "Retain and correlate network telemetry for the affected asset and its peers.",
        "Network evidence is time-sensitive and often the fastest way to spot spread.",
    ),
    "privacy": (
        "Keep evidence copies need-to-know and record every export in the case log.",
        "Limits collateral exposure while preserving custody and trust.",
    ),
    "adversary": (
        "Hunt for the next-stage behaviors described in this assessment.",
        "Thinking one step ahead turns the assessment into proactive hunts rather than waiting "
        "for the next alert.",
    ),
}

_LENS_PRIORITY: dict[str, str] = {
    "strategy": "immediate",
    "ir": "immediate",
    "osint": "high",
    "code": "high",
    "network": "high",
    "adversary": "medium",
    "privacy": "medium",
}

_LENS_TITLES: dict[str, str] = {
    "strategy": "Attack-chain coherence",
    "ir": "Blast radius and containment priority",
    "osint": "Infrastructure and identity pivots",
    "code": "Artifact and payload assessment",
    "network": "Telemetry corroboration",
    "adversary": "Adversary next move",
    "privacy": "Data exposure and evidence handling",
}


def scenario_for(kind: str) -> dict[str, Any]:
    return SCENARIOS.get(kind, SCENARIOS["other"])


def _primary_detail(scenario: dict[str, Any], lens: str) -> str:
    if lens == "strategy":
        return (
            f"{scenario['summary']} That pattern sits at the {scenario['stage'].lower()} stage. "
            f"{scenario['root_cause']}"
        )
    if lens == "ir":
        return f"{scenario['impact']} The first containment move should be: {scenario['control']}"
    return {
        "osint": scenario["osint_note"],
        "code": scenario["code_note"],
        "network": scenario["telemetry"],
        "adversary": (
            f"{scenario['next_move']} I treat this as a planning assumption, not an observed action, "
            "and would build hunts around it."
        ),
        "privacy": scenario["privacy_note"],
    }[lens]


def demo_analysis(incident: dict[str, Any], gem: Gem, weight: float) -> dict[str, Any]:
    """Return one model's structured opinion in drill mode."""
    scenario = scenario_for(str(incident.get("kind", "other")))
    dissent = scenario.get("dissent", {}).get(gem.id)
    top_label = scenario["verdict_label"]
    if dissent:
        verdict = dissent["verdict"]
        verdict_label = dissent["label"]
        confidence = clamp(dissent["confidence"])
        summary = (
            f"I would not yet confirm the top verdict ({top_label}). My read is "
            f"{verdict_label.lower()} at {confidence:.0%} confidence, pending corroboration."
        )
    else:
        verdict = scenario["verdict"]
        verdict_label = top_label
        confidence = clamp(scenario["confidence"] + CONFIDENCE_OFFSET.get(gem.id, 0.0))
        summary = (
            f"I assess this as {verdict_label.lower()} at {confidence:.0%} confidence. "
            f"Strongest signal: {scenario['evidence'][0]}."
        )

    primary_detail = _primary_detail(scenario, gem.lens)
    generic_title, generic_detail = _GENERIC_FINDINGS[gem.lens]
    findings = [
        {"title": _LENS_TITLES[gem.lens], "detail": primary_detail, "confidence": round(confidence, 2)},
        {"title": generic_title, "detail": generic_detail, "confidence": round(max(0.4, confidence - 0.08), 2)},
    ]

    if gem.lens == "ir":
        action_text = scenario["control"]
        rationale = f"Directly addresses the immediate risk: {scenario['impact']}"
    elif gem.lens == "adversary":
        action_text, rationale = _LENS_ACTIONS["adversary"]
        rationale = f"{rationale} Predicted next move: {scenario['next_move']}"
    else:
        action_text, rationale = _LENS_ACTIONS[gem.lens]

    indicators = [
        {
            "type": classify_indicator(value),
            "value": truncate(value, 300),
            "verdict": "malicious" if scenario["verdict"] != "needs_investigation" else "suspicious",
        }
        for value in incident.get("indicators", [])[:30]
    ]

    caveats = [
        "Drill-mode output from the built-in simulator; no live model, external enrichment, "
        "or real telemetry was consulted.",
        "Validate the assumptions against your own logs, change records, and asset ownership.",
    ]
    if dissent:
        caveats.append(dissent["caveat"])

    reasoning = (
        f"As {gem.role}, I ran the evidence through the {CAPABILITY_LABELS[gem.lens].lower()} lens, "
        f"which carries {weight:.0%} of the routing weight for this signal. {primary_detail}"
    )

    return {
        "verdict": verdict,
        "verdict_label": verdict_label,
        "confidence": round(confidence, 3),
        "severity": incident.get("severity", scenario.get("severity", "medium")),
        "attack_stage": scenario["stage"],
        "summary": truncate(summary, 2000),
        "root_cause": truncate(scenario["root_cause"], 1000),
        "findings": findings,
        "indicators": indicators,
        "recommended_actions": [
            {
                "action": truncate(action_text, 300),
                "priority": _LENS_PRIORITY[gem.lens],
                "rationale": truncate(rationale, 600),
            }
        ],
        "reasoning": truncate(reasoning, 3000),
        "caveats": caveats,
    }


def scenario_label(kind: str) -> str:
    return KINDS.get(kind, KINDS["other"])["label"]


def all_models_demo(incident: dict[str, Any], weights: dict[str, float]) -> dict[str, dict[str, Any]]:
    return {
        gem_id: demo_analysis(incident, GEMS_BY_ID[gem_id], weights.get(gem_id, 0.0))
        for gem_id in GEMS_BY_ID
    }


all_gems_demo = all_models_demo

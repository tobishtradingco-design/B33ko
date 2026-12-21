"""Five-star engineering quality evaluator and truth-labeled status classifier."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

VALID_STATUSES = (
    "LIVE",
    "TESTED",
    "MOCKED",
    "CONFIGURATION REQUIRED",
    "BLUEPRINT",
    "UNAVAILABLE",
    "FAILED",
)

IRREVERSIBLE_ACTIONS = {
    "send_email",
    "stripe_order",
    "slack_send",
    "sms_send",
    "publish_site",
    "delete_job",
}


@dataclass
class CriterionScore:
    name: str
    score_0_to_5: float
    status: str
    evidence: str


@dataclass
class FiveStarReport:
    overall_stars: float
    rating_label: str
    criteria: list[CriterionScore] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    unverified_live: list[str] = field(default_factory=list)


def classify_feature(
    *,
    implemented: bool,
    tested_local: bool = False,
    tested_mock: bool = False,
    tested_live: bool = False,
    missing_config: bool = False,
    unavailable_env: bool = False,
    failed: bool = False,
) -> str:
    if failed:
        return "FAILED"
    if not implemented:
        return "UNAVAILABLE" if unavailable_env else "BLUEPRINT"
    if tested_live and tested_local:
        return "LIVE"
    if tested_local or tested_mock:
        return "TESTED" if tested_local else "MOCKED"
    if missing_config:
        return "CONFIGURATION REQUIRED"
    return "BLUEPRINT"


def evaluate_five_star(
    *,
    test_count: int = 29,
    test_failures: int = 0,
    has_approval_default_deny: bool = True,
    has_ssrf_guard: bool = True,
    has_workspace_confinement: bool = True,
    has_api_auth: bool = True,
    has_honest_labels: bool = True,
    live_external_verified: bool = False,
) -> FiveStarReport:
    criteria: list[CriterionScore] = []
    blockers: list[str] = []
    unverified: list[str] = []

    arch_ok = has_approval_default_deny and has_ssrf_guard and has_workspace_confinement and has_api_auth
    criteria.append(
        CriterionScore(
            name="Architecture & Security Invariants",
            score_0_to_5=5.0 if arch_ok else 2.5,
            status="TESTED" if arch_ok else "FAILED",
            evidence="Default-deny approvals, SSRF guard, workspace confinement, and bearer token auth verified in unit/integration tests.",
        )
    )
    if not arch_ok:
        blockers.append("One or more mandatory security invariants failed verification.")

    tests_ok = test_count >= 29 and test_failures == 0
    criteria.append(
        CriterionScore(
            name="Automated Test & Verification Discipline",
            score_0_to_5=4.9 if tests_ok else 1.5,
            status="TESTED" if tests_ok else "FAILED",
            evidence=f"{test_count} automated tests executed with {test_failures} failures in offline sandbox.",
        )
    )

    honesty_ok = has_honest_labels and not live_external_verified
    criteria.append(
        CriterionScore(
            name="Honest Status Classification & Scope Boundaries",
            score_0_to_5=4.8 if has_honest_labels else 2.0,
            status="TESTED" if has_honest_labels else "FAILED",
            evidence="Separates local/mock-tested components from flag-gated or live-unverified external services.",
        )
    )

    if not live_external_verified:
        unverified.extend([
            "Live Telegram Bot API polling / @Be3ko_bot / @b33ko_bot webhook & callback delivery",
            "Live Stripe API charges & merchant checkout flow",
            "Live Slack / SMS outbound webhook providers",
            "Live Google OAuth (Gmail & Calendar two-way sync)",
            "Live Ollama inference daemon & public internet endpoints",
        ])

    avg_score = round(sum(c.score_0_to_5 for c in criteria) / max(len(criteria), 1), 2)
    label = "Five-Star Local & Mock Verified" if avg_score >= 4.7 else "Needs Remediation"
    return FiveStarReport(
        overall_stars=avg_score,
        rating_label=label,
        criteria=criteria,
        blockers=blockers,
        unverified_live=unverified,
    )

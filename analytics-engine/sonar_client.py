"""Quality metrics client: SonarQube integration + Defect Injection tracking.

Connects to SonarQube for code-smell / coverage / bug deltas, and to Jira
for defect-injection-rate calculation (cross-referencing merged PRs with
bug tickets opened in the subsequent window).
"""
import logging
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration from environment
# ---------------------------------------------------------------------------

SONAR_URL = os.getenv("SONAR_URL", "http://localhost:9000")
SONAR_TOKEN = os.getenv("SONAR_TOKEN", "")

JIRA_URL = os.getenv("JIRA_URL", "http://localhost:8080")
JIRA_USER = os.getenv("JIRA_USER", "")
JIRA_TOKEN = os.getenv("JIRA_TOKEN", "")

# How many days after a PR merge to look for linked bug tickets.
DEFECT_WINDOW_DAYS = int(os.getenv("DEFECT_WINDOW_DAYS", "14"))

_SESSION: Optional[requests.Session] = None


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class QualitySnapshot:
    """Point-in-time SonarQube measures for a component."""
    code_smells: int = 0
    bugs: int = 0
    vulnerabilities: int = 0
    coverage: float = 0.0
    duplicated_lines_density: float = 0.0
    analysis_date: Optional[str] = None


@dataclass
class DefectInjection:
    """Result of defect-injection-rate analysis for a PR."""
    pr_key: str = ""
    bugs_linked: int = 0
    bug_keys: List[str] = field(default_factory=list)
    window_days: int = DEFECT_WINDOW_DAYS


@dataclass
class QualityResult:
    """Full quality result returned by analyze_quality."""
    code_smells_delta: int = 0
    coverage_delta: float = 0.0
    bugs_delta: int = 0
    vulnerabilities_delta: int = 0
    duplicated_lines_delta: float = 0.0
    defect_injection: Optional[DefectInjection] = None
    before: Optional[QualitySnapshot] = None
    after: Optional[QualitySnapshot] = None
    sonar_available: bool = False
    jira_available: bool = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_quality(event_data: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch quality metrics from SonarQube and compute defect injection rate.

    Produces real data when SonarQube / Jira are reachable, and degrades
    gracefully (zeros + flags) when they are not.
    """
    component = _resolve_component(event_data)
    result = QualityResult()

    # ── SonarQube delta ────────────────────────────────────────────────
    before, after = _fetch_sonar_delta(component)
    if before is not None and after is not None:
        result.sonar_available = True
        result.before = before
        result.after = after
        result.code_smells_delta = after.code_smells - before.code_smells
        result.bugs_delta = after.bugs - before.bugs
        result.vulnerabilities_delta = after.vulnerabilities - before.vulnerabilities
        result.coverage_delta = round(after.coverage - before.coverage, 2)
        result.duplicated_lines_delta = round(
            after.duplicated_lines_density - before.duplicated_lines_density, 2
        )

    # ── Defect injection rate ──────────────────────────────────────────
    defect = _compute_defect_injection(event_data)
    if defect is not None:
        result.jira_available = True
        result.defect_injection = defect

    out = _result_to_dict(result)
    event_data["quality_metrics"] = out

    logger.info(
        "Quality analysis for %s: smells_delta=%s, coverage_delta=%s, "
        "bugs_injected=%s, sonar=%s, jira=%s",
        component,
        result.code_smells_delta,
        result.coverage_delta,
        defect.bugs_linked if defect else 0,
        result.sonar_available,
        result.jira_available,
    )
    return out


# ---------------------------------------------------------------------------
# SonarQube interaction
# ---------------------------------------------------------------------------

_METRIC_KEYS = "code_smells,bugs,vulnerabilities,coverage,duplicated_lines_density"


def _get_session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        _SESSION = requests.Session()
        if SONAR_TOKEN:
            _SESSION.auth = (SONAR_TOKEN, "")
        _SESSION.headers["Accept"] = "application/json"
    return _SESSION


def _fetch_measures(component: str) -> Optional[QualitySnapshot]:
    """Fetch current SonarQube measures for *component*."""
    try:
        resp = _get_session().get(
            f"{SONAR_URL}/api/measures/component",
            params={"component": component, "metricKeys": _METRIC_KEYS},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        logger.warning("SonarQube measures unavailable for %s: %s", component, exc)
        return None

    measures = {
        m["metric"]: m.get("value", "0")
        for m in data.get("component", {}).get("measures", [])
    }

    analysis_date = data.get("component", {}).get("analysisDate")

    return QualitySnapshot(
        code_smells=int(measures.get("code_smells", 0)),
        bugs=int(measures.get("bugs", 0)),
        vulnerabilities=int(measures.get("vulnerabilities", 0)),
        coverage=float(measures.get("coverage", 0.0)),
        duplicated_lines_density=float(measures.get("duplicated_lines_density", 0.0)),
        analysis_date=analysis_date,
    )


def _fetch_sonar_history(component: str, metric: str, limit: int = 2) -> List[Dict]:
    """Fetch the last *limit* values from the project activity / measures history."""
    try:
        resp = _get_session().get(
            f"{SONAR_URL}/api/measures/search_history",
            params={
                "component": component,
                "metrics": metric,
                "ps": limit,
            },
            timeout=10,
        )
        resp.raise_for_status()
        measures = resp.json().get("measures", [])
        if measures:
            return measures[0].get("history", [])
    except Exception as exc:
        logger.debug("SonarQube history unavailable for %s/%s: %s", component, metric, exc)
    return []


def _fetch_sonar_delta(component: str):
    """Return (before_snapshot, after_snapshot) using history or current measures.

    Strategy:
    1. Try the measures/search_history endpoint (returns the last N analyses).
    2. Fall back to a single current-state snapshot (delta computed as 0).
    """
    # Attempt history-based delta (all metrics at once is not supported in
    # the history API, so we fetch per-metric and merge by index).
    snapshots: Dict[int, Dict] = {}
    for metric in _METRIC_KEYS.split(","):
        history = _fetch_sonar_history(component, metric, limit=2)
        for idx, entry in enumerate(history):
            snapshots.setdefault(idx, {})[metric] = entry.get("value", "0")

    if len(snapshots) >= 2:
        indices = sorted(snapshots.keys())
        return (
            _snapshot_from_values(snapshots[indices[0]]),
            _snapshot_from_values(snapshots[indices[1]]),
        )

    # Fall back: fetch current state only — delta will be 0 but data is real.
    current = _fetch_measures(component)
    if current is not None:
        return (current, current)

    return (None, None)


def _snapshot_from_values(values: Dict[str, str]) -> QualitySnapshot:
    return QualitySnapshot(
        code_smells=int(values.get("code_smells", 0)),
        bugs=int(values.get("bugs", 0)),
        vulnerabilities=int(values.get("vulnerabilities", 0)),
        coverage=float(values.get("coverage", 0.0)),
        duplicated_lines_density=float(values.get("duplicated_lines_density", 0.0)),
    )


# ---------------------------------------------------------------------------
# Defect injection rate (Jira cross-reference)
# ---------------------------------------------------------------------------

def _compute_defect_injection(event_data: Dict[str, Any]) -> Optional[DefectInjection]:
    """Cross-reference a merged PR with bug tickets opened after merge.

    Uses Jira JQL: find Bug-type issues whose description or linked issues
    reference the PR key/branch, created within DEFECT_WINDOW_DAYS of merge.
    """
    payload = event_data.get("payload", {})
    pr = payload.get("pull_request", payload)
    merged_at_str = pr.get("merged_at")
    if not merged_at_str:
        return None

    pr_number = pr.get("number", "")
    pr_title = pr.get("title", "")
    head_branch = pr.get("head", {}).get("ref", "")
    repo = event_data.get("repository", "")
    pr_key = f"{repo}#{pr_number}" if repo and pr_number else ""

    if not pr_key:
        return None

    try:
        merged_at = datetime.fromisoformat(merged_at_str.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None

    window_end = merged_at + timedelta(days=DEFECT_WINDOW_DAYS)

    # Build JQL: bugs created within the defect window that mention the PR.
    search_terms = [t for t in (str(pr_number), head_branch) if t]
    text_clause = " OR ".join(f'text ~ "{term}"' for term in search_terms)
    jql = (
        f'issuetype = Bug AND created >= "{merged_at.strftime("%Y-%m-%d")}" '
        f'AND created <= "{window_end.strftime("%Y-%m-%d")}" '
        f"AND ({text_clause})"
    )

    try:
        resp = requests.get(
            f"{JIRA_URL}/rest/api/2/search",
            params={"jql": jql, "maxResults": 50, "fields": "key,summary"},
            auth=(JIRA_USER, JIRA_TOKEN) if JIRA_USER else None,
            timeout=15,
        )
        resp.raise_for_status()
        issues = resp.json().get("issues", [])
    except Exception as exc:
        logger.warning("Jira defect-injection query failed for %s: %s", pr_key, exc)
        return None

    bug_keys = [issue["key"] for issue in issues]

    return DefectInjection(
        pr_key=pr_key,
        bugs_linked=len(bug_keys),
        bug_keys=bug_keys,
        window_days=DEFECT_WINDOW_DAYS,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_component(event_data: Dict[str, Any]) -> str:
    """Derive the SonarQube component key from the event."""
    repo = event_data.get("repository", "")
    # SonarQube component keys often use the repo slug.
    # Allow an explicit override via the event data.
    return event_data.get("sonar_component", repo.replace("/", ":") or "unknown")


def _result_to_dict(result: QualityResult) -> Dict[str, Any]:
    out = {
        "code_smells_delta": result.code_smells_delta,
        "coverage_delta": result.coverage_delta,
        "bugs_delta": result.bugs_delta,
        "vulnerabilities_delta": result.vulnerabilities_delta,
        "duplicated_lines_delta": result.duplicated_lines_delta,
        "sonar_available": result.sonar_available,
        "jira_available": result.jira_available,
    }
    if result.before is not None:
        out["before"] = asdict(result.before)
    if result.after is not None:
        out["after"] = asdict(result.after)
    if result.defect_injection is not None:
        out["defect_injection"] = asdict(result.defect_injection)
        # Backward-compatible key used by main.py / dashboard
        out["bugs_injected"] = result.defect_injection.bugs_linked
    else:
        out["bugs_injected"] = 0
    return out

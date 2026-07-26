"""Velocity calculator: story-point accounting with squashed-commit filtering.

The key anti-gaming idea: raw story points are discounted when the work was
spread across dozens of trivial micro-commits (typo fixes, formatting, WIP)
rather than meaningful functional changes.  This prevents gaming via commit
inflation.

The module:
1.  Reads story-point and sprint data from the Jira webhook payload.
2.  Queries Git log (via subprocess) for commits linked to the Jira ticket.
3.  Classifies each commit as *functional* or *noise* using message heuristics
    and an optional tree-sitter diff-size check.
4.  Computes a quality-adjusted velocity score.
"""
import logging
import math
import os
import re
import subprocess
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Path to the bare/mirror clone of the repo (set per-repo at deploy time).
GIT_REPO_PATH = os.getenv("GIT_REPO_PATH", "")

# Jira custom-field ID for story points (varies per Jira instance).
STORY_POINTS_FIELD = os.getenv("JIRA_STORY_POINTS_FIELD", "customfield_10016")

# Commits below this diff-size threshold (in non-blank lines) are noise.
NOISE_DIFF_THRESHOLD = int(os.getenv("VELOCITY_NOISE_DIFF_THRESHOLD", "5"))

# Minimum functional-commit ratio before we start discounting velocity.
FUNCTIONAL_RATIO_FLOOR = float(os.getenv("VELOCITY_FUNC_RATIO_FLOOR", "0.30"))

# Regex patterns that flag a commit message as noise / micro-commit.
_NOISE_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"^fix\s*typo",
        r"^typo\b",
        r"^wip\b",
        r"^fixup[!:]?\s",
        r"^squash[!:]?\s",
        r"^fmt\b",
        r"^format\b",
        r"^lint\b",
        r"^whitespace\b",
        r"^nit\b",
        r"^style\b",
        r"^revert\b.*revert",
        r"^merge branch\b",
        r"^auto.?generated",
    ]
]


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class CommitInfo:
    """Parsed Git commit information."""
    sha: str
    message: str
    diff_lines: int = 0
    is_functional: bool = True


@dataclass
class VelocityResult:
    """Detailed velocity breakdown."""
    raw_story_points: float = 0.0
    effective_points: float = 0.0
    total_commits: int = 0
    functional_commits: int = 0
    noise_commits: int = 0
    functional_ratio: float = 1.0
    discount_factor: float = 1.0
    issue_key: str = ""
    sprint_name: str = ""
    commits: List[CommitInfo] = field(default_factory=list)
    git_available: bool = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def calculate_velocity(event_data: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate quality-adjusted velocity from a Jira event payload.

    Returns a dict (not just a scalar) so that the caller can store
    the full breakdown alongside the headline number.
    """
    logger.info("Calculating velocity from Jira payload")

    payload = event_data.get("payload", {})
    issue = payload.get("issue", {})
    fields = issue.get("fields", {})

    story_points = _read_story_points(fields)
    status = (fields.get("status") or {}).get("name", "")
    issue_key = issue.get("key", "")
    sprint_name = _read_sprint_name(fields)

    result = VelocityResult(
        raw_story_points=story_points,
        issue_key=issue_key,
        sprint_name=sprint_name,
    )

    # Only credit velocity when the ticket is Done.
    if status.lower() not in ("done", "closed", "resolved"):
        out = _result_to_dict(result)
        event_data["velocity_metrics"] = out
        return out

    # ── Git commit analysis (squashed-commit filter) ───────────────────
    commits = _fetch_commits_for_ticket(issue_key)
    if commits is not None:
        result.git_available = True
        result.commits = commits
        result.total_commits = len(commits)
        result.functional_commits = sum(1 for c in commits if c.is_functional)
        result.noise_commits = result.total_commits - result.functional_commits

        if result.total_commits > 0:
            result.functional_ratio = round(
                result.functional_commits / result.total_commits, 3
            )
        else:
            result.functional_ratio = 1.0

        result.discount_factor = _compute_discount(
            result.functional_ratio, result.total_commits
        )
    else:
        # Git unavailable — no discount applied, raw points pass through.
        result.discount_factor = 1.0

    result.effective_points = round(story_points * result.discount_factor, 2)

    out = _result_to_dict(result)
    event_data["velocity_metrics"] = out

    logger.info(
        "Velocity for %s: raw=%.1f, effective=%.2f (discount=%.2f, "
        "functional=%d/%d), git=%s",
        issue_key,
        story_points,
        result.effective_points,
        result.discount_factor,
        result.functional_commits,
        result.total_commits,
        result.git_available,
    )
    return out


# ---------------------------------------------------------------------------
# Git integration
# ---------------------------------------------------------------------------

def _fetch_commits_for_ticket(issue_key: str) -> Optional[List[CommitInfo]]:
    """Find Git commits whose message contains *issue_key* and classify them."""
    if not GIT_REPO_PATH or not issue_key:
        return None

    try:
        # Use git log --grep to find commits that reference this ticket.
        # Output: sha\x00message\x00
        raw = subprocess.run(
            [
                "git", "log",
                "--all",
                f"--grep={issue_key}",
                "--format=%H%x00%s",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=GIT_REPO_PATH,
        )
        if raw.returncode != 0:
            logger.warning("git log failed (rc=%d): %s", raw.returncode, raw.stderr.strip())
            return None
    except FileNotFoundError:
        logger.warning("git binary not found; commit analysis skipped")
        return None
    except subprocess.TimeoutExpired:
        logger.warning("git log timed out for %s", issue_key)
        return None

    commits: List[CommitInfo] = []
    for line in raw.stdout.strip().splitlines():
        parts = line.split("\x00", 1)
        if len(parts) < 2:
            continue
        sha, message = parts[0], parts[1]
        diff_lines = _count_diff_lines(sha)
        is_functional = _classify_commit(message, diff_lines)
        commits.append(CommitInfo(
            sha=sha,
            message=message,
            diff_lines=diff_lines,
            is_functional=is_functional,
        ))

    return commits


def _count_diff_lines(sha: str) -> int:
    """Count non-blank added+removed lines in the commit's diff."""
    try:
        raw = subprocess.run(
            ["git", "diff", "--stat", "--shortstat", f"{sha}^..{sha}"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=GIT_REPO_PATH,
        )
        if raw.returncode != 0:
            return 0
        # Parse the shortstat line: " 3 files changed, 12 insertions(+), 4 deletions(-)"
        match = re.search(
            r"(\d+)\s+insertion.*?(\d+)\s+deletion", raw.stdout
        )
        if match:
            return int(match.group(1)) + int(match.group(2))
        # Sometimes only insertions or only deletions are present
        ins = re.search(r"(\d+)\s+insertion", raw.stdout)
        dels = re.search(r"(\d+)\s+deletion", raw.stdout)
        return (int(ins.group(1)) if ins else 0) + (int(dels.group(1)) if dels else 0)
    except Exception:
        return 0


def _classify_commit(message: str, diff_lines: int) -> bool:
    """Return True if the commit is *functional* (not noise).

    A commit is noise if:
    - Its message matches a known noise pattern (typo, wip, fmt, …), OR
    - Its diff is below the noise threshold (tiny cosmetic change).
    """
    msg = message.strip()
    for pattern in _NOISE_PATTERNS:
        if pattern.search(msg):
            return False

    if 0 < diff_lines < NOISE_DIFF_THRESHOLD:
        return False

    return True


# ---------------------------------------------------------------------------
# Discount computation
# ---------------------------------------------------------------------------

def _compute_discount(functional_ratio: float, total_commits: int) -> float:
    """Compute a velocity discount factor in [0.0, 1.0].

    Rules:
    - If all commits are functional → no discount (1.0).
    - If functional_ratio is at or above the floor → no discount.
    - Below the floor, apply a smooth penalty using a logistic curve so the
      discount is harsh for extreme gaming (100 micro-commits, 0 functional)
      but gentle for normal development with a few typo-fix commits.
    - A single commit always gets full credit (no gaming signal).
    """
    if total_commits <= 1:
        return 1.0

    if functional_ratio >= FUNCTIONAL_RATIO_FLOOR:
        return 1.0

    # Logistic discount: maps [0, FLOOR) → (0.3, 1.0)
    # Normalized position: 0 = worst (ratio=0), 1 = at floor
    x = functional_ratio / FUNCTIONAL_RATIO_FLOOR
    # Smooth S-curve: 1 / (1 + e^(-k*(x-0.5))) scaled to [0.3, 1.0]
    k = 8.0
    sigmoid = 1.0 / (1.0 + math.exp(-k * (x - 0.5)))
    discount = 0.3 + 0.7 * sigmoid
    return round(discount, 3)


# ---------------------------------------------------------------------------
# Jira field extraction helpers
# ---------------------------------------------------------------------------

def _read_story_points(fields: Dict[str, Any]) -> float:
    """Extract story points, checking the configured custom field and fallbacks."""
    sp = fields.get(STORY_POINTS_FIELD)
    if sp is not None:
        try:
            return float(sp)
        except (ValueError, TypeError):
            pass

    # Fallback: some Jira instances put story points in the "story_points" field
    # or inside a "storyPoints" property of the sprint data.
    for key in ("story_points", "storyPoints", "Story Points"):
        sp = fields.get(key)
        if sp is not None:
            try:
                return float(sp)
            except (ValueError, TypeError):
                pass

    return 0.0


def _read_sprint_name(fields: Dict[str, Any]) -> str:
    """Best-effort extraction of the sprint name from Jira fields."""
    sprint = fields.get("sprint")
    if isinstance(sprint, dict):
        return sprint.get("name", "")
    # Some payloads have a list of sprints in customfield_10020
    sprints = fields.get("customfield_10020")
    if isinstance(sprints, list) and sprints:
        last = sprints[-1]
        if isinstance(last, dict):
            return last.get("name", "")
        if isinstance(last, str):
            # Parse the stringified sprint: "com.atlassian.greenhopper...name=Sprint 5,..."
            match = re.search(r"name=([^,\]]+)", last)
            if match:
                return match.group(1)
    return ""


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def _result_to_dict(result: VelocityResult) -> Dict[str, Any]:
    return {
        "raw_story_points": result.raw_story_points,
        "effective_points": result.effective_points,
        "total_commits": result.total_commits,
        "functional_commits": result.functional_commits,
        "noise_commits": result.noise_commits,
        "functional_ratio": result.functional_ratio,
        "discount_factor": result.discount_factor,
        "issue_key": result.issue_key,
        "sprint_name": result.sprint_name,
        "git_available": result.git_available,
        # Backward-compatible scalar for main.py
        "velocity_delta": result.effective_points,
    }

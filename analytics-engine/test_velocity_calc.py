"""Tests for velocity_calc — squashed-commit filtering and discount logic."""
import unittest
from unittest import mock

import velocity_calc


class ClassifyCommitTests(unittest.TestCase):
    """Verify commit noise detection heuristics."""

    def test_functional_commit(self):
        self.assertTrue(velocity_calc._classify_commit("Implement user login flow", 50))

    def test_typo_fix_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("fix typo in README", 2))

    def test_wip_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("WIP: work in progress", 10))

    def test_fmt_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("fmt: auto-format", 30))

    def test_fixup_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("fixup! previous commit", 15))

    def test_merge_branch_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("Merge branch 'main' into feature", 0))

    def test_small_diff_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("Update config", 3))

    def test_zero_diff_is_functional(self):
        # diff_lines=0 means we couldn't measure; don't penalize.
        self.assertTrue(velocity_calc._classify_commit("Add feature X", 0))

    def test_lint_is_noise(self):
        self.assertFalse(velocity_calc._classify_commit("lint fixes", 20))


class ComputeDiscountTests(unittest.TestCase):
    """Verify the quality discount function."""

    def test_all_functional_no_discount(self):
        self.assertEqual(velocity_calc._compute_discount(1.0, 10), 1.0)

    def test_above_floor_no_discount(self):
        self.assertEqual(velocity_calc._compute_discount(0.5, 10), 1.0)

    def test_single_commit_no_discount(self):
        self.assertEqual(velocity_calc._compute_discount(0.0, 1), 1.0)

    def test_zero_functional_heavy_discount(self):
        discount = velocity_calc._compute_discount(0.0, 50)
        self.assertLess(discount, 0.5)
        self.assertGreater(discount, 0.0)

    def test_near_floor_mild_discount(self):
        discount = velocity_calc._compute_discount(0.25, 20)
        self.assertGreater(discount, 0.5)
        self.assertLessEqual(discount, 1.0)

    def test_discount_is_monotonic(self):
        """Higher functional ratio should give higher (or equal) discount."""
        d1 = velocity_calc._compute_discount(0.05, 20)
        d2 = velocity_calc._compute_discount(0.15, 20)
        d3 = velocity_calc._compute_discount(0.25, 20)
        self.assertLessEqual(d1, d2)
        self.assertLessEqual(d2, d3)


class ReadStoryPointsTests(unittest.TestCase):
    def test_reads_custom_field(self):
        fields = {"customfield_10016": 5}
        self.assertEqual(velocity_calc._read_story_points(fields), 5.0)

    def test_reads_fallback_field(self):
        fields = {"story_points": 3}
        self.assertEqual(velocity_calc._read_story_points(fields), 3.0)

    def test_returns_zero_when_missing(self):
        self.assertEqual(velocity_calc._read_story_points({}), 0.0)

    def test_handles_string_value(self):
        fields = {"customfield_10016": "8"}
        self.assertEqual(velocity_calc._read_story_points(fields), 8.0)


class ReadSprintNameTests(unittest.TestCase):
    def test_reads_dict_sprint(self):
        fields = {"sprint": {"name": "Sprint 5"}}
        self.assertEqual(velocity_calc._read_sprint_name(fields), "Sprint 5")

    def test_reads_stringified_sprint(self):
        fields = {
            "customfield_10020": [
                "com.atlassian.jira...id=42,name=Sprint 7,state=active"
            ]
        }
        self.assertEqual(velocity_calc._read_sprint_name(fields), "Sprint 7")

    def test_returns_empty_when_missing(self):
        self.assertEqual(velocity_calc._read_sprint_name({}), "")


class CalculateVelocityTests(unittest.TestCase):
    """Integration tests with mocked Git subprocess."""

    def _make_event(self, status="Done", story_points=5, issue_key="PROJ-42"):
        return {
            "payload": {
                "issue": {
                    "key": issue_key,
                    "fields": {
                        "customfield_10016": story_points,
                        "status": {"name": status},
                    },
                }
            }
        }

    def test_non_done_ticket_returns_zero(self):
        event = self._make_event(status="In Progress")
        result = velocity_calc.calculate_velocity(event)
        self.assertEqual(result["effective_points"], 0)

    @mock.patch.object(velocity_calc, "_fetch_commits_for_ticket", return_value=None)
    def test_git_unavailable_passes_raw_points(self, mock_fetch):
        event = self._make_event(story_points=8)
        result = velocity_calc.calculate_velocity(event)

        self.assertEqual(result["raw_story_points"], 8.0)
        self.assertEqual(result["effective_points"], 8.0)
        self.assertEqual(result["discount_factor"], 1.0)
        self.assertFalse(result["git_available"])

    @mock.patch.object(velocity_calc, "_fetch_commits_for_ticket")
    def test_all_functional_commits_full_credit(self, mock_fetch):
        mock_fetch.return_value = [
            velocity_calc.CommitInfo(sha="aaa", message="Implement feature", diff_lines=100, is_functional=True),
            velocity_calc.CommitInfo(sha="bbb", message="Add tests", diff_lines=80, is_functional=True),
        ]
        event = self._make_event(story_points=5)
        result = velocity_calc.calculate_velocity(event)

        self.assertEqual(result["effective_points"], 5.0)
        self.assertEqual(result["discount_factor"], 1.0)
        self.assertEqual(result["functional_commits"], 2)
        self.assertEqual(result["noise_commits"], 0)

    @mock.patch.object(velocity_calc, "_fetch_commits_for_ticket")
    def test_mostly_noise_commits_get_discounted(self, mock_fetch):
        # 1 functional commit, 9 noise commits → functional_ratio = 0.1
        commits = [
            velocity_calc.CommitInfo(sha="aaa", message="Implement feature", diff_lines=100, is_functional=True),
        ]
        for i in range(9):
            commits.append(
                velocity_calc.CommitInfo(sha=f"n{i}", message="fix typo", diff_lines=2, is_functional=False)
            )
        mock_fetch.return_value = commits

        event = self._make_event(story_points=5)
        result = velocity_calc.calculate_velocity(event)

        self.assertLess(result["effective_points"], 5.0)
        self.assertLess(result["discount_factor"], 1.0)
        self.assertEqual(result["functional_commits"], 1)
        self.assertEqual(result["noise_commits"], 9)
        self.assertTrue(result["git_available"])

    @mock.patch.object(velocity_calc, "_fetch_commits_for_ticket")
    def test_result_stored_on_event(self, mock_fetch):
        mock_fetch.return_value = []
        event = self._make_event()
        velocity_calc.calculate_velocity(event)
        self.assertIn("velocity_metrics", event)


if __name__ == "__main__":
    unittest.main()

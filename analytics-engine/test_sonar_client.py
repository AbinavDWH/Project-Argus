"""Tests for sonar_client — quality metrics and defect injection."""
import unittest
from unittest import mock

import sonar_client


class ResolveComponentTests(unittest.TestCase):
    def test_derives_component_from_repository(self):
        event = {"repository": "myorg/myrepo"}
        self.assertEqual(sonar_client._resolve_component(event), "myorg:myrepo")

    def test_explicit_override(self):
        event = {"repository": "myorg/myrepo", "sonar_component": "custom:key"}
        self.assertEqual(sonar_client._resolve_component(event), "custom:key")

    def test_empty_repository(self):
        self.assertEqual(sonar_client._resolve_component({}), "unknown")


class SnapshotFromValuesTests(unittest.TestCase):
    def test_parses_string_values(self):
        values = {
            "code_smells": "12",
            "bugs": "3",
            "vulnerabilities": "1",
            "coverage": "78.5",
            "duplicated_lines_density": "2.3",
        }
        snap = sonar_client._snapshot_from_values(values)
        self.assertEqual(snap.code_smells, 12)
        self.assertEqual(snap.bugs, 3)
        self.assertEqual(snap.vulnerabilities, 1)
        self.assertAlmostEqual(snap.coverage, 78.5)
        self.assertAlmostEqual(snap.duplicated_lines_density, 2.3)

    def test_missing_keys_default_to_zero(self):
        snap = sonar_client._snapshot_from_values({})
        self.assertEqual(snap.code_smells, 0)
        self.assertAlmostEqual(snap.coverage, 0.0)


class AnalyzeQualityIntegrationTests(unittest.TestCase):
    """Test analyze_quality with mocked HTTP — verifies delta logic."""

    @mock.patch.object(sonar_client, "_compute_defect_injection", return_value=None)
    @mock.patch.object(sonar_client, "_fetch_sonar_delta")
    def test_computes_deltas_from_two_snapshots(self, mock_delta, mock_defect):
        before = sonar_client.QualitySnapshot(
            code_smells=10, bugs=2, vulnerabilities=1, coverage=70.0,
            duplicated_lines_density=5.0,
        )
        after = sonar_client.QualitySnapshot(
            code_smells=8, bugs=3, vulnerabilities=1, coverage=72.5,
            duplicated_lines_density=4.0,
        )
        mock_delta.return_value = (before, after)

        event = {"repository": "org/repo"}
        result = sonar_client.analyze_quality(event)

        self.assertTrue(result["sonar_available"])
        self.assertEqual(result["code_smells_delta"], -2)
        self.assertEqual(result["bugs_delta"], 1)
        self.assertAlmostEqual(result["coverage_delta"], 2.5)
        self.assertAlmostEqual(result["duplicated_lines_delta"], -1.0)
        # Also stored on event_data
        self.assertIn("quality_metrics", event)

    @mock.patch.object(sonar_client, "_compute_defect_injection", return_value=None)
    @mock.patch.object(sonar_client, "_fetch_sonar_delta", return_value=(None, None))
    def test_graceful_fallback_when_sonar_unavailable(self, mock_delta, mock_defect):
        event = {"repository": "org/repo"}
        result = sonar_client.analyze_quality(event)

        self.assertFalse(result["sonar_available"])
        self.assertEqual(result["code_smells_delta"], 0)
        self.assertEqual(result["bugs_injected"], 0)

    @mock.patch.object(sonar_client, "_fetch_sonar_delta", return_value=(None, None))
    @mock.patch.object(sonar_client, "_compute_defect_injection")
    def test_defect_injection_included_when_available(self, mock_defect, mock_sonar):
        mock_defect.return_value = sonar_client.DefectInjection(
            pr_key="org/repo#42",
            bugs_linked=2,
            bug_keys=["BUG-1", "BUG-2"],
            window_days=14,
        )
        event = {"repository": "org/repo"}
        result = sonar_client.analyze_quality(event)

        self.assertTrue(result["jira_available"])
        self.assertEqual(result["bugs_injected"], 2)
        self.assertEqual(result["defect_injection"]["bug_keys"], ["BUG-1", "BUG-2"])


class DefectInjectionTests(unittest.TestCase):
    """Test the defect-injection cross-reference logic with mocked Jira."""

    def test_skips_when_not_merged(self):
        event = {"payload": {"pull_request": {"number": 42}}}
        result = sonar_client._compute_defect_injection(event)
        self.assertIsNone(result)

    @mock.patch("requests.get")
    def test_queries_jira_for_bugs_after_merge(self, mock_get):
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "issues": [
                {"key": "BUG-101", "fields": {"summary": "Regression"}},
            ]
        }
        mock_resp.raise_for_status = mock.Mock()
        mock_get.return_value = mock_resp

        event = {
            "repository": "org/repo",
            "payload": {
                "pull_request": {
                    "number": 42,
                    "title": "Add feature X",
                    "merged_at": "2025-06-15T12:00:00Z",
                    "head": {"ref": "feature/x"},
                }
            },
        }
        result = sonar_client._compute_defect_injection(event)

        self.assertIsNotNone(result)
        self.assertEqual(result.pr_key, "org/repo#42")
        self.assertEqual(result.bugs_linked, 1)
        self.assertEqual(result.bug_keys, ["BUG-101"])
        # Verify the Jira search was called
        mock_get.assert_called_once()
        call_kwargs = mock_get.call_args
        self.assertIn("jql", call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {})))

    @mock.patch("requests.get", side_effect=Exception("Jira down"))
    def test_returns_none_on_jira_failure(self, mock_get):
        event = {
            "repository": "org/repo",
            "payload": {
                "pull_request": {
                    "number": 7,
                    "merged_at": "2025-06-15T12:00:00Z",
                    "head": {"ref": "fix/bug"},
                }
            },
        }
        result = sonar_client._compute_defect_injection(event)
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()

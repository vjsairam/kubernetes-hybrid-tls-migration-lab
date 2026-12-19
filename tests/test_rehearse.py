import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.rehearse import Lab, BASE, NEW, X, HYBRID, check, percentile, summarize, validate


def sample(slot, profile="default", host="edge"):
    return dict(host=host, slot=slot, profile=profile, tls="TLSv1.3", status=200, body_ok=True,
                group=HYBRID if slot == NEW and profile == "default" else X,
                handshake_ms=1, total_ms=2)


class EvidenceTests(unittest.TestCase):
    def test_silent_fallback_is_failure(self):
        row = sample(NEW)
        row["group"] = X
        self.assertFalse(check(row, NEW))

    def test_classical_fallback_expected(self):
        self.assertTrue(check(sample(NEW, "classical"), NEW))

    def test_http_success_alone_is_insufficient(self):
        for key, value in (("slot", BASE), ("body_ok", False), ("tls", "TLSv1.2"),
                           ("error", "timeout"), ("group", None), ("status", 503)):
            with self.subTest(key=key):
                row = sample(NEW)
                row[key] = value
                self.assertFalse(check(row, NEW))

    def test_canary_counts_both_profiles(self):
        rows = [sample(BASE, profile) for profile in ("default", "classical") for _ in range(9)]
        rows.extend([sample(NEW, p, NEW) for p in ("default", "classical")])
        validate("canary", rows, 10)
        self.assertEqual(len(summarize("canary", rows)), 4)
        with self.assertRaises(ValueError):
            validate("canary", rows[:-1], 10)
        with self.assertRaises(ValueError):
            validate("recovered", rows, 10)

    def test_recovery_requires_original_gateway(self):
        with self.assertRaises(ValueError):
            validate("recovered", [sample(NEW), sample(NEW, "classical")], 1)

    def test_nearest_rank(self):
        rows = [{"ms": n} for n in range(100, 0, -1)]
        self.assertEqual(percentile(rows, "ms", 95), 95)
        self.assertEqual(percentile(rows, "ms", 99), 99)


class RecoveryTests(unittest.TestCase):
    @patch.dict("os.environ", LAB_CONTEXT="kind-hybrid-unit", KUBECONFIG="fake")
    @patch("scripts.rehearse.run")
    @patch("scripts.rehearse.subprocess.Popen", side_effect=OSError("probe unavailable"))
    def test_monitor_error_blocks_promotion_but_cannot_block_rollback(self, popen, run):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab(Path(tmp), 10)
            with self.assertRaises(OSError):
                lab.switch(NEW)
            run.assert_not_called()
            with self.assertRaises(OSError):
                lab.switch(BASE)
            run.assert_called_once_with(lab.helm + ["rollback", "lab", "1", "--wait", "--timeout", "90s"])

    @patch.dict("os.environ", LAB_CONTEXT="kind-hybrid-unit", KUBECONFIG="fake")
    @patch("scripts.rehearse.run")
    @patch("scripts.rehearse.subprocess.Popen")
    def test_lost_confirmation_does_not_repeat_rollback(self, popen, run):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab(Path(tmp), 10)
            with patch.object(lab, "wait_for", side_effect=[None, TimeoutError()]):
                with self.assertRaises(TimeoutError):
                    lab.switch(BASE)
            run.assert_called_once()
            popen.return_value.terminate.assert_called_once()

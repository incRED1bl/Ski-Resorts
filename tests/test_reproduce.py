"""Check the reproducibility runner's baseline reconciliation."""

import tempfile
import unittest
from pathlib import Path

from scripts.reproduce import verify_baseline


class BaselineTest(unittest.TestCase):
    def write_tables(
        self, directory: Path, sensitivity: str = "478,25,0.125094,0.087242,0.162947"
    ) -> None:
        columns = "n,countries,beta_log_slopes,ci_95_low,ci_95_high"
        expected = "478,25,0.125094,0.087242,0.162947"
        tables = {
            "estimates.csv": f"model,{columns}\nmain,{expected}\n",
            "standard-errors.csv": f"se_type,{columns}\nHC3,{expected}\n",
            "sensitivity.csv": f"scenario,{columns}\nbaseline,{sensitivity}\n",
        }
        for filename, text in tables.items():
            (directory / filename).write_text(text, encoding="utf-8")

    def test_baseline_matches_across_three_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_tables(directory)
            result = verify_baseline(directory)
        self.assertEqual(result["n"], 478)
        self.assertEqual(result["countries"], 25)
        self.assertAlmostEqual(result["beta_log_slopes"], 0.125094)

    def test_different_sample_count_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_tables(directory, "477,25,0.125094,0.087242,0.162947")
            with self.assertRaisesRegex(ValueError, "baseline disagrees"):
                verify_baseline(directory)

    def test_unrounded_interval_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_tables(directory, "478,25,0.125094,0.087242,0.162948")
            with self.assertRaisesRegex(ValueError, "baseline disagrees"):
                verify_baseline(directory)

    def test_nonfinite_estimate_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_tables(directory, "478,25,nan,0.087242,0.162947")
            with self.assertRaisesRegex(ValueError, "invalid baseline"):
                verify_baseline(directory)

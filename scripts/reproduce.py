"""Reproduce the Ski Resorts analysis from the tracked raw resort CSV."""

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = ROOT / "scripts"
RAW = ROOT / "data" / "raw" / "resorts.csv"
STAGES = (
    "prepare_sample",
    "describe_sample",
    "estimate_ols",
    "diagnose_ols",
    "check_sensitivity",
)
COUNTS = ("n", "countries")
ESTIMATES = ("beta_log_slopes", "ci_95_low", "ci_95_high")


def read_row(path: Path, column: str, value: str) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as stream:
        matches = [row for row in csv.DictReader(stream) if row.get(column) == value]
    if len(matches) != 1:
        raise ValueError(f"{path.name}: expected exactly one {column}={value} row")
    return matches[0]


def verify_baseline(output: Path) -> dict[str, int | float]:
    specifications = (
        ("estimates.csv", "model", "main"),
        ("standard-errors.csv", "se_type", "HC3"),
        ("sensitivity.csv", "scenario", "baseline"),
    )
    verified = {}
    for filename, column, value in specifications:
        row = read_row(output / filename, column, value)
        counts = {key: int(row[key]) for key in COUNTS}
        estimates = {key: float(row[key]) for key in ESTIMATES}
        if (
            min(counts.values()) <= 0
            or counts["countries"] > counts["n"]
            or not all(math.isfinite(x) for x in estimates.values())
            or not estimates["ci_95_low"]
            <= estimates["beta_log_slopes"]
            <= estimates["ci_95_high"]
        ):
            raise ValueError(f"{filename}: invalid baseline counts or interval")
        if not verified:
            verified = counts | estimates
            continue
        if any(verified[key] != counts[key] for key in COUNTS) or any(
            not math.isclose(verified[key], estimates[key], rel_tol=1e-9, abs_tol=1e-12)
            for key in ESTIMATES
        ):
            raise ValueError(f"{filename}: baseline disagrees with estimates.csv")
    return verified


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def run_stage(stage: str, *args: Path | str, stdout_path: Path | None = None) -> None:
    command = [sys.executable, str(SCRIPT_DIR / f"{stage}.py"), *map(str, args)]
    env = os.environ | {"MPLBACKEND": "Agg"}
    if stdout_path is None:
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    else:
        with stdout_path.open("x", encoding="utf-8", newline="") as stream:
            subprocess.run(command, cwd=ROOT, env=env, stdout=stream, check=True)


def reproduce(output: Path) -> Path:
    missing = [stage for stage in STAGES if not (SCRIPT_DIR / f"{stage}.py").is_file()]
    if missing:
        raise ValueError(f"Missing analysis scripts: {', '.join(missing)}")
    commit = git("rev-parse", "HEAD")
    source_hash = sha256(RAW)
    source_dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    sample = output / "sample.csv"
    run_stage("prepare_sample", RAW, sample, "--audit-out", output / "sample-audit.csv")
    run_stage(
        "describe_sample",
        sample,
        "--table-out",
        output / "sample-summary.csv",
        "--countries-out",
        output / "country-shares.csv",
        "--plot-out",
        output / "price-vs-slopes.png",
    )
    run_stage("estimate_ols", sample, stdout_path=output / "estimates.csv")
    run_stage(
        "diagnose_ols",
        sample,
        "--se-out",
        output / "standard-errors.csv",
        "--tests-out",
        output / "het-tests.csv",
        "--plot-out",
        output / "residuals-vs-fitted.png",
    )
    run_stage(
        "check_sensitivity",
        sample,
        "--influence-out",
        output / "influential-resorts.csv",
        stdout_path=output / "sensitivity.csv",
    )
    artifacts = (
        "sample.csv",
        "sample-audit.csv",
        "sample-summary.csv",
        "country-shares.csv",
        "price-vs-slopes.png",
        "estimates.csv",
        "standard-errors.csv",
        "het-tests.csv",
        "residuals-vs-fitted.png",
        "influential-resorts.csv",
        "sensitivity.csv",
    )
    for name in artifacts:
        if (output / name).stat().st_size == 0:
            raise ValueError(f"{name}: output is empty")
    baseline = verify_baseline(output)
    manifest = output / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "commit": commit,
                "source_dirty": source_dirty,
                "raw_sha256": source_hash,
                "sample_sha256": sha256(sample),
                "baseline": baseline,
                "artifacts": {name: sha256(output / name) for name in artifacts},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    try:
        manifest = reproduce(args.out)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"reproduce: {error}\n")
    print(manifest)


if __name__ == "__main__":
    main()

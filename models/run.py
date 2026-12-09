"""Fit and check the displacement models in a new, self-contained run directory."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
INPUT = HERE / "observations.json"
SCRIPTS = ("analyze.py", "verify.py", "diagnostics.py", "fit_crw_wavelength.py",
           "compare_model_scores.py")
RESERVED_COLUMNS = {"model", "nominal_parameters", "train_A_test_B", "train_B_test_A",
                    "Balanced", "Full sample", "Leave one out", "Geographic"}


def read_stations(path):
    return validate_stations(json.loads(path.read_text(encoding="utf-8-sig")))


def validate_stations(stations, scheme=None):
    """The CLI needs all holdouts. The GUI validates the requested scheme."""

    if not isinstance(stations, list) or not stations:
        raise ValueError("Expected a non-empty JSON array of station records.")
    for row in stations:
        if not isinstance(row, dict):
            raise ValueError("Each observation must be a JSON object.")
        for key in ("id", "station", "code", "region", "group"):
            if key not in row or not isinstance(row[key], (int, str)) or isinstance(row[key], bool):
                raise ValueError(f"Missing or invalid station field: {key}")
        for key in ("station", "region"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"A non-empty {key} label is required.")
        for key in ("x", "y", "dx", "dy"):
            value = row.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{row['station']}: {key} must be a finite number in metres.")
        if row["x"] == row["y"] == 0:
            raise ValueError(f"{row['station']}: exclude the fixed origin from the fitted stations.")
    size = len(stations)
    for key in ("id", "station"):
        if len({str(row[key]).casefold() for row in stations}) != size:
            raise ValueError(f"Duplicate station {key}.")
    groups = Counter(row["group"] for row in stations)
    if not set(groups) <= {"A", "B"}:
        raise ValueError("Station group labels must be A or B.")
    if scheme in (None, "Balanced") and (set(groups) != {"A", "B"} or min(groups.values()) < 3):
        raise ValueError("Use groups A and B with at least three off-origin stations per group.")
    regions = Counter(row["region"] for row in stations)
    if scheme in (None, "Geographic") and (len(regions) < 2 or size - max(regions.values()) < 3 or
                                          RESERVED_COLUMNS.intersection(regions)):
        raise ValueError("Geographic validation requires two or more distinct region labels, with at "
                         "least three training stations outside each and no reserved output column names.")
    if scheme == "Leave one out" and size < 2:
        raise ValueError("Leave-one-station-out validation needs at least two stations.")
    return stations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, default=INPUT,
                        help="Complete Tool 1 observation export or the bundled observations.json")
    parser.add_argument("--output", type=Path, required=True,
                        help="New directory for this run. Its parent must exist.")
    args = parser.parse_args()
    try:
        stations = read_stations(args.observations)
        published = read_stations(INPUT)
        is_published = stations == published
        args.output.mkdir()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    # Scripts and input are copied to avoid modifying bundled reference results.
    for name in (*SCRIPTS, "estimation.py", "predict.py", "reference.json"):
        shutil.copyfile(HERE / name, args.output / name)
    (args.output / "observations.json").write_text(
        json.dumps(stations, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print("Running manuscript benchmarks." if is_published else
          "Running exploratory data or grouping; published score targets do not apply.", flush=True)
    for step in SCRIPTS:
        command = [sys.executable, step]
        if step == "analyze.py" and not is_published:
            command.append("--exploratory")
        completed = subprocess.run(command, cwd=args.output)
        if completed.returncode:
            print(f"{step} stopped. This run is incomplete. Retain it for diagnosis, "
                  "or start another run in a new directory.", file=sys.stderr)
            return completed.returncode
    print(f"Completed. See {args.output / 'outputs' / 'model_scores_with_profiled_crw.csv'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

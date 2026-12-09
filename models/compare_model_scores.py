"""Combine the archived model scores with the independently fitted CRW profiles."""

import csv
from pathlib import Path

OUTPUTS = Path(__file__).resolve().parent / "outputs"


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    original = rows(OUTPUTS / "model_scores.csv")
    columns = list(original[0])
    combined = list(original)
    for subdir, identifier in (
        ("crw_wavelength", "crw_5_200_600_km"),
        ("crw_wavelength_wide", "crw_5_100_1000_km_sensitivity"),
    ):
        scores = rows(OUTPUTS / subdir / "pooled_scores.csv")
        row = {"model": identifier, "nominal_parameters": 5}
        for result in scores:
            if result["model"] == "CRW-5":
                row[result["scheme"]] = result["rms_m"]
        for fit in rows(OUTPUTS / subdir / "fold_parameters.csv"):
            if fit["model"] != "CRW-5":
                continue
            if fit["scheme"] == "Balanced":
                key = {"Train A": "train_A_test_B", "Train B": "train_B_test_A"}[fit["fold"]]
                row[key] = fit["test_rms_m"]
            elif fit["scheme"] == "Geographic":
                row[fit["fold"]] = fit["test_rms_m"]
        if set(columns) != set(row):
            raise ValueError(f"Missing or unexpected score columns for {identifier}")
        combined.append(row)
    with (OUTPUTS / "model_scores_with_profiled_crw.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(combined)


if __name__ == "__main__":
    main()

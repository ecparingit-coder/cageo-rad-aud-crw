"""Fit the five-parameter full CRW from archived station observations.

Run from any directory with: python fit_crw_wavelength.py
Inputs: observations.json beside this script. Outputs: outputs/crw_wavelength/
(default 200–600 km) and outputs/crw_wavelength_wide/ (100–1000 km sensitivity).
Distances are metres in observations.json; the profiled wavelength is in km.
"""

import csv
import json
from pathlib import Path

import numpy as np
from estimation import DisplacementField, SEARCHES, validation_folds

HERE = Path(__file__).resolve().parent


def write_csv(output_dir, name, rows):
    with (output_dir / name).open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_profile(output_dir, limits_km):
    stations = json.loads((HERE / "observations.json").read_text(encoding="utf-8"))
    field = DisplacementField(stations)
    output_dir.mkdir(parents=True, exist_ok=True)
    fits, candidates, predictions, totals = [], [], [], {}
    for scheme, fold, train, test in validation_folds(stations):
        minima = field.profile_crw(train, limits_km)
        _, optimum, _ = minima[0]
        for sse, wavelength, kind in minima:
            candidates.append(dict(scheme=scheme, fold=fold, type=kind, wavelength_km=wavelength,
                                   training_sse_m2=sse, training_rms_m=np.sqrt(sse/len(train))))
        for model, wavelength in (("CRW-5", optimum), ("CRW-4 fixed", 400.)):
            sse, coefficients, residuals = field.solve_crw(train, wavelength)
            test_sse = np.sum(residuals[test]**2)
            fits.append(dict(model=model,scheme=scheme,fold=fold,n_train=len(train),n_test=len(test),
                             k0_ppm=coefficients[0],a3_ppm=coefficients[1],b3_ppm=coefficients[2],
                             A_m=coefficients[3],lambda_km=wavelength,train_rms_m=np.sqrt(sse/len(train)),
                             test_rms_m=np.sqrt(test_sse/len(test))))
            totals.setdefault((model, scheme), []).append((len(test),test_sse))
            for i in test:
                dx,dy=field.observed[i]-residuals[i]
                predictions.append(dict(model=model,scheme=scheme,fold=fold,station=stations[i]["station"],
                                        predicted_dx_m=dx,predicted_dy_m=dy,
                                        error_x_m=residuals[i,0],error_y_m=residuals[i,1]))
    pooled = []
    for (model, scheme), values in totals.items():
        count, sse = np.sum(values,axis=0)
        pooled.append(dict(model=model,scheme=scheme,n=int(count),rms_m=np.sqrt(sse/count)))
    write_csv(output_dir, "fold_parameters.csv", fits)
    write_csv(output_dir, "station_predictions.csv", predictions)
    write_csv(output_dir, "profile_candidates.csv", candidates)
    write_csv(output_dir, "pooled_scores.csv", pooled)


if __name__ == "__main__":
    for dirname, wavelength_limits in SEARCHES.items():
        run_profile(HERE / "outputs" / dirname, wavelength_limits)

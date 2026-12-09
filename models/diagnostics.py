"""Export fitted values, reproduce the stationwise comparisons, and test wavelength choice."""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
data = json.loads((ROOT / "results.json").read_text())
stations = data["observations"]
xy = np.array([[s["x"], s["y"]] for s in stations])
obs = np.array([[s["dx"], s["dy"]] for s in stations])
radius = np.linalg.norm(xy, axis=1)
unit = xy / radius[:, None]
groups = np.array([s["group"] for s in stations])
indices = np.arange(len(stations))


def write_csv(name, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (OUT / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def rms(residual):
    return float(np.sqrt(np.mean(np.sum(residual ** 2, axis=1))))


def predicted(key, scheme):
    rows = sorted((row for row in data["predictions"]
                   if row["scheme"] == scheme and row["key"] == key), key=lambda row: row["row"])
    assert [row["row"] for row in rows] == indices.tolist()
    return np.array([[row["px"], row["py"]] for row in rows])


write_csv("station_manifest.csv", stations)
write_csv("fold_parameters.csv", data["fits"])
write_csv("model_scores.csv", [
    dict(model=m["key"], nominal_parameters=m["p"], train_A_test_B=m["halves"][0],
         train_B_test_A=m["halves"][1], **m["scores"], **m["regions"]) for m in data["models"]
])
station_rows = []
for row in data["predictions"]:
    s = stations[row["row"]]
    ex, ey = s["dx"] - row["px"], s["dy"] - row["py"]
    station_rows.append(dict(model=row["key"], scheme=row["scheme"], fold=row["label"],
                             historical_id=s["id"], station=s["station"], predicted_x_m=row["px"],
                             predicted_y_m=row["py"], error_x_m=ex, error_y_m=ey, error_norm_m=np.hypot(ex, ey)))
write_csv("station_predictions.csv", station_rows)
comparison = []
for scheme in ("Full sample", "Balanced", "Leave one out", "Geographic"):
    literal = sum(predicted(key, scheme) for key in ("rad", "aud3", "crw"))
    joint = predicted("full", scheme)
    comparison.append(dict(scheme=scheme, literal_sum_rms_m=rms(obs-literal), joint_rms_m=rms(obs-joint)))
write_csv("independently_fitted_sum.csv", comparison)
print("Independent sum vs joint model", comparison)

geometry = []
for g in ("A", "B"):
    idx = indices[groups == g]
    r = radius[idx] / 1000
    pairs = np.linalg.norm(xy[idx, None] - xy[None, idx], axis=2)
    geometry.append(dict(group=g, n=len(idx), mean_radius_km=r.mean(), median_radius_km=np.median(r),
                         min_radius_km=r.min(), max_radius_km=r.max(),
                         mean_pair_distance_km=pairs[np.triu_indices(len(idx), 1)].mean()/1000))
write_csv("split_geometry.csv", geometry)
print("Geometry", geometry)

pair_rows = []
for scheme in ("Balanced", "Geographic"):
    for simpler, richer in (("rad", "rad_aud3"), ("rad_aud3", "full"), ("aud3", "crw"), ("crw", "full")):
        left = np.linalg.norm(obs-predicted(simpler, scheme), axis=1)
        right = np.linalg.norm(obs-predicted(richer, scheme), axis=1)
        pair_rows.append(dict(scheme=scheme, simpler=simpler, richer=richer, improved=int(np.sum(right < left)),
                              worsened=int(np.sum(right > left)), tied=int(np.sum(right == left)),
                              median_change_m=float(np.median(right-left))))
write_csv("paired_station_changes.csv", pair_rows)
print("Stationwise changes", pair_rows)

# A discrete wavelength selected inside each training half. The model here is the
# four-coefficient CRW with a uniform scale. The archived joint-model runs fix 400 km.
def crw_columns(wavelength_km):
    x, y = xy.T
    z = np.empty((len(stations), 2, 4))
    z[:, :, 0] = xy / 1e6
    z[:, :, 1] = np.column_stack((x*x-y*y, -2*x*y)) / (data["length_m"] * 1e6)
    z[:, :, 2] = np.column_stack((2*x*y, x*x-y*y)) / (data["length_m"] * 1e6)
    z[:, :, 3] = unit * np.sin(2*np.pi*radius/(wavelength_km * 1000))[:, None]
    return z


def fit_predict(columns, train, test):
    coeff = np.linalg.lstsq(columns[train].reshape(-1, 4), obs[train].ravel(), rcond=None)[0]
    return columns[test] @ coeff


candidates = [200, 300, 400, 500, 600]
tuning = []
outer_results = []
for g in ("A", "B"):
    train, test = indices[groups == g], indices[groups != g]
    grid = []
    for wavelength in candidates:
        z = crw_columns(wavelength)
        inner = np.vstack([fit_predict(z, train[train != i], [i]) for i in train])
        grid.append(rms(obs[train] - inner))
    chosen = candidates[int(np.argmin(grid))]
    for wavelength, inner_score in zip(candidates, grid):
        tuning.append(dict(train_group=g, wavelength_km=wavelength, inner_station_loo_rms_m=inner_score,
                           selected=int(wavelength == chosen)))
    outer_residual = obs[test] - fit_predict(crw_columns(chosen), train, test)
    outer_results.append(outer_residual)
    print("Nested CRW", g, chosen, grid, rms(outer_residual))
    tuning.append(dict(train_group=g, wavelength_km=chosen, outer_test_rms_m=rms(outer_residual)))
nested_score = rms(np.vstack(outer_results))
tuning.append(dict(train_group="Pooled", outer_test_rms_m=nested_score))
write_csv("wavelength_selection.csv", tuning)
print("Nested pooled", nested_score)


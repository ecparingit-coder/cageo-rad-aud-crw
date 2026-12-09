"""Run the interactive estimator's exact configuration in Python or replay a saved run."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from estimation import DisplacementField, MODELS, SEARCHES, REF_LENGTH_M, rms, validation_folds
from run import validate_stations

HERE = Path(__file__).resolve().parent
FIXED = {model[0]: model for model in MODELS}
PROFILE = "crw_profile"
LABELS = {
    "rad": "RAD", "aud3": "AUD", "crw": "CRW · fixed wavelength",
    PROFILE: "Full CRW · fitted wavelength", "rad_aud3": "RAD + AUD harmonic",
    "rad_wave": "RAD + concentric wave", "full": "RAD + AUD harmonic + concentric wave",
    "none": "No correction", "scale": "Uniform scale", "scale_wave": "Uniform scale + concentric wave",
}
SCHEMES = ("Balanced", "Full sample", "Geographic", "Leave one out")
PARAMETERS = {
    "k0_ppm": ["k₀", "Uniform radial rate", "ppm"],
    "beta_ppm": ["β", "Signed major-axis rate", "ppm"],
    "psi_deg": ["ψ", "Major-axis angle, counterclockwise from east", "°"],
    "q": ["q", "Minor-to-major rate ratio", "unitless"],
    "a3_ppm": ["a₃", "Cosine harmonic coefficient", "ppm"],
    "b3_ppm": ["b₃", "Sine harmonic coefficient", "ppm"],
    "A_m": ["A", "Signed radial wave amplitude", "m"],
    "lambda_km": ["λ", "Radial wavelength", "km"],
}
PRESETS = {f"{lo:g}-{hi:g}": (lo, hi) for lo, hi in SEARCHES.values()}
DEFAULTS = dict(models=["rad", "aud3", "crw", PROFILE, "rad_aud3", "rad_wave", "full"],
                scheme="Balanced", fixed_km=400., search="200-600")


def fit_fold(field, key, train, test, wavelength, limits):
    candidates = []
    notes = []
    if key == PROFILE:
        ranked = field.profile_crw(train, limits)
        _, wavelength, location = ranked[0]
        sse, coefficients, residuals = field.solve_crw(train, wavelength)
        params = dict(zip(("k0_ppm", "a3_ppm", "b3_ppm", "A_m"), map(float, coefficients)))
        params["lambda_km"] = float(wavelength)
        pred = field.observed[test] - residuals[test]
        train_rms = float(np.sqrt(sse / len(train)))
        for score, lam, kind in ranked:
            candidates.append(dict(lambda_km=float(lam), training_sse_m2=float(score), location=kind))
        if "endpoint" in location:
            notes.append(f"The fitted wavelength reached the {location} of the search.")
        if abs(params["A_m"]) <= 100*np.finfo(float).eps*max(1., rms(field.observed[train])):
            notes.append("Wave amplitude is numerically zero. The wavelength is indeterminate.")
    else:
        model = FIXED[key]
        pred, original, train_rms = field.fit_fixed(model, train, test, wavelength)
        params = {}
        if "rate" in original:
            params["beta_ppm" if model[3] else "k0_ppm"] = original["rate"]
        if model[3]:
            params.update(psi_deg=original["axis_deg"], q=original["rate_ratio"])
            if original["shape"] == "rank one":
                notes.append("The minor-axis rate is zero (q = 0).")
            if params["q"] == 1.:
                notes.append("The fit is isotropic. The axis angle is indeterminate.")
            if abs(params["beta_ppm"]) <= 100*np.finfo(float).eps:
                notes.append("The directional rate is numerically zero. The axis angle and rate ratio are indeterminate.")
        if model[4]:
            params.update(a3_ppm=original["a"], b3_ppm=original["b"])
        if model[5]:
            params.update(A_m=original["amp"], lambda_km=wavelength)
    return pred, train_rms, params, notes, candidates


def run_configuration(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("settings"), dict):
        raise ValueError("Supply an observations array and model settings.")
    settings = payload["settings"]
    keys = settings.get("models")
    if (not isinstance(keys, list) or not keys or
            any(not isinstance(k, str) or k not in LABELS for k in keys) or len(set(keys)) != len(keys)):
        raise ValueError("Select at least one model, with each candidate listed once.")
    scheme = settings.get("scheme")
    if scheme not in SCHEMES:
        raise ValueError("Select a supported validation scheme.")
    wave = settings.get("fixed_km", DEFAULTS["fixed_km"])
    if isinstance(wave, bool) or not isinstance(wave, (float, int)) or not math.isfinite(wave) or wave <= 0:
        raise ValueError("Supply a positive, finite fixed wavelength in kilometres.")
    search = settings.get("search", DEFAULTS["search"])
    if not isinstance(search, str) or search not in PRESETS:
        raise ValueError("Choose a manuscript CRW search interval.")
    stations = validate_stations(payload.get("observations"), scheme)
    field = DisplacementField(stations)
    folds = list(validation_folds(stations, scheme))
    models, unavailable = [], []
    for key in keys:
        scored, estimates, predictions = [], [], []
        for _, label, train, test in folds:
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    pred, trms, params, notes, candidates = fit_fold(field, key, train, test, wave, PRESETS[search])
                    error = field.observed[test] - pred
                    estimates.append(dict(fold=label, train_n=len(train), test_n=len(test),
                                          train_rms_m=trms, test_rms_m=rms(error),
                                          parameters=params, notes=notes, candidates=candidates))
                    for i, (px, py), (ex, ey) in zip(test, pred, error):
                        predictions.append(dict(row=int(i), fold=label, predicted_x_m=float(px),
                                                predicted_y_m=float(py), residual_x_m=float(ex),
                                                residual_y_m=float(ey), error_m=float(np.hypot(ex, ey))))
                    scored.extend(error.tolist())
            except (ValueError, np.linalg.LinAlgError, ArithmeticError, RuntimeError) as err:
                unavailable.append(dict(key=key, title=LABELS[key], fold=label, reason=str(err)))
                break
        else:
            models.append(dict(key=key, title=LABELS[key], p=5 if key == PROFILE else FIXED[key][2],
                               rms_m=rms(np.asarray(scored)), folds=estimates, predictions=predictions))
    return dict(format_version=1, source=str(payload.get("source", "Observations")),
                settings=dict(models=keys, scheme=scheme, fixed_km=wave, search=search),
                conventions=dict(chart_units="m", rate_units="ppm", harmonic_order=3,
                                 reference_length_m=REF_LENGTH_M, wave_phase_rad=0,
                                 residual="observed minus predicted", scored="calibration" if scheme == "Full sample" else "held out"),
                observations=stations, uncorrected_rms_m=rms(field.observed), models=models, unavailable=unavailable)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_json", type=Path, help="Run JSON exported from the HTML interface.")
    parser.add_argument("--output", required=True, type=Path, help="New file for the recalculated results.")
    args = parser.parse_args()
    try:
        saved = json.loads(args.run_json.read_text(encoding="utf-8-sig"))
        result = run_configuration(saved)
        output = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
        with args.output.open("x", encoding="utf-8") as target:
            target.write(output + "\n")
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")
    print(f"Recalculated {len(result['models'])} model(s). Results: {args.output}")
    for error in result["unavailable"]:
        print(f"{error['title']} ({error['fold']}): {error['reason']}")


if __name__ == "__main__":
    main()

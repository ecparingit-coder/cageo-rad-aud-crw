# Displacement model estimation

This directory contains the parameter estimators, input observations and numeric reference results for the 38-station Philippine study. The two chart coordinates and the observed horizontal correction are in metres. Corrections have the sign Jones minus historical. Balanacan is the chart origin and its correction is fixed at zero.

## Interactive estimator

From the extracted package's main folder, run:

```sh
python -m pip install -r models/requirements.txt
python models/serve.py
```

The launcher opens the interface at the printed local address (normally `http://127.0.0.1:8765/`). Keep the terminal running. If the port is occupied, run `python models/serve.py --port 0` for an available port. Use `--no-browser` to print the address only. For estimation alone, the pinned NumPy and SciPy packages in the requirements file suffice. The browser uses local scripts, fonts and plotting code. It sends station data only to the Python process on your computer. Ctrl+C stops the server.

The first fit uses the archived 38 stations and reciprocal 19/19 holdout. Import any complete observations JSON from the grouping tool or use **Control-point grouping → Fit these groups in the estimator** in the same browser tab. The supplied A/B assignments are preserved. **Use manuscript data** restores the archived set. If the grouping tool was opened directly as a local HTML file, export the complete observations JSON and use **Import JSON** in the running estimator.

Choose among RAD, AUD, fixed-wavelength CRW, fitted-wavelength full CRW and the joint component models. No correction, uniform scale and uniform scale with a wave are available under **Reference models**. The fitted CRW estimates `k0, a3, b3, A, lambda`. The fixed CRW estimates the first four at the prescribed wavelength, initially 400 km. The fixed-wave joint field estimates the directional rate, axis angle and rate ratio together with both harmonic coefficients and signed wave amplitude. The interface fits shared terms once per training set. Only full CRW offers the continuous wavelength search, using the manuscript's 200–600 km range or 100–1000 km sensitivity range. All fixed-wave candidates share the prescribed wavelength for a comparison.

With reciprocal A/B, regional or station holdout, the comparison reports one pooled horizontal vector RMS, giving each withheld station equal weight. All-station calibration is scored in sample. Click a model to select a fold and inspect the coefficients, wavelength candidates (when estimated), error against distance, residual vector map and station table. The two residual components are observed minus predicted in chart metres. The map gives arrows their own length scale. Wavelengths reaching a search limit and limiting RAD geometries are identified in the fold details. Poorly conditioned or unidentifiable cases can fail; an incomplete candidate is identified by model and fold.

Export pooled scores, fold coefficients and station predictions as CSV, or save the complete run JSON with its observations, settings and results. Recalculate that exact run in Python, from the package's main folder:

```sh
python models/workbench.py displacement-run.json --output replay.json
```

Use a new output filename. A direct source link opens each script in the browser. `estimation.py` contains the shared kernels. `analyze.py` and `fit_crw_wavelength.py` run the two archived batch analyses. `workbench.py` fits the GUI configuration and `serve.py` connects the browser to it. To run the focused numerical regression checks, use `python models/test_workbench.py` from the main folder.

## Reproduce the paper

Use CPython 3.12 on a standard CPU. The fitting scripts require NumPy and SciPy. The additional plotting and geodetic prediction utilities require Matplotlib and GeographicLib. Install the pinned packages from `requirements.txt`. Once installed, model estimation runs offline. Run the following commands from this directory, with a new output path on each run.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python run.py --output manuscript-run
```

On Windows, activate the environment with `.venv\Scripts\activate.bat` in Command Prompt. The runner fits the archived observations, executes the numerical checks, fits the continuous CRW wavelength on each training set, then writes `manuscript-run/outputs/model_scores_with_profiled_crw.csv`. It requires a new output directory and leaves the bundled reference outputs intact. Each run also contains the original observations it used, the fitting and checking scripts, intermediate results, component predictions, residuals and fold parameters.

| Comparison | Read from the combined score CSV | Expected horizontal vector RMS (m) |
|---|---|---:|
| Uncorrected, 19/19 | `none`, Balanced | 11.387 |
| RAD, 19/19 | `rad`, Balanced | 12.053 |
| RAD plus angular harmonic, 19/19 | `rad_aud3`, Balanced | 9.594 |
| RAD plus angular harmonic and fixed 400 km wave, 19/19 | `full`, Balanced | 8.920 |
| Full CRW, 100–1000 km search, 19/19 | `crw_5_100_1000_km_sensitivity`, Balanced | 8.575 |
| Fixed-wavelength joint model, four regions | `full`, Geographic | 14.260 |
| Full CRW, 100–1000 km search, four regions | `crw_5_100_1000_km_sensitivity`, Geographic | 11.805 |

The term `full` in the original code identifies the **joint directional-scale, harmonic and fixed-wavelength wave model**. The distinct five-parameter full CRW fits a uniform scale, two angular harmonic coefficients, signed amplitude and wavelength. Its phase is zero at Balanacan, harmonic order is three and reference length is 500 km. Parameters are estimated on the training stations of each fold, including the wavelength when it is free.

## Use a different grouping

Export the full observations JSON from the grouping tool. Choose a new output directory, for example:

```sh
python run.py --observations observations-alternative.json --output alternative-run
```

Supply a JSON array with one record per off-origin station. Required fields are `id`, `station`, `code`, `region`, `group` (A or B), and numeric `x`, `y`, `dx`, `dy` in metres. Geometry-only station lists do not supply the corrections needed to fit the models. For the manuscript data the x axis points east, y north, in the Balanacan-centred azimuthal equidistant chart on Clarke 1866. Do not mix latitudes/longitudes, projected coordinates on an unrelated origin, and chart metres. A new network needs its own consistently constructed chart, explicit datum metadata, sufficient geometry and scientifically defensible regional blocks. The bundled latitude/longitude predictor is specific to Balanacan and Clarke 1866.

Runs preserve the supplied group assignment. For an alternative partition or observations, the runner disables the equality checks against the published scores. It retains checks on design rank, joint fits and polar/Cartesian agreement. Both groups and all regional holdouts must leave enough independent training geometry to estimate the model. Results for new groupings are exploratory. The published workflow uses the archived station membership. The `Balanced` score pools one two-component error per withheld station regardless of the group sizes; the table's historical column label does not certify that an imported split is balanced.

## Manuscript and code crosswalk

| Manuscript item | Main input or entry point | Relevant outputs relative to the run directory |
|---|---|---|
| Section 3 and Table 2, halves A and B | Tool 1 for group statistics and plots; `diagnostics.py` for historical split distances | `outputs/station_manifest.csv`, `outputs/split_geometry.csv`. Historical Jones selection columns use additional report data. |
| Section 4 and Table 3, fixed-wavelength and profiled comparisons | `analyze.py`, `diagnostics.py`, `fit_crw_wavelength.py`, `compare_model_scores.py` | `outputs/model_scores_with_profiled_crw.csv`, `outputs/fold_parameters.csv` |
| Table 4, five-parameter CRW and wavelength sensitivity | `fit_crw_wavelength.py` scans 200–600 and 100–1000 km separately | `outputs/crw_wavelength/` and `outputs/crw_wavelength_wide/`, each with `fold_parameters.csv`, `profile_candidates.csv`, `station_predictions.csv` and `pooled_scores.csv` |
| Table 5 and regional validation | Geographic rows and regional score columns | `outputs/model_scores_with_profiled_crw.csv`, `outputs/station_predictions.csv` |
| Discussion of summing separate fits and station-level changes | `diagnostics.py` | `outputs/independently_fitted_sum.csv`, `outputs/paired_station_changes.csv` |
| Numerical consistency of the joint model | `verify.py` | Checks each fixed-wave joint fit in polar components and writes `sensitivity.json` |

The nine fixed-model candidates range from no correction through uniform scale, directional scale (RAD), harmonic (AUD) and concentric-wave (CRW) combinations. Each candidate is fitted jointly. With phase and wavelength fixed the full CRW has four estimated coefficients. At each trial wavelength the five-parameter CRW solves the four linear coefficients simultaneously, then chooses the wavelength minimising training error from refined interior minima and endpoints. It also saves a separately refitted 400 km comparison. A standalone radial wave was not fitted. See `ARCHIVE_NOTES.md` for the original parameter conventions, validation design and algorithm detail.

## Additional utilities and provenance

With all dependencies installed, `python predict.py --station Arre --train A` uses the bundled manuscript fit to predict a station location. To use another run, invoke that run's copy of `predict.py`. For a different network only the chart-space predictions have the coordinate meaning supplied by its observations. `figures.py` and `prepare_coast.py` are legacy utilities for the earlier set of manuscript plots and the Natural Earth coastline. The original figure numbering differs from that of the current manuscript. They do not reproduce every final panel or the Jones selection source data. The archived numerical tables are provided for comparison. Legacy plot bitmaps and PDFs were omitted from this candidate.

The [archive notes](ARCHIVE_NOTES.md) document the historical sources and Natural Earth coastline attribution. The [station-data statement](../README.md#station-data-and-distribution) covers the bundled observations and generated results. The batch runner checks the manuscript benchmarks when it uses the archived observations and group assignments.

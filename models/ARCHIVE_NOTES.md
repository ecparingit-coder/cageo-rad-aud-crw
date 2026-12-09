# Balanacan fixed-origin displacement models

Replication files for *A family of radial displacement models and their application to transformation of historical geodetic data*. The 38 paired horizontal positions and their original 19/19 half assignments are supplied with the code.

## Reproduce the five-parameter CRW fit

With Python 3.12 and the dependencies in requirements.txt installed, run the following commands from this directory. The full CRW fits use NumPy and SciPy and require only observations.json as input.

```sh
python fit_crw_wavelength.py
python compare_model_scores.py
```

The first script fits the full CRW to all stations and repeats the entire fit on each training set in reciprocal 19/19, leave-one-station-out and four-region validation. For each trial wavelength it estimates uniform scale, the two third-order harmonic coefficients and signed wave amplitude jointly by linear least squares. It scans the wavelength range at 0.25 km intervals, refines each detected interior minimum by bounded scalar optimisation, checks the endpoints and retains the candidate with the lowest training sum of squared residuals. The wave phase at Balanacan is zero, harmonic order is three and reference length is 500 km. Predictions for withheld stations use only coefficients and wavelength fitted to their training set.

The primary scan covers 200–600 km, the range used in the earlier discrete sensitivity check. A separate 100–1000 km scan shows how solutions depend on the admissible range. The four-coefficient full CRW at 400 km is refitted on each training set for comparison. No standalone wave-only model was scored.

| Full CRW fit | All-station wavelength (km) | Calibration RMS (m) | Reciprocal 19/19 RMS (m) | Leave-one-out RMS (m) | Four-region RMS (m) |
|---|---:|---:|---:|---:|---:|
| Prescribed wavelength | 400 | 8.762 | 9.156 | 9.435 | 12.858 |
| Wavelength fitted, 200–600 km | 422.045 | 8.709 | 9.556 | 9.835 | 13.199 |
| Wider-range sensitivity, 100–1000 km | 832.818 | 7.757 | 8.575 | 8.824 | 11.805 |

At 422.045 km the all-station uniform scale is +6.426 ppm, the cosine coefficient is −1.480 ppm, the sine coefficient is +18.481 ppm and signed amplitude is +3.878 m. The wider range admits solutions with longer wavelengths, including an optimum at the upper bound for training half B. Treat both ranges as comparisons on this network. Their validation scores do not establish a physical wavelength.

## Output tables

- `outputs/crw_wavelength/` contains results of the 200–600 km fit. `outputs/crw_wavelength_wide/` contains the 100–1000 km sensitivity. Each contains four CSV files.
- `fold_parameters.csv` gives the four coefficients, wavelength, training size, test size and vector RMS for each training set. The 38-station row reports calibration error. Remaining rows report predictions at withheld stations.
- `station_predictions.csv` lists predicted correction and signed residual on the chart x and y axes in metres. `pooled_scores.csv` pools squared two-component errors equally by station.
- `profile_candidates.csv` gives every refined local minimum and both endpoints from each wavelength sweep, ordered by training residual sum of squares within each fold.
- `outputs/model_scores_with_profiled_crw.csv` combines the original nine candidate fields with the five-parameter full CRW. Its last row gives the wider-range sensitivity for the same five-parameter model. `compare_model_scores.py` regenerates this table from the three sets of output CSVs.

## Reproduce the fixed-wavelength comparisons

From a clean environment, install all dependencies and run the original analysis before repeating the five-parameter fits.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python analyze.py
python verify.py
python diagnostics.py
python figures.py
python fit_crw_wavelength.py
python compare_model_scores.py
```

On Windows activate the environment with `.venv\Scripts\activate`. Once the dependencies are installed, the analysis runs offline. The archived numeric results are included for direct inspection.

- `analyze.py` fits the original nine models across 45 training sets per model. `verify.py` checks the linear coefficients of the six-parameter joint model using the polar formulation. `results.json`, `sensitivity.json` and the original CSVs under `outputs/` preserve these baseline results.
- `diagnostics.py` regenerates the original score, station-level prediction, fold parameter, split geometry and comparison tables. Its `outputs/wavelength_selection.csv` records the earlier training-half leave-one-out choice among five discrete wavelengths. That procedure has a different objective from the continuous minimum-training-error fit.
- `figures.py` recreates the archived component, split-geometry and station-error plots. Their filenames retain the numbering of the earlier analysis. The final expanded model-family and Jones-selection illustrations are in the manuscript.
- `predict.py --station Arre --train A` applies the original six-parameter joint RAD–harmonic–wave model to a withheld station. Run it with Python. It returns the predicted geodetic coordinates on Luzon Datum. The full CRW chart predictions are in the wavelength-fit output directories.

## Inputs and units

- `observations.json` is the analysis input. Each record contains historical `id`, `station` name, Jones `code`, `region`, half-sample `group`, historical chart coordinates `x,y` and observed Jones-minus-historical corrections `dx,dy`. All four coordinates and corrections are in metres. The fixed origin is excluded. The same records are exported as outputs/station_manifest.csv.
- The chart is azimuthal equidistant on Clarke 1866, semi-axes 6378206.4 and 6356583.8 m. Its origin is 13°33′41.000″ N, 121°52′03.000″ E. A chart x,y azimuth for the model is measured counterclockwise from +x. The ellipsoidal forward geodesic azimuth for projection is measured clockwise from north. `predict.py` implements this distinction.
- `reference.json` holds earlier archived balanced-split regression targets (A→B, B→A, pooled, in metres). Some rows refer to earlier-model benchmarks outside the nine fields used here. They do not enter parameter estimation.
- Half membership follows Balanacan_Balanced_19_19_Stations.csv and is frozen. The mean radii are 336.433 and 336.561 km. This archive reproduces the exact assignment. It does not reconstruct an undocumented optimization seed.
- `coast.json` contains the cropped exteriors of Natural Earth 1:50m land from the v5.1.2 repository tag. It is used only for the location figure. `prepare_coast.py` can recreate it online from the pinned file, or offline if provided the path to the full Natural Earth land GeoJSON.

## Parameter conventions

The uniform scale and signed directional major rate are recorded as `rate` in ppm. `axis_deg` is the orientation modulo 180°. `rate_ratio` is q, the minor/major rate magnitude ratio. The optimizer internally searches q squared. A ratio of zero is the explicitly evaluated rank-one closure. `a,b` are the m=3 harmonic rates in ppm. `amp` is the signed amplitude of the radial sine in metres. The length scale is 500000 m and the fixed-wavelength comparator uses 400000 m. The continuous-wavelength fits report wavelength in kilometres. A fixed origin and fixed constants do not consume fitted parameters.

Model identifiers are `none` (zero correction), `scale` (uniform scale), `scale_wave`, `rad` (directional scale), `rad_wave`, `aud3` (uniform scale plus harmonic), `crw` (AUD plus wave), `rad_aud3` (directional scale plus harmonic), and `full` (directional scale plus harmonic plus wave). Each stage is refitted jointly.

## Sources and release

Historical positions derive from Maynard and Bond (1927) and Sutherland and Roberts (1927). Targets derive from Jones (1991), Appendix 4. Station codes follow Jones Table 9 and the documented NAMRIA cross-identification for Cabarian. See the manuscript's references for the reports and their relationship to Allman (1991). The redistributed numeric input is the analysis-ready chart table; facsimiles of the historical publications are not part of this reproduction package.

Natural Earth vector map data are in the public domain. Source: https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_50m_land.geojson. Terms: https://www.naturalearthdata.com/about/terms-of-use/.

The [station-data statement](../README.md#station-data-and-distribution) documents permission to distribute the 38 analysis-ready records with the software, including their copies in the tools and results.

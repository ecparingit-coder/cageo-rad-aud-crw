[README.md](https://github.com/user-attachments/files/36069288/README.md)
# Fixed-origin displacement models for historical geodetic data

Companion software for *A family of radial displacement models and their application to transformation of historical geodetic data*, by Enrico C. Paringit and Maria Cecilia R. Paringit. Corresponding author: Enrico C. Paringit (ecparingit@up.edu.ph).

The first tool displays and compares two sets of control stations by distance and direction from a fixed datum point. The second estimates the parameters of the radial anisotropic displacement (RAD), anisotropic undulating disk (AUD) and concentric radial wave (CRW) models, individually and in combination. The Philippine example uses 38 matched stations and fixes displacement at Balanacan.

## Quick tests

Run commands from the repository root, the folder that contains both `grouping/` and `models/`.

**Station grouping, using a browser.** Open `grouping/index.html` and select **Load manuscript data**. Each set contains 19 stations. The mean distances from Balanacan are 336.433 km for set 𝒜 and 336.561 km for set ℬ. Each contains 13 stations within 400 km. The example reuses the archived membership. The **Generate alternative split** button creates a new assignment for exploratory use.

**Automated grouping check.** With Node.js installed (tested with version 24), run

```sh
node grouping/verify.cjs
```

The output starts with `PASS:` and ends with the alternative split’s mean distances. Node.js is optional for running the browser interface.

**Model-estimation check.** Activate a Python 3.12 environment. With that environment active, install the two numerical dependencies and run the bundled tests.

```sh
python -m pip install numpy==2.3.5 scipy==1.17.0
python models/test_workbench.py -v
```

Expected output includes `Ran 3 tests` and `OK`. The tests check the reciprocal predictions, wavelength selection using training stations alone, and the handling of a degenerate station geometry. The input is `models/observations.json`, and the reference scores are in `models/outputs/model_scores_with_profiled_crw.csv`.

## Interactive estimation

From the same environment and folder, launch the local estimator.

```sh
python models/serve.py
```

Open the local address printed in the terminal. Select **Control-point grouping** to inspect the stations, then **Fit these groups in the estimator** to transfer the displayed assignments. In the estimator, choose the validation scheme and models, then select **Fit selected models**. Choose a model and training fold to inspect coefficients and station residuals. Scores, coefficients and predictions can be exported as CSV. A run can also be saved as JSON and replayed in Python. Press Ctrl+C in the terminal to stop the server. The interactive tools run locally after dependency installation.

## Reproduce the manuscript’s numerical comparisons

The following command uses the archived 19/19 split, reruns the fixed- and fitted-wavelength analyses, and writes the results to a new directory. Use a different output directory name for each subsequent run.

```sh
python models/run.py --output manuscript-run
```

Read the `Balanced` column of `manuscript-run/outputs/model_scores_with_profiled_crw.csv` for the pooled horizontal vector RMS across both directions of the 19/19 split.

| Model or fit | Row identifier | Expected RMS (m) |
|---|---|---:|
| No correction | `none` | 11.387 |
| RAD | `rad` | 12.053 |
| RAD with the third-order angular harmonic | `rad_aud3` | 9.594 |
| RAD with the harmonic and a 400 km wave, fitted jointly | `full` | 8.920 |
| Full CRW with a fitted wavelength, 100–1000 km sensitivity range | `crw_5_100_1000_km_sensitivity` | 8.575 |

The last two rows represent different models. The joint model combines a direction-dependent scale, harmonic and fixed-wavelength wave. Full CRW uses a uniform scale, two harmonic coefficients, signed wave amplitude and, when fitted, wavelength. Each validation fold re-estimates the free parameters using its training stations.

For the additional geographic prediction and legacy plotting utilities, install all pinned packages with `python -m pip install -r models/requirements.txt`.

## Software licence and citation

The original software in `grouping/` and `models/`, including the browser interfaces and Python estimators, is available under the [MIT License](LICENSE). If you use the software in a publication, please cite the companion paper by Enrico C. Paringit and Maria Cecilia R. Paringit named above.

The following data statement covers the historical observations and derived results. The Natural Earth coastline in `models/coast.json` is public-domain map data. Its source and terms are listed in the [archive notes](models/ARCHIVE_NOTES.md#sources-and-release).

## Station data and distribution

The corresponding author confirms that the 38 analysis-ready station records and their archived 19/19 assignments may be distributed publicly with this software. This covers the [model input](models/observations.json), the same observations embedded in the [grouping tool](grouping/index.html), the [station manifest](models/outputs/station_manifest.csv), and the station data and derived results in the [model outputs](models/outputs).

The example records give the station identifier, name, Jones code, region, group, chart coordinates and two observed correction components. Coordinates and corrections are in metres. The chart is centred on Balanacan. The correction convention is Jones minus historical. The two group labels are stored as `A` and `B` in the data files.

## Documentation and scope

- [Grouping guide](grouping/README.md) covers the input formats, distance and azimuth statistics, alternative splits and exports.
- [Estimation guide](models/README.md) explains the model settings, batch scripts, output files and their relationship to the paper’s tables.
- [Archive notes](models/ARCHIVE_NOTES.md) identify the historical coordinate and coastline sources and describe the model conventions.

The supplied chart observations support the model comparisons. Reconstructing Jones’s full historical used/unused comparison requires additional report records. The legacy plotting script generates an earlier figure set and reproduces only part of the final manuscript artwork.

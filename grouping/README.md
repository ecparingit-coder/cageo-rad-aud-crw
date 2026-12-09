# Distance-balanced control point grouping

Open `index.html` directly in a modern browser. The page works offline and keeps data on the device. The default supplies the 38 common Philippine stations from the manuscript replication package and replays the archived A/B assignments. Use the station or cumulative-distance plot, review the group summaries, and download the chart as SVG. A fresh browser session starts from the manuscript preset.

The [station-data statement](../README.md#station-data-and-distribution) covers the 38 records embedded in this page and exported by the tool.

## Reproduce or explore

1. **Manuscript replication.** Choose **Load manuscript data**. Each group contains 19 stations, with mean radii of 336.433 km and 336.561 km. Each contains 13 stations within 400 km. **Export observations JSON** produces `observations-manuscript.json` for the estimator. The archive supplies the group memberships directly.
2. **Alternative partition.** Choose **Generate alternative split**. This new deterministic procedure uses only radius and station ID. It is available for sensitivity analyses or other networks. Exported model input is named `observations-alternative.json`. **Use supplied groups** restores the assignments from the loaded dataset when present.
3. **Your own data.** Import the paper's `station_manifest.csv`, `observations.json` or a compatible file. Inputs with no groups receive an alternative split automatically.

## Input and output

A CSV header or each record in a JSON array must provide `id,station,x,y`. IDs are unique safe integers. Supply the name, and coordinates in metres in one common fixed-origin chart, east-positive and north-positive. For distances from a physical datum point on an ellipsoid, compute an azimuthal equidistant chart in that datum upstream. Raw latitude/longitude, arbitrary grid coordinates or chart axes with another origin will yield incorrect values. Exclude the datum point itself. The manuscript data use the Balanacan chart and Clarke 1866 ellipsoid.

Full model input also requires `code,region,dx,dy`. Supply both measured displacement components in chart metres. Optional `group` must be uniformly empty or include A and B across all records. All exports preserve the nine canonical fields and sort by station ID. Extra columns are ignored. The CSV manifest supports geometry-only inputs; the JSON button is enabled when each record contains the required model fields. Groups with insufficient control to fit a particular transformation must be evaluated in the fitting tool. The program performs grouping and descriptive statistics only.

Choose **Export observations JSON** and supply the resulting file to Tool 2. For example, use `python run.py --observations path/to/observations-alternative.json --output new_output_directory` from the modelling tool directory. The archived study split is the input for reproducing the reported fit.

## Alternative splitting rule and statistics

Sort stations by increasing radius; break ties by station ID. For an odd count, place the median in A. Pair adjacent stations among the remaining records. Starting with each pair's midpoint provisionally assigned to A, process pairs in decreasing order of their radial difference. Assign the larger radius to A when its provisional total is below its target share of the total radius; otherwise assign the smaller radius to A. Assign the other member to B. The target share is the fraction of stations in A. Equal gaps use the ID of the smaller-radius member as a tie-breaker. This heuristic balances counts and favours matching mean radii. Close matches of mean distance alone do not establish azimuthal balance or spatial independence. Inspect the station plot and group statistics when designing validation.

Radius is the chart vector norm. Circular mean bearings average unit direction vectors; concentration is the norm of their mean (zero for a cancelling distribution, one for coincident bearings). The program marks the mean bearing undefined if concentration falls below the numerical tolerance. Distances on the cumulative plot use within-group denominators.

## Verification

The optional command `node verify.cjs` runs regression checks for the embedded paper data, CSV round trips, geometry-only assignment, response-independent grouping, input order, odd sample sizes and invalid inputs. The page itself requires no installation.

## Send a split to the model estimator

Start `python models/serve.py` from the extracted package's main folder, then open **Control-point grouping** from the estimator. After selecting or generating a partition, click **Fit these groups in the estimator**. The handoff preserves both correction components and the displayed group memberships. The estimator opens in the same tab and fits this dataset. In standalone file mode, export the observations JSON, then use **Import JSON** in the running estimator.

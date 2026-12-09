"""Optional: create the map background from Natural Earth; fitting uses no map data."""
import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parent
URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_land.geojson"
if len(sys.argv) > 1:
    land = json.loads(Path(sys.argv[1]).read_text())
else:
    with urllib.request.urlopen(URL) as stream:
        land = json.load(stream)


def crop(points, axis, bound, keep):
    if not points:
        return []
    output = []
    last = points[-1]
    for point in points:
        if keep(point[axis], bound) != keep(last[axis], bound):
            t = (bound - last[axis]) / (point[axis] - last[axis])
            output.append([last[0] + t * (point[0] - last[0]), last[1] + t * (point[1] - last[1])])
        if keep(point[axis], bound):
            output.append(point)
        last = point
    return output


bounds = (116.7, 126.8, 7.8, 20.95)
parts = []
for feature in land["features"]:
    west, south, east, north = feature["bbox"]
    if west > bounds[1] or east < bounds[0] or south > bounds[3] or north < bounds[2]:
        continue
    geometry = feature["geometry"]
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    for rings in polygons:
        # Only the coast (exterior) is used on the small-scale location map.
        points = rings[0]
        for axis, bound, keep in ((0, bounds[0], float.__ge__), (0, bounds[1], float.__le__),
                                  (1, bounds[2], float.__ge__), (1, bounds[3], float.__le__)):
            points = crop([[float(x), float(y)] for x, y in points], axis, bound, keep)
        if len(points) > 2:
            parts.append([[round(x, 5), round(y, 5)] for x, y in points])
(ROOT / "coast.json").write_text(json.dumps(parts, separators=(",", ":")))


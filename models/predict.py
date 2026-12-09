"""Apply the jointly fitted correction to a historical Luzon Datum coordinate."""
import argparse
import json
import math
from pathlib import Path

from geographiclib.geodesic import Geodesic

ROOT = Path(__file__).resolve().parent
ORIGIN = (13 + 33/60 + 41/3600, 121 + 52/60 + 3/3600)
GEOD = Geodesic(6378206.4, (6378206.4 - 6356583.8) / 6378206.4)


def to_chart(lat, lon):
    inverse = GEOD.Inverse(*ORIGIN, lat, lon)
    azimuth = math.radians(inverse["azi1"])
    return inverse["s12"] * math.sin(azimuth), inverse["s12"] * math.cos(azimuth)


def to_geographic(x, y):
    azimuth = math.degrees(math.atan2(x, y))
    direct = GEOD.Direct(*ORIGIN, azimuth, math.hypot(x, y))
    return direct["lat2"], direct["lon2"]


def displacement(x, y, f, length_m, wavelength_m):
    r = math.hypot(x, y)
    if r == 0:
        return 0., 0.
    theta = math.atan2(y, x)
    dtheta = theta - math.radians(f["axis_deg"])
    radial = 1e-6 * r * f["rate"] * math.hypot(math.cos(dtheta), f["rate_ratio"] * math.sin(dtheta))
    radial += f["amp"] * math.sin(2 * math.pi * r / wavelength_m)
    c, s = math.cos(3*theta), math.sin(3*theta)
    hscale = r*r/length_m * 1e-6
    radial += hscale * (f["a"] * c + f["b"] * s)
    tangent = hscale * (-f["a"] * s + f["b"] * c)
    return (radial*x - tangent*y)/r, (radial*y + tangent*x)/r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    inp = ap.add_mutually_exclusive_group(required=True)
    inp.add_argument("--station", help="An archived historical station name, such as Arre")
    inp.add_argument("--latlon", nargs=2, type=float, metavar=("LAT_DEG", "LON_DEG"),
                     help="Historical latitude and longitude on Luzon Datum (Clarke 1866)")
    ap.add_argument("--train", choices=("all", "A", "B"), default="all", help="Calibration sample")
    args = ap.parse_args()
    data = json.loads((ROOT / "results.json").read_text())
    label = "All stations" if args.train == "all" else "Train "+args.train
    fit = next(f for f in data["fits"] if f["key"] == "full" and f["label"] == label)
    if args.station is not None:
        records = [s for s in data["observations"] if s["station"].casefold() == args.station.casefold()]
        if not records:
            ap.error("Unknown archived station. See outputs/station_manifest.csv.")
        x, y = records[0]["x"], records[0]["y"]
    else:
        lat, lon = args.latlon
        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            ap.error("Latitude and longitude must be finite decimal degrees in their geographic ranges.")
        x, y = to_chart(lat, lon)
    dx, dy = displacement(x, y, fit, data["length_m"], data["wavelength_m"])
    predicted_lat, predicted_lon = to_geographic(x + dx, y + dy)
    print(json.dumps(dict(training=label, source_chart_x_m=x, source_chart_y_m=y,
                          correction_x_m=dx, correction_y_m=dy, predicted_luzon_latitude_deg=predicted_lat,
                          predicted_luzon_longitude_deg=predicted_lon), indent=2))


if __name__ == "__main__":
    main()


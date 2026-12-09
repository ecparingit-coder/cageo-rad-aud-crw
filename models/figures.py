"""Generate the three manuscript figures from results.json and the supplied coast."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from geographiclib.geodesic import Geodesic
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
d = json.loads((ROOT / "results.json").read_text())
stations = d["observations"]
xy = np.array([[s["x"], s["y"]] for s in stations])
obs = np.array([[s["dx"], s["dy"]] for s in stations])
radius = np.linalg.norm(xy, axis=1)
rkm = radius / 1000
names = np.array([s["station"] for s in stations])
angles = np.arctan2(xy[:, 1], xy[:, 0])
blue, amber, ink, green, grey = "#176789", "#a64724", "#172934", "#237766", "#667680"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 10.8,
                     "axes.labelsize": 9.5, "axes.edgecolor": "#63717a", "axes.labelcolor": ink,
                     "text.color": ink, "xtick.color": ink, "ytick.color": ink,
                     "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False, "legend.fontsize": 8.4})


def export(fig, stem):
    fig.savefig(OUT / (stem + ".png"), dpi=350, bbox_inches="tight", pad_inches=0.09, facecolor="white")
    fig.savefig(OUT / (stem + ".pdf"), bbox_inches="tight", pad_inches=0.09, facecolor="white")
    plt.close(fig)


def titles(ax, title):
    ax.set_title(title, loc="left", fontweight="bold", pad=9)


def predictions(key, scheme):
    rows = sorted((f for f in d["predictions"] if f["key"] == key and f["scheme"] == scheme), key=lambda a:a["row"])
    return np.array([[f["px"], f["py"]] for f in rows])


lat0, lon0 = 13 + 33/60 + 41/3600, 121 + 52/60 + 3/3600
geod = Geodesic(6378206.4, (6378206.4-6356583.8)/6378206.4)
coords = [geod.Direct(lat0, lon0, 90-np.rad2deg(a), r) for a, r in zip(angles, radius)]
lon, lat = np.array([[p["lon2"], p["lat2"]] for p in coords]).T
fig, (m, e) = plt.subplots(1, 2, figsize=(7.45, 4.1), gridspec_kw={"width_ratios":[1.02, 1.05]}, constrained_layout=True)
for exterior in json.loads((ROOT/"coast.json").read_text()):
    m.add_patch(Polygon(exterior, closed=True, facecolor="#e1e3df", edgecolor="#939c99", linewidth=.32, zorder=1))
m.set_xlim(116.7, 126.8)
m.set_ylim(7.8, 20.95)
m.set_aspect(1/np.cos(np.deg2rad(14)))
m.set_xticks([118,122,126], ["118° E","122° E","126° E"])
m.set_yticks([8,12,16,20], ["8° N","12° N","16° N","20° N"])
m.tick_params(labelsize=8)
m.grid(True, linewidth=.4, color="#d2dadd", alpha=.8, zorder=0)
m.set_axisbelow(True)
for group, mark, color, ls in (("A","o",blue,"-"),("B","^",amber,"--")):
    mask = np.array([s["group"] == group for s in stations])
    m.scatter(lon[mask], lat[mask], color=color, marker=mark, s=23, edgecolor="white", linewidth=.45, zorder=3)
    r = np.sort(rkm[mask])
    e.step(np.r_[0,r,760], np.r_[0, np.arange(1,20)/19,1], where="post",
           color=color, lw=1.8, ls=ls, label=f"Half {group}  (n = 19)")
m.scatter(lon0,lat0,color=ink,marker="*",s=93,edgecolor="white",linewidth=.7,zorder=4)
m.annotate("Balanacan",(lon0,lat0),xytext=(-6,-13),textcoords="offset points",ha="right",fontsize=8,color=ink)
m.legend(handles=[Line2D([],[],ls="",marker="o",color=blue,label="A"),
                  Line2D([],[],ls="",marker="^",color=amber,label="B")],loc="upper left",ncol=2,
         borderpad=.05,handlelength=.8,handletextpad=.2,columnspacing=.9)
titles(m,"a   Station geometry")
titles(e,"b   Radial coverage")
e.set(xlabel="Distance from Balanacan (km)", ylabel="Cumulative share of stations", xlim=(0,760), ylim=(0,1.04))
e.set_xticks([0,200,400,600]);e.set_yticks([0,.25,.5,.75,1],["0","0.25","0.50","0.75","1.00"])
e.grid(axis="y",color="#d6dddd",lw=.55);e.legend(loc="lower right")
export(fig,"figure_2_geometry")

params = next(f for f in d["fits"] if f["key"]=="full" and f["scheme"]=="Full sample")
amp, beta, a, b = [params[key] for key in ("amp","rate","a","b")]
psi = np.deg2rad(params["axis_deg"])
rat = params["rate_ratio"]
theta = np.linspace(0,2*np.pi,401)
r0 = 300000
direction = np.hypot(np.cos(theta-psi), rat*np.sin(theta-psi))
dr = beta*1e-6*r0*direction
c, s = np.cos(3*theta), np.sin(3*theta)
hr = r0*r0/d["length_m"]*1e-6*(a*c+b*s)
ht = r0*r0/d["length_m"]*1e-6*(-a*s+b*c)
wave = amp*np.sin(2*np.pi*radius/d["wavelength_m"])
partial = np.sum((obs-predictions("full","Full sample")) * (xy/radius[:,None]),axis=1) + wave
fig,(l,r)=plt.subplots(1,2,figsize=(7.45,3.45),constrained_layout=True)
l.plot(np.rad2deg(theta),dr,color=ink,lw=1.8,label="RAD radial")
l.plot(np.rad2deg(theta),hr,color=blue,lw=1.55,label="Harmonic radial")
l.plot(np.rad2deg(theta),ht,color=amber,lw=1.55,ls="--",label="Harmonic tangential")
l.axhline(0,color=grey,lw=.6,zorder=0)
l.set(xlim=(0,360),ylim=(-4.4,5.7),xlabel="Direction from chart +x (degrees)",ylabel="Displacement (m)")
l.set_xticks([0,90,180,270,360]);l.legend(loc="upper center",ncol=1,fontsize=7.3,bbox_to_anchor=(.49,1.02),handlelength=1.45,labelspacing=.1,frameon=True,facecolor="white",edgecolor="none")
titles(l,"a   Direction at 300 km")
rg=np.linspace(0,760,500)
r.axhline(0,color=grey,lw=.75,zorder=0)
r.scatter(rkm,partial,s=17,facecolor="#b1bcc1",edgecolor="#465961",lw=.45,label="Partial radial residual",zorder=2)
r.plot(rg,amp*np.sin(2*np.pi*rg*1000/d["wavelength_m"]),color=green,lw=2.3,label="Fitted wave",zorder=3)
r.set(xlim=(0,760),xlabel="Distance from Balanacan (km)",ylabel="Radial displacement (m)")
r.set_xticks([0,200,400,600]);r.legend(loc="upper left",fontsize=7.7)
titles(r,"b   Wave versus radius")
export(fig,"figure_1_components")

fig,axes=plt.subplots(1,2,figsize=(7.45,3.63),constrained_layout=True,sharex=True,sharey=True)
for ax,scheme,title in zip(axes,("Balanced","Geographic"),("a   Exchange the 19-station halves","b   Withhold a geographic region")):
    baseline=np.linalg.norm(obs,axis=1)
    joint=np.linalg.norm(obs-predictions("full",scheme),axis=1)
    different=joint < baseline
    for mask,mark,color in ((different,"o",blue),(~different,"^",amber)):
        ax.scatter(baseline[mask],joint[mask],s=23,marker=mark,c=color,alpha=.85,edgecolors="white",linewidths=.45,zorder=3)
    lim=43
    ax.plot([0,lim],[0,lim],lw=1,color="#646d71",ls="--",zorder=0)
    ax.set(xlim=(0,lim),ylim=(0,lim),xlabel="Uncorrected error (m)",aspect="equal")
    ax.set_xticks([0,10,20,30,40]);ax.set_yticks([0,10,20,30,40])
    ax.text(.04,.92,f"{different.sum()}/38 improved",transform=ax.transAxes,fontsize=9)
    ax.grid(color="#dfe4e3",lw=.45)
    assert max(joint.max(),baseline.max()) < lim
    titles(ax,title)
axes[0].set_ylabel("Joint-model error (m)")
export(fig,"figure_3_station_errors")


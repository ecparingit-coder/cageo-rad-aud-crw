import json
import numpy as np
from pathlib import Path
p=Path(__file__).resolve().parent
d=json.loads((p/"results.json").read_text())
z=d["observations"]
r=np.array([np.hypot(t["x"],t["y"]) for t in z])
theta=np.array([np.arctan2(t["y"],t["x"]) for t in z])
c,s=np.cos(theta),np.sin(theta)
y=np.array([[t["dx"],t["dy"]] for t in z])
ypolar=np.column_stack((c*y[:,0]+s*y[:,1],-s*y[:,0]+c*y[:,1]))
rows={}; evalrows={}
for tiny in [0.,1e-3]:
    by_scheme={}
    for f in d["fits"]:
        if f["key"]!="full": continue
        scheme,label=f["scheme"],f["label"]
        if scheme=="Full sample": tr=te=np.ones(len(z),dtype=bool)
        elif scheme=="Balanced":
            tr=np.array([v["group"]==label[-1] for v in z]); te=~tr
        elif scheme=="Geographic":
            te=np.array([v["region"]==label for v in z]); tr=~te
        else:
            te=np.array([v["station"]==label for v in z]); tr=~te
        ps=np.deg2rad(f["axis_deg"]); ratio=f["rate_ratio"] or tiny
        R=np.sqrt(np.cos(theta-ps)**2 + ratio**2*np.sin(theta-ps)**2)
        D=np.zeros((len(z),2,4))
        D[:,0,0]=r*R/1e6
        D[:,0,1]=r**2/d["length_m"]/1e6*np.cos(3*theta)
        D[:,1,1]=-r**2/d["length_m"]/1e6*np.sin(3*theta)
        D[:,0,2]=r**2/d["length_m"]/1e6*np.sin(3*theta)
        D[:,1,2]=r**2/d["length_m"]/1e6*np.cos(3*theta)
        D[:,0,3]=np.sin(2*np.pi*r/d["wavelength_m"])
        b=np.linalg.lstsq(D[tr].reshape(-1,4),ypolar[tr].ravel(),rcond=None)[0]
        residual=ypolar[te]-D[te]@b
        score=float(np.sqrt(np.mean(np.sum(residual**2,axis=1))))
        if tiny==0:
            assert abs(score-f["test_rms"]) < 2e-8
        by_scheme.setdefault(scheme,[]).extend(np.sum(residual**2,axis=1).tolist())
    for scheme,vals in by_scheme.items():
        rows.setdefault(scheme,[]).append(float(np.sqrt(np.mean(vals))))
print("Boundary and finite positive minor/major rate ratio 0.001",rows)
print("Largest absolute difference of four aggregate scores",max(abs(v[1]-v[0]) for v in rows.values()))
(p/"sensitivity.json").write_text(json.dumps(rows))


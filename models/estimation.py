"""Shared numerical estimators for the command line and the interactive interface.

Chart coordinates and corrections are in metres. Rates are expressed in ppm,
the directional-axis angle in degrees counterclockwise from east, and the
wave search in kilometres. Each instance owns one immutable station geometry.
"""
import numpy as np
from scipy.optimize import differential_evolution, minimize, minimize_scalar

REF_LENGTH_M = 500000.
SCAN_STEP_KM = 0.25
SEARCHES = {"crw_wavelength": (200., 600.), "crw_wavelength_wide": (100., 1000.)}

MODELS = [
    ("none","No correction",0,False,False,False),
    ("scale","Uniform scale",1,False,False,False),
    ("scale_wave","Uniform scale + radial wave",2,False,False,True),
    ("rad","RAD",3,True,False,False),
    ("rad_wave","RAD + radial wave",4,True,False,True),
    ("aud3","AUD",3,False,True,False),
    ("crw","CRW",4,False,True,True),
    ("rad_aud3","RAD + AUD",5,True,True,False),
    ("full","RAD + AUD + radial wave",6,True,True,True),
]

def validation_folds(stations, scheme=None):
    """Yield (scheme, training/holdout label, training indices, scored indices)."""
    ids = np.arange(len(stations))
    if scheme is None or scheme == "Full sample":
        yield "Full sample", "All stations", ids, ids
    if scheme is None or scheme == "Balanced":
        for group in ("A", "B"):
            train = np.array([s["group"] == group for s in stations])
            yield "Balanced", f"Train {group}", ids[train], ids[~train]
    if scheme is None or scheme == "Geographic":
        regions = list(dict.fromkeys(s["region"] for s in stations))
        manuscript_order = ["North of Balanacan", "Southwest", "East (12.5N to origin)", "Southeast (<12.5N)"]
        if set(regions) == set(manuscript_order):
            regions = manuscript_order
        for region in regions:
            test = np.array([s["region"] == region for s in stations])
            yield "Geographic", region, ids[~test], ids[test]
    if scheme is None or scheme == "Leave one out":
        for i, station in enumerate(stations):
            yield "Leave one out", station["station"], ids[ids != i], ids[i:i+1]


def rms(values):
    """Horizontal vector RMS in metres, with equal weight per station."""
    return float(np.sqrt(np.mean(np.sum(values*values,axis=1))))


class ShapeProfile:
    """Profile out all signed linear coefficients before comparing ellipse shapes."""
    def __init__(self, field, train, z):
        self.xp = field.xy_ppm[train]
        self.theta = field.angle[train]
        target = field.observed[train].ravel()
        if z.shape[2]:
            basis = z[train].reshape(target.size, -1)
            if np.linalg.matrix_rank(basis) != basis.shape[1]:
                raise ValueError("The harmonic or wave columns are dependent on these training stations.")
            U, _ = np.linalg.qr(basis, mode="reduced")
            residual = target-U@(U.T@target)
            self.B = np.einsum("ndk,nd->kn", U.reshape(len(train),2,-1), field.radial[train])
        else:
            self.B = np.empty((0, len(train)))
            residual = target
        self.h = np.einsum("nd,nd->n", residual.reshape(-1,2), field.radial[train])

    def gains(self, magnitudes):
        """Training SSE removed by a radial shape after projecting out the linear terms."""
        n = self.h@magnitudes
        b = self.B@magnitudes
        den = (magnitudes*magnitudes).sum(axis=0) - (b*b).sum(axis=0)
        return n*n/den

    def axes(self, psi):
        cs, sn = np.cos(psi), np.sin(psi)
        return (self.xp[:,0]*cs + self.xp[:,1]*sn,
                -self.xp[:,0]*sn + self.xp[:,1]*cs)

    def objective(self, params, grad=False):
        psi, metric_ratio = params
        p,q = self.axes(psi)
        t = np.sqrt(p*p+metric_ratio*q*q)
        if not grad:
            return -self.gains(t)
        proj = self.B@t
        den = t@t-proj@proj
        v = self.h@t
        dt = -2*(v/den)*(self.h-v/den*(t-self.B.T@proj))
        der_psi = (1-metric_ratio)*p*q/t
        der_ratio = .5*q*q/t
        return -v*v/den, np.array([dt@der_psi,dt@der_ratio])

    def boundary(self):
        # On each arc the absolute projection is linear in (cos psi, sin psi).
        cuts = np.unique(np.r_[0., np.mod(self.theta+np.pi/2,np.pi), np.pi])
        candidates = list(cuts)
        for lo,hi in zip(cuts[:-1],cuts[1:]):
            p,_=self.axes((lo+hi)/2)
            D = self.xp * np.sign(p)[:,None]
            PD = self.B@D
            gram = D.T@D-PD.T@PD
            coeff = np.linalg.solve(gram,D.T@self.h)
            psi = np.arctan2(coeff[1], coeff[0])%np.pi
            if lo < psi < hi:
                candidates.append(psi)
        angles = np.asarray(candidates)
        mag = np.abs(self.xp @ np.array([np.cos(angles),np.sin(angles)]))
        g = self.gains(mag)
        i = np.argmax(g)
        return float(angles[i]%np.pi), float(g[i])

    def best(self, confirm=False):
        psi_b, g_b = self.boundary()
        iso = self.objective((0.,1.))
        best = (-g_b,psi_b,0.)
        if iso < best[0]-1e-9:
            best=(iso,0.,1.)
        angles = np.arange(120)*np.pi/120
        ratios = np.array([1e-5,.001,.015,.07,.19,.4,.65,.9,1.])
        p=self.xp @ np.array([np.cos(angles),np.sin(angles)])
        q=self.xp @ np.array([-np.sin(angles),np.cos(angles)])
        mags=np.sqrt(p[:,:,None]**2+q[:,:,None]**2*ratios)
        grid=self.gains(mags.reshape(len(self.xp),-1)).reshape(len(angles),-1)
        starts=[(psi_b, .002)]
        for angular_ids in np.array_split(np.arange(len(angles)),10):
            i,j=np.unravel_index(np.argmax(grid[angular_ids]),(len(angular_ids),len(ratios)))
            starts.append((angles[angular_ids[i]],ratios[j]))
        for start in starts:
            fit=minimize(lambda z:self.objective(z,True),start,jac=True,method="L-BFGS-B",
                         bounds=[(None,None),(1e-12,1.)],
                         options={"ftol":1e-13,"gtol":1e-8,"maxiter":200})
            if fit.fun < best[0]-1e-8:
                best=(float(fit.fun),float(fit.x[0]%np.pi),float(fit.x[1]))
        if confirm:
            # Independent global search complements the analytical boundary and multistart interior.
            result=differential_evolution(lambda z:self.objective((z[0],z[1]**2)),
                        [(0.,np.pi),(0.,1.)],popsize=18,seed=1927,tol=1e-10,polish=True)
            if result.fun < best[0]-1e-7:
                raise ValueError(("shape search disagreement",best,result.x,result.fun))
        return best[1], best[2]


class DisplacementField:
    """Build the harmonic and radial basis once and fit on explicit training indices."""

    def __init__(self, stations):
        self.xy = np.array([[s["x"], s["y"]] for s in stations], dtype=float)
        self.observed = np.array([[s["dx"], s["dy"]] for s in stations], dtype=float)
        self.radius = np.linalg.norm(self.xy, axis=1)
        self.radial = self.xy / self.radius[:, None]
        self.xy_ppm = self.xy / 1e6
        x, y = self.xy.T
        self.angle = np.arctan2(y, x)
        self.harmonic = np.stack((np.column_stack((x*x-y*y, -2*x*y)),
                                  np.column_stack((2*x*y, x*x-y*y))), axis=2) / (REF_LENGTH_M * 1e6)
        self.crw_basis = np.concatenate((self.xy_ppm[:, :, None], self.harmonic), axis=2)

    def wave(self, wavelength_km):
        if not np.isfinite(wavelength_km) or wavelength_km <= 0:
            raise ValueError("The wavelength must be positive and finite.")
        return (self.radial * np.sin(2*np.pi*self.radius/(1000*wavelength_km))[:, None])[:, :, None]

    def fit_fixed(self, model, train, test, wavelength_km=400., confirm=False):
        """Fit a named candidate on train and evaluate it on test.

        ShapeProfile searches the orientation and minor/major ratio for RAD.
        At the chosen shape, a single linear solve estimates every signed
        coefficient, including harmonic and wave terms when present.
        """
        key, _, _, directional, with_harmonic, with_wave = model
        if key == "none":
            return np.zeros_like(self.observed[test]), {}, rms(self.observed[train])

        pieces = []
        names = ["rate"]
        if with_harmonic:
            pieces.append(self.harmonic)
            names.extend(("a", "b"))
        if with_wave:
            pieces.append(self.wave(wavelength_km))
            names.append("amp")
        extra = np.concatenate(pieces, axis=2) if pieces else np.empty((len(self.xy), 2, 0))

        if directional:
            if np.linalg.matrix_rank(self.xy_ppm[train]) < 2:
                raise ValueError("The training geometry cannot resolve a directional scale on two axes.")
            profile = ShapeProfile(self, train, extra)
            angle, squared_ratio = profile.best(confirm)
            cosine, sine = np.cos(angle), np.sin(angle)
            major = self.xy_ppm @ np.array([cosine, sine])
            minor = self.xy_ppm @ np.array([-sine, cosine])
            magnitude = np.sqrt(major**2 + squared_ratio * minor**2)
        else:
            magnitude = self.radius / 1e6

        scale_column = (self.radial * magnitude[:, None])[:, :, None]
        design = np.concatenate((scale_column, extra), axis=2)
        training_matrix = design[train].reshape(2 * len(train), -1)
        coeff, _, rank, _ = np.linalg.lstsq(training_matrix, self.observed[train].ravel(), rcond=None)
        if rank != len(coeff):
            raise ValueError("The selected coefficients are not identifiable from this training geometry.")
        predictions = design @ coeff
        terms = dict(zip(names, map(float, coeff)))
        if directional:
            terms["axis_deg"] = float(np.rad2deg(angle))
            terms["rate_ratio"] = float(np.sqrt(squared_ratio))
            terms["shape"] = {0.: "rank one", 1.: "isotropic"}.get(squared_ratio, "finite ellipse")
        return predictions[test], terms, rms(self.observed[train] - predictions[train])

    def solve_crw(self, indices, wavelength_km):
        """Solve k0, a3, b3 and A together at one trial wavelength."""
        matrix = np.concatenate((self.crw_basis, self.wave(wavelength_km)), axis=2)
        train_matrix = matrix[indices].reshape(-1,4)
        coefficients, _, rank, _ = np.linalg.lstsq(train_matrix, self.observed[indices].ravel(), rcond=None)
        if rank < 4:
            raise ValueError(f"Rank deficient CRW at {wavelength_km} km")
        residuals = self.observed - matrix @ coefficients
        sse = np.sum(residuals[indices]**2)
        return sse, coefficients, residuals

    def profile_crw(self, indices, limits_km):
        """Scan training SSE, refine each local minimum, and compare both endpoints."""
        lower, upper = limits_km
        if not 0 < lower < upper or not np.isfinite(upper):
            raise ValueError("CRW wavelength limits must be positive, finite and increasing.")
        grid = np.append(np.arange(lower, upper, SCAN_STEP_KM), upper)
        scores = np.array([self.solve_crw(indices, lam)[0] for lam in grid])
        candidates = [("lower endpoint", grid[0]), ("upper endpoint", grid[-1])]
        middle = scores[1:-1]
        lows = np.flatnonzero((middle <= scores[:-2]) & (middle <= scores[2:]) &
                              ((middle < scores[:-2]) | (middle < scores[2:]))) + 1
        for j in lows:
            fit = minimize_scalar(lambda lam: self.solve_crw(indices, lam)[0],
                                  bounds=(grid[j-1], grid[j+1]), method="bounded",
                                  options={"xatol": 1e-9})
            if not fit.success:
                raise RuntimeError(fit.message)
            candidates.append(("interior minimum", fit.x))
        return sorted([(self.solve_crw(indices, lam)[0], lam, kind) for kind,lam in candidates])

"""Calcul géométrique de l'inclinaison des aiguilles (aucune dépendance IA).

Convention des points, la même partout (annotation Roboflow, modèle, calcul) :
    point 0 = base   : bas de la barre de l'aiguille, là où elle sort du plastique
    point 1 = pointe : centre de la pointe
"""
from dataclasses import dataclass, field
import math
import numpy as np


@dataclass
class Aiguille:
    base: tuple
    pointe: tuple
    angle_deg: float = 0.0
    decalage_mm: float = 0.0
    nok: bool = False
    seuil_deg: float = 0.0     # seuil appliqué à cette aiguille
    ecart: tuple = (0.0, 0.0)  # écart pointe - base (px, sans la part commune) : x > 0 = vers la droite

    @property
    def sens(self):
        """Côté vers lequel la pointe s'écarte de la base, vu sur l'image."""
        x, y = self.ecart
        if abs(x) >= abs(y):
            return "droite" if x > 0 else "gauche"
        return "bas" if y > 0 else "haut"


@dataclass
class Resultat:
    aiguilles: list = field(default_factory=list)
    nb_attendu: int = 0
    seuil_deg: float = 4.0
    px_par_mm: float = 0.0

    @property
    def nb_nok(self):
        return sum(a.nok for a in self.aiguilles)

    @property
    def nb_manquantes(self):
        return max(0, self.nb_attendu - len(self.aiguilles)) if self.nb_attendu else 0

    @property
    def ok(self):
        return self.nb_nok == 0 and self.nb_manquantes == 0 and len(self.aiguilles) > 0

    @property
    def seuils_texte(self):
        """Seuils réellement appliqués, pour le journal : « 3 » ou « 3 (n°8 : 7) »."""
        part = [f"n°{i} : {a.seuil_deg:g}" for i, a in enumerate(self.aiguilles, 1)
                if a.seuil_deg and a.seuil_deg != self.seuil_deg]
        return f"{self.seuil_deg:g}" + (f" ({', '.join(part)})" if part else "")

    @property
    def motif(self):
        if not self.aiguilles:
            return "aucune aiguille detectee"
        m = []
        if self.nb_nok:
            m.append(f"{self.nb_nok} aiguille(s) pliee(s)")
        if self.nb_manquantes:
            m.append(f"{self.nb_manquantes} aiguille(s) manquante(s)")
        return ", ".join(m) or "conforme"


def _trier(pins):
    """Ordre de lecture : rangée par rangée (haut -> bas), puis gauche -> droite."""
    if not pins:
        return pins
    ys = np.array([p[0][1] for p in pins])
    xs = np.array([p[0][0] for p in pins])
    # pas approximatif = médiane des plus petites distances
    pts = np.c_[xs, ys]
    d = np.sqrt(((pts[:, None] - pts[None]) ** 2).sum(-1)); np.fill_diagonal(d, np.inf)
    tol = 0.5 * float(np.median(d.min(1))) if len(pins) > 1 else 1.0
    rangee = np.round((ys - ys.min()) / max(tol, 1e-6) / 2).astype(int)
    ordre = sorted(range(len(pins)), key=lambda i: (rangee[i], xs[i]))
    return [pins[i] for i in ordre]


def _recaler_bases(pins):
    """Les bases sont sur une grille régulière (rangées droites, pas constant).
    Sur une aiguille très pliée, le modèle peut poser la base sur la partie pliée
    (loin de sa vraie place) : l'aiguille paraît alors droite. On remet une telle
    base à sa place attendue dans la rangée. `pins` doit être trié (_trier)."""
    if len(pins) < 4:
        return pins
    B = np.array([p[0] for p in pins], float)
    d = np.sqrt(((B[:, None] - B[None]) ** 2).sum(-1)); np.fill_diagonal(d, np.inf)
    pas = float(np.median(d.min(1)))
    tol = 0.12 * pas
    # rangées : on coupe là où l'écart vertical entre bases triées dépasse 0,6 pas
    ordre = np.argsort(B[:, 1])
    rangee = np.empty(len(B), int)
    rangee[ordre] = np.r_[0, np.cumsum(np.diff(B[ordre, 1]) > 0.6 * pas)]
    out = list(pins)
    for r in np.unique(rangee):
        idx = np.where(rangee == r)[0]
        if len(idx) < 4:
            continue
        idx = idx[np.argsort(B[idx, 0])]
        x, y = B[idx, 0], B[idx, 1]
        bon = np.ones(len(idx), bool)
        for _ in range(3):  # droite y = a + b*x ajustée sans les bases suspectes
            a = np.polyfit(x[bon], y[bon], 1)
            e = np.abs(y - np.polyval(a, x))
            bon = e <= max(3 * np.median(e), 0.04 * pas)
        for j in np.where(e > tol)[0]:
            g = [k for k in (j - 1, j + 1) if 0 <= k < len(idx) and bon[k]]
            if len(g) == 2:
                nx = (x[g[0]] + x[g[1]]) / 2
            elif g:
                nx = x[g[0]] + (pas if g[0] < j else -pas)
            else:
                continue
            out[idx[j]] = ((float(nx), float(np.polyval(a, nx))), pins[idx[j]][1])
    return out


def hors_limite(angle_deg, seuil_deg):
    """NOK dès que l'angle affiché (au dixième de degré) atteint la limite : 2,2 pour 2,2 = NOK."""
    return round(abs(angle_deg), 1) >= seuil_deg


def mesurer_face(pins, seuil_deg, pas_mm, longueur_mm, nb_attendu=0, compenser=True):
    """Vue de face (caméra dans l'axe des aiguilles).

    Aiguille droite : la pointe est au-dessus de la base. Inclinée de a degrés :
    la pointe s'écarte de la base de L*sin(a). La part de décalage commune à tout
    le connecteur (caméra pas parfaitement dans l'axe) est retirée par un
    ajustement linéaire d = c0 + c1*x + c2*y ; on garde l'écart propre à chaque aiguille.
    """
    pins = _recaler_bases(_trier(pins))
    res = Resultat(nb_attendu=nb_attendu, seuil_deg=seuil_deg)
    if not pins:
        return res
    B = np.array([p[0] for p in pins], float)
    P = np.array([p[1] for p in pins], float)
    D = P - B
    if len(pins) > 1:
        d = np.sqrt(((B[:, None] - B[None]) ** 2).sum(-1)); np.fill_diagonal(d, np.inf)
        res.px_par_mm = float(np.median(d.min(1))) / pas_mm
    else:
        res.px_par_mm = 1.0
    if compenser and len(pins) >= 4:
        A = np.c_[np.ones(len(B)), B]
        garder = np.ones(len(B), bool)
        for _ in range(2):  # 2 passes : les aiguilles très pliées ne faussent pas l'ajustement
            coef, *_ = np.linalg.lstsq(A[garder], D[garder], rcond=None)
            n = np.linalg.norm(D - A @ coef, axis=1)
            garder = n <= max(3 * np.median(n), 0.05 * res.px_par_mm)
        resid = D - A @ coef
    else:
        resid = D - np.median(D, 0)
    for (b, p), r in zip(pins, resid):
        dep = float(np.linalg.norm(r)) / res.px_par_mm
        ang = math.degrees(math.asin(min(dep / longueur_mm, 1.0)))
        res.aiguilles.append(Aiguille(tuple(b), tuple(p), ang, dep, hors_limite(ang, seuil_deg),
                                      ecart=(float(r[0]), float(r[1]))))
    return res


def mesurer_profil(pins, seuil_deg, nb_attendu=0, ref_angle=None):
    """Vue de profil : angle direct base -> pointe, comparé à l'angle médian
    du connecteur (ou à ref_angle si le montage est calibré)."""
    pins = _trier(pins)
    res = Resultat(nb_attendu=nb_attendu, seuil_deg=seuil_deg)
    if not pins:
        return res
    angles = [math.degrees(math.atan2(p[0] - b[0], b[1] - p[1])) for b, p in pins]
    ref = float(np.median(angles)) if ref_angle is None else ref_angle
    for (b, p), a in zip(pins, angles):
        e = a - ref
        res.aiguilles.append(Aiguille(tuple(b), tuple(p), e, 0.0, hors_limite(e, seuil_deg)))
    return res


def _seuils_par_aiguille(res, seuils):
    """Seuil propre à certaines aiguilles : {numéro: {sens: degrés}} avec
    sens = droite, gauche, haut ou bas, ou {numéro: degrés} pour tous les sens. Seulement si toutes les
    aiguilles attendues sont vues : sinon les numéros sont décalés et le seuil général reste."""
    complet = not res.nb_attendu or len(res.aiguilles) == res.nb_attendu
    seuils = {int(k): v for k, v in (seuils or {}).items()} if complet else {}
    for i, a in enumerate(res.aiguilles, 1):
        s = seuils.get(i, res.seuil_deg)
        a.seuil_deg = float(s.get(a.sens, res.seuil_deg) if isinstance(s, dict) else s)
        a.nok = hors_limite(a.angle_deg, a.seuil_deg)
    return res


def mesurer(pins, params):
    if params.get("vue", "face") == "profil":
        res = mesurer_profil(pins, params["seuil_deg"], params.get("nb_aiguilles", 0))
    else:
        res = mesurer_face(pins, params["seuil_deg"], params["pas_mm"], params["longueur_mm"],
                           params.get("nb_aiguilles", 0))
    return _seuils_par_aiguille(res, params.get("seuils_aiguilles"))

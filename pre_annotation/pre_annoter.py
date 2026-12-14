"""Pré-annotation automatique des aiguilles (sans IA) pour CVAT.

Pour chaque photo : on repère les 16 logements sombres (2 rangées de 8) par
corrélation avec un modèle de logement, puis pour chaque aiguille :
  - base   = haut du logement, au centre de la tige sombre ;
  - pointe = centre de la tête dorée trouvée au-dessus.
Si la tête dorée n'est pas trouvée, la pointe est mise droit au-dessus de la base
(à corriger à la main dans CVAT).

Usage :
  python pre_annotation\\pre_annoter.py            -> pre_annotation\\points.json + apercus\\
Les photos d'origine ne sont jamais modifiées.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

RACINE = Path(__file__).resolve().parents[1]
PHOTOS = RACINE / "dataset" / "Photos_300"
SORTIE = Path(__file__).resolve().parent

SEUIL_SOMBRE = 95
LONGUEUR_DEFAUT = 28  # px, distance base -> pointe d'une aiguille droite
DECALAGE_BASE = 16    # px, base au-dessus du haut du logement
TAILLE_TETE = 30      # px, hauteur de la tête dorée


def modele_logement():
    """Partie large d'un logement, prise sur bon_001 (rangée du haut)."""
    g = gris(cv2.imread(str(PHOTOS / "Bon" / "bon_001.jpg")))
    return g[430:510, 527:637]  # haut du logement en y=438 -> décalage 8


DECALAGE_HAUT = 8


def gris(im):
    return cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 0)


def trouver_logements(g, modele, n=16):
    res = cv2.matchTemplate(g, modele, cv2.TM_CCOEFF_NORMED)
    th, tw = modele.shape
    pics = []
    r = res.copy()
    for _ in range(n + 6):
        _, val, _, (x, y) = cv2.minMaxLoc(r)
        if val < 0.35:
            break
        pics.append((x, y, val))
        cv2.rectangle(r, (x - tw * 3 // 4, y - th * 3 // 4), (x + tw * 3 // 4, y + th * 3 // 4), -1, -1)
    # regrouper les pics en rangées (lignes presque horizontales, légère pente)
    groupes = []
    for p in sorted(pics, key=lambda p: -p[2]):
        yp = p[1] - PENTE * p[0]
        for gr in groupes:
            if abs(gr["y"] - yp) < 25:
                gr["pics"].append(p)
                break
        else:
            groupes.append({"y": yp, "pics": [p]})
    groupes = sorted(groupes, key=lambda gr: -sum(p[2] for p in gr["pics"]))[:2]
    if len(groupes) < 2:
        return None
    rangees = []
    for gr in sorted(groupes, key=lambda gr: gr["y"]):
        rg = completer_rangee(gr["pics"])
        if rg is None:
            return None
        rangees.append([(x, y + DECALAGE_HAUT, tw) for x, y in rg])
    return rangees


PENTE = 0.04   # la rangée descend un peu vers la droite
PAS = 105      # px entre deux logements voisins


def completer_rangee(pics):
    """8 positions régulières à partir des pics trouvés (bouche les trous)."""
    pics = sorted(pics, key=lambda p: -p[2])
    if len(pics) < 5:
        return None
    ref = pics[0]
    par_indice = {}
    for x, y, s in pics:
        i = round((x - ref[0]) / PAS)
        if abs((x - ref[0]) - i * PAS) < 25 and i not in par_indice:
            par_indice[i] = (x, y)
    ind = sorted(par_indice)
    # garder la fenêtre de 8 indices consécutifs qui contient le plus de pics
    debut = max(range(min(ind), max(ind) - 6), key=lambda d: sum(d <= i < d + 8 for i in ind),
                default=min(ind))
    garde = {i: par_indice[i] for i in ind if debut <= i < debut + 8}
    if len(garde) < 5:
        return None
    ii = np.array(list(garde))
    xs = np.array([v[0] for v in garde.values()], float)
    ys = np.array([v[1] for v in garde.values()], float)
    ax, bx = np.polyfit(ii, xs, 1)
    ay, by = np.polyfit(ii, ys, 1)
    out = []
    for i in range(debut, debut + 8):
        fx, fy = ax * i + bx, ay * i + by
        if i in garde and abs(garde[i][0] - fx) < 8 and abs(garde[i][1] - fy) < 8:
            out.append(garde[i])
        else:
            out.append((int(round(ax * i + bx)), int(round(ay * i + by))))
    return out


def masque_aiguille(im, g):
    """Pixels qui ne sont pas le boîtier blanc : métal doré (saturé) ou sombre."""
    s = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[:, :, 1]
    m = ((s > 45) | (g < SEUIL_SOMBRE)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def mesurer_aiguille(im, g, orr, x, haut, w, plafond=0):
    """Retourne (base, pointe, pointe_trouvee)."""
    x0, x1 = x + 18, x + w - 18
    # haut du logement : première ligne presque entièrement sombre
    for y in range(haut - 20, haut + 21):
        if (g[y, x0:x1] < SEUIL_SOMBRE).mean() > 0.8:
            haut = y
            break
    # base : centre de la tige sombre juste au-dessus du logement
    bande = g[haut - 14:haut - 3, x0:x1] < SEUIL_SOMBRE
    cols = np.where(bande.sum(axis=0) >= 4)[0]
    if len(cols) >= 8:
        bx = x0 + (cols.min() + cols.max()) / 2
    else:
        bx = x + w / 2
    # base : sur la tige, un peu au-dessus du logement (convention validée)
    # x pris au centre du logement (plus stable que la tige, parfois cachée)
    base = (float(x + w / 2), float(haut - DECALAGE_BASE))

    # pointe : extrémité de la silhouette de l'aiguille reliée à la tige
    fy0, fy1 = max(plafond, haut - 130), haut - 2
    fx0, fx1 = int(bx - 70), int(bx + 70)
    zone = orr[fy0:fy1, fx0:fx1].copy()
    k, lab, st, cen = cv2.connectedComponentsWithStats(zone)
    # composante qui touche le bas de la fenêtre près de la tige
    bas = lab[-6:, 70 - 15:70 + 15]
    ids = [i for i in np.unique(bas) if i != 0]
    if not ids:
        return base, (base[0], base[1] - LONGUEUR_DEFAUT), False
    i = max(ids, key=lambda i: st[i, 4])
    ys, xs = np.nonzero(lab == i)
    xs = xs + fx0
    ys = ys + fy0
    haut_seul = ys < haut - 8  # seulement la partie au-dessus du logement
    xs, ys = xs[haut_seul], ys[haut_seul]
    if len(xs) == 0:
        return base, (base[0], base[1] - LONGUEUR_DEFAUT), False
    d = np.hypot(xs - bx, ys - haut)
    if d.max() < 15 or st[i, 4] > 9000:
        return base, (base[0], base[1] - LONGUEUR_DEFAUT), False
    # pointe : centre de la tête dorée (le cube au bout de l'aiguille)
    tete = d >= d.max() - TAILLE_TETE
    tx, ty = xs[tete], ys[tete]
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[ty, tx, 0], hsv[ty, tx, 1], hsv[ty, tx, 2]
    dore = (h >= 6) & (h <= 32) & (s > 60) & (v > 90)
    if dore.sum() >= 20:
        tx, ty = tx[dore], ty[dore]
    pointe = (float(tx.mean()), float(ty.mean()))
    pointe = centrer_tete(im, pointe)
    return base, pointe, True


_MODELE_TETE = None


def modele_tete():
    """Face dorée d'une aiguille droite bien de face (bon_001, aiguille n°4)."""
    global _MODELE_TETE
    if _MODELE_TETE is None:
        g = gris(cv2.imread(str(PHOTOS / "Bon" / "bon_001.jpg")))
        cx, cy = 585, 405  # centre de la face dorée, placé à la main
        _MODELE_TETE = g[cy - 17:cy + 17, cx - 21:cx + 21]
    return _MODELE_TETE


def centrer_tete(im, pointe, r=22):
    """Recale la pointe au centre de la face dorée par comparaison avec un modèle."""
    mod = modele_tete()
    th, tw = mod.shape
    g = gris(im)
    px, py = int(round(pointe[0])), int(round(pointe[1]))
    x0, y0 = px - r - tw // 2, py - r - th // 2
    if x0 < 0 or y0 < 0:
        return pointe
    zone = g[y0:y0 + 2 * r + th, x0:x0 + 2 * r + tw]
    res = cv2.matchTemplate(zone, mod, cv2.TM_CCOEFF_NORMED)
    _, val, _, (mx, my) = cv2.minMaxLoc(res)
    if val < SEUIL_TETE:
        return pointe
    return (float(x0 + mx + tw / 2), float(y0 + my + th / 2))


SEUIL_TETE = 0.5


def analyser(chemin, modele):
    im = cv2.imread(str(chemin))
    g = gris(im)
    logements = trouver_logements(g, modele)
    if logements is None:
        return None
    orr = masque_aiguille(im, g)
    out = []
    for r, rg in enumerate(logements):
        for j, (x, haut, w) in enumerate(rg):
            # rangée du bas : ne pas remonter jusque dans les logements du haut
            plafond = logements[0][j][1] + 66 if r == 1 else 0
            b, p, ok = mesurer_aiguille(im, g, orr, x, haut, w, plafond)
            out.append({"base": b, "pointe": p, "pointe_trouvee": ok})
    return out


def dessiner(chemin, aiguilles, dest):
    im = cv2.imread(str(chemin))
    for a in aiguilles:
        b = tuple(int(round(v)) for v in a["base"])
        p = tuple(int(round(v)) for v in a["pointe"])
        coul = (0, 255, 0) if a["pointe_trouvee"] else (0, 0, 255)
        cv2.line(im, b, p, coul, 2)
        cv2.circle(im, b, 4, (255, 0, 0), -1)
        cv2.circle(im, p, 4, (0, 255, 255), -1)
    cv2.imwrite(str(dest), im)


def corriger_perspective(resultats):
    """Vue un peu en biais : la tête des aiguilles du bord paraît décalée vers
    l'extérieur même quand l'aiguille est droite. Pour chaque position (0..15),
    on mesure ce décalage habituel (médiane sur toutes les photos) et on place
    la base à la verticale de là où serait la pointe d'une aiguille droite.
    Une aiguille droite a donc sa base juste sous la pointe ; une aiguille
    tordue garde son inclinaison réelle."""
    for k in range(16):
        dx = [a[k]["pointe"][0] - a[k]["base"][0] for a in resultats.values()
              if a[k]["pointe_trouvee"]]
        med = float(np.median(dx))
        for a in resultats.values():
            bx, by = a[k]["base"]
            a[k]["base_tige"] = [bx, by]
            a[k]["base"] = (bx + med, by)


def main():
    modele = modele_logement()
    apercus = SORTIE / "apercus"
    apercus.mkdir(exist_ok=True)
    resultats, echecs = {}, []
    for chemin in sorted(PHOTOS.rglob("*.jpg")):
        rel = chemin.relative_to(PHOTOS).as_posix()
        a = analyser(chemin, modele)
        if a is None:
            echecs.append(rel)
            continue
        resultats[rel] = a
    corriger_perspective(resultats)
    for rel, a in resultats.items():
        dessiner(PHOTOS / rel, a, apercus / rel.replace("/", "__"))
    (SORTIE / "points.json").write_text(json.dumps(resultats, indent=1), encoding="utf-8")
    manq = sum(1 for v in resultats.values() for a in v if not a["pointe_trouvee"])
    print(f"{len(resultats)} images analysées, {len(echecs)} échecs, {manq} pointes non trouvées")
    for e in echecs:
        print("  échec :", e)


if __name__ == "__main__":
    sys.exit(main())

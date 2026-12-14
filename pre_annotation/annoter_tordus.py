"""Points des images « tordu » au format voulu par l'utilisateur (2026-12-14).

- pointe = centre de la face dorée (points automatiques + petit recalage appris sur bon_016) ;
- aiguille droite : base 14 px juste sous la pointe (comme dans Bon) ;
- aiguille tordue : base à la racine de la tige, là où serait la base d'une aiguille droite,
  pour que le trait montre la vraie inclinaison.
Usage : annoter_tordus.py [dossier]  (défaut : tordu) -> pre_annotation\\<dossier>_points.json
"""
import json
import sys
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
DPX, DPY = -2.1, 3.9                 # recalage de la pointe (corrections faites à la main)
DY = [14.6] * 8 + [14.05] * 8        # base sous la pointe, par rangée
SEUIL = 10                           # px d'écart pour dire « tordue »

DOSSIER = sys.argv[1] if len(sys.argv) > 1 else "tordu"
P = json.load(open(ICI / "points.json", encoding="utf-8"))
bon = [v for k, v in P.items() if k.startswith("Bon/")]
# position verticale habituelle de la pointe par rapport à la base automatique
m = [float(np.median([a[k]["pointe"][1] - a[k]["base"][1] for a in bon])) for k in range(16)]

out, nb = {}, 0
for n, v in P.items():
    if not n.startswith(DOSSIER + "/"):
        continue
    att = np.array([[a["base"][0], a["base"][1] + m[k]] for k, a in enumerate(v)])
    vu = np.array([a["pointe"] for a in v])
    ecart = vu - att
    ecart -= np.median(ecart, axis=0)   # retire le décalage commun de la photo
    pins = []
    for k, a in enumerate(v):
        px, py = a["pointe"][0] + DPX, a["pointe"][1] + DPY
        tordue = bool(np.hypot(*ecart[k]) > SEUIL)
        if tordue:
            rx, ry = att[k] + np.median(vu - att, axis=0) + (DPX, DPY)
            b = [rx, ry + DY[k]]
            nb += 1
        else:
            b = [px, py + DY[k]]
        pins.append({"base": [round(b[0], 2), round(b[1], 2)],
                     "pointe": [round(px, 2), round(py, 2)], "tordue": tordue})
    out[n] = pins
json.dump(out, open(ICI / f"{DOSSIER}_points.json", "w"), indent=1)
print(len(out), "images,", nb, "aiguilles vues tordues")

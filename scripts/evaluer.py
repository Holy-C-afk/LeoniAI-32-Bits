"""Vérifie le poste sur un dossier d'images dont on connaît le verdict.

Rangez les images dans  DOSSIER/OK/  et  DOSSIER/NOK/  puis :
  python scripts/evaluer.py DOSSIER --reference REF
Affiche les bons/mauvais verdicts (faux rejets, défauts ratés).
"""
import argparse
from pathlib import Path
import _chemin  # noqa: F401
import cv2
from aiguilles.config import References, charger_yaml
from aiguilles.station import controler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dossier")
    ap.add_argument("--reference", default="defaut")
    a = ap.parse_args()
    cfg, refs = charger_yaml("station.yaml"), References()
    stats = {"OK": [0, 0], "NOK": [0, 0]}
    for verite in ("OK", "NOK"):
        for f in sorted((Path(a.dossier) / verite).glob("*.*")):
            img = cv2.imread(str(f))
            if img is None:
                continue
            res, _ = controler(img, a.reference, refs, cfg["detection"])
            predit = "OK" if res.ok else "NOK"
            stats[verite][predit == verite] += 1
            if predit != verite:
                print(f"ERREUR {f.name} : attendu {verite}, obtenu {predit} ({res.motif})")
    print(f"OK  bien classés : {stats['OK'][1]}  /  faux rejets : {stats['OK'][0]}")
    print(f"NOK bien classés : {stats['NOK'][1]}  /  défauts ratés : {stats['NOK'][0]}  <- doit être 0")


if __name__ == "__main__":
    main()

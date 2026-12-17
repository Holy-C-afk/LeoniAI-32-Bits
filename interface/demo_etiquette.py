"""Imprime UNE étiquette de démonstration, sans scan ni contrôle (marquée « DEMO »).

    python -m interface.demo_etiquette            imprime sur l'imprimante réglée dans station.yaml
    python -m interface.demo_etiquette --apercu   écrit seulement l'image, n'imprime rien
"""
import argparse
import sys
from datetime import datetime

from PyQt5.QtWidgets import QApplication

from aiguilles.config import RACINE, charger_yaml
from interface import etiquette as etiq


def main():
    ap = argparse.ArgumentParser(description="Étiquette de démonstration")
    ap.add_argument("--apercu", action="store_true", help="n'imprime pas, écrit l'image de l'étiquette")
    a = ap.parse_args()
    app = QApplication(sys.argv[:1])                      # nécessaire pour dessiner le texte
    cfg = charger_yaml("station.yaml").get("etiquette") or {}
    largeur, hauteur = float(cfg.get("largeur_mm", 45)), float(cfg.get("hauteur_mm", 75))
    compteur = datetime.now().strftime("%y%m%d%H%M%S")
    fx = dict(reference="293891156R", compteur=compteur, n=6, verdicts={i: True for i in range(1, 7)},
              matricule="2313", equipe="B")
    d = etiq.donnees_faisceau(fx, "OK", suffixe=str(cfg.get("suffixe", "")),
                              prefixe=str(cfg.get("prefixe_code", "CA")))
    d["demo"] = True
    img = etiq.dessiner(d, largeur, hauteur, str(cfg.get("code", "datamatrix")), cfg)
    if a.apercu:
        sortie = RACINE / "captures_interface" / "demo" / "apercu_etiquette_demo.png"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(sortie))
        print("Aperçu :", sortie)
        return 0
    try:
        cible = etiq.imprimer(img, largeur, hauteur, str(cfg.get("imprimante") or "").strip())
    except Exception as e:
        print("Impression impossible :", e)
        return 1
    print("Étiquette de démonstration envoyée à", cible)
    return 0


if __name__ == "__main__":
    sys.exit(main())

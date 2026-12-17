"""Imprime le QR d'un superviseur sur l'imprimante d'étiquettes du poste (TSC).

    python imprimer_qr_superviseur.py [dossier de l'application] [--apercu image.png]

Rien à taper : le QR est créé la première fois, puis réimprimé à l'identique.
--apercu : écrit l'image de l'étiquette au lieu d'imprimer (essai).
"""
import argparse
import sys
from pathlib import Path

PHRASE = "QR superviseur : correction OK / NOK"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("application", nargs="?", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--apercu", help="image PNG à écrire au lieu d'imprimer")
    a = ap.parse_args()
    sys.path.insert(0, a.application)
    try:
        from aiguilles import superviseurs
        from aiguilles.config import charger_yaml, chemin
        from interface import etiquette as etiq
    except ImportError as e:
        print(f"Application introuvable ou pas à jour dans {a.application} ({e}).\n"
              "Copiez d'abord la mise à jour (MISE_A_JOUR).")
        return 1
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QColor, QFont, QImage, QPainter
    from PyQt5.QtWidgets import QApplication

    # un seul code pour les superviseurs, sans nom à taper ; réimprimer redonne le même QR
    fichier = chemin("config/superviseurs.yaml")
    connus = superviseurs.charger(fichier)
    code = next(iter(connus), None) or superviseurs.ajouter("Superviseur", fichier)

    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841  (polices, impression)
    cfg = charger_yaml("station.yaml").get("etiquette") or {}
    larg, haut = float(cfg.get("largeur_mm", 45)), float(cfg.get("hauteur_mm", 75))
    mm = etiq.DPI / 25.4
    img = QImage(int(larg * mm), int(haut * mm), QImage.Format_RGB32)
    img.fill(QColor("white"))
    m = etiq.code_image(code, "qr")
    qr = QImage(m.tobytes(), m.shape[1], m.shape[0], m.shape[1], QImage.Format_Grayscale8)
    cote = min(img.width() * 0.86, img.height() * 0.6)
    haut_qr = 5 * mm                                      # petite marge en haut
    p = QPainter(img)
    p.drawImage(QRectF((img.width() - cote) / 2, haut_qr, cote, cote), qr)
    p.setPen(QColor("black"))
    f = QFont("Segoe UI"); f.setPixelSize(int(3.8 * mm)); f.setBold(True); p.setFont(f)
    p.drawText(QRectF(2 * mm, haut_qr + cote + 3 * mm, img.width() - 4 * mm, 18 * mm),
               Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, PHRASE)
    p.end()

    if a.apercu:
        img.save(a.apercu)
        print(f"Aperçu écrit : {a.apercu} (rien n'est imprimé)")
        return 0
    try:
        cible = etiq.imprimer(img, larg, haut, str(cfg.get("imprimante") or ""))
    except Exception as e:
        print(f"Impression impossible : {e}")
        return 1
    print(f"QR superviseur envoyé à l'imprimante « {cible} ».")
    return 0


if __name__ == "__main__":
    sys.exit(main())

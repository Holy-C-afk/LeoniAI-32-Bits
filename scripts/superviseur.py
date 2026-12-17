"""Ajoute un superviseur et crée l'image de son QR (à imprimer sur une imprimante normale).

    python scripts\\superviseur.py "Nom du superviseur"     (sans nom : il est demandé)
"""
import os
import sys

import _chemin  # noqa: F401  (ajoute la racine au sys.path)

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QImage, QPainter
from PyQt5.QtWidgets import QApplication

from aiguilles import superviseurs
from aiguilles.config import chemin
from interface.etiquette import code_image


def image_qr(code, nom):
    a = code_image(code, "qr")
    qr = QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1], QImage.Format_Grayscale8)
    img = QImage(600, 720, QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.drawImage(QRectF(60, 40, 480, 480), qr)
    p.setPen(QColor("black"))
    for y, taille, texte in ((540, 40, "SUPERVISEUR"), (610, 34, nom)):
        f = QFont("Segoe UI"); f.setPixelSize(taille); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(0, y, 600, 60), Qt.AlignCenter, texte)
    p.end()
    return img


def main():
    nom = " ".join(sys.argv[1:]).strip() or input("Nom du superviseur : ").strip()
    if not nom:
        print("Aucun nom : rien n'est changé.")
        return 1
    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841  (polices)
    code = superviseurs.ajouter(nom, chemin("config/superviseurs.yaml"))
    dossier = chemin("superviseurs")
    dossier.mkdir(exist_ok=True)
    f = dossier / f"QR_{''.join(c for c in nom if c.isalnum() or c in ' -_') or 'superviseur'}.png"
    image_qr(code, nom).save(str(f))
    print(f"QR créé : {f}\nImprimez-le et remettez-le à {nom} uniquement.")
    if os.name == "nt" and not os.environ.get("SANS_OUVRIR"):
        os.startfile(f)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Étiquette du faisceau : dessin (code-barres + texte) et impression.

Le dessin est un QImage à 300 points par pouce, imprimable sur n'importe quelle imprimante
installée dans Windows (imprimante d'étiquettes comprise, avec son pilote).
Réglages dans config\\station.yaml, section « etiquette ».
"""
from datetime import datetime

import numpy as np
from PyQt5.QtCore import QRectF, QSizeF, Qt
from PyQt5.QtGui import QColor, QFont, QImage, QPageSize, QPainter, QPen
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo

DPI = 300
FORMATS = {"datamatrix": "DataMatrix", "qr": "QRCode", "code128": "Code128"}


def code_image(texte, type_code="datamatrix"):
    """Code-barres -> tableau numpy en niveaux de gris (0 = noir), avec 1 module de marge blanche."""
    import zxingcpp
    fmt = getattr(zxingcpp.BarcodeFormat, FORMATS.get(str(type_code).lower(), "DataMatrix"))
    a = np.array(zxingcpp.write_barcode(fmt, texte, 0, 0, 0), dtype=np.uint8)
    if a.ndim == 3:
        a = a[:, :, 0]
    if str(type_code).lower() == "code128":     # code linéaire : on étire la ligne en barres hautes
        a = np.repeat(a[:1], max(1, a.shape[1] // 4), axis=0)
    return a


def donnees_faisceau(fx, verdict, nom_poste=""):
    """Contenu de l'étiquette d'un faisceau (fx = dict du faisceau terminé)."""
    v = fx["verdicts"]
    nb_ok = sum(1 for x in v.values() if x)
    return dict(
        code=fx.get("etiquette") or (fx["reference"] + (("T" + fx["compteur"]) if fx.get("compteur") else "")),
        reference=fx["reference"], compteur=fx.get("compteur", ""), verdict=verdict,
        connecteurs=f"{nb_ok}/{fx['n']} connecteurs OK", date=datetime.now().strftime("%d/%m/%Y  %H:%M"),
        poste=nom_poste)


def dessiner(d, largeur_mm=60.0, hauteur_mm=40.0, type_code="datamatrix"):
    """Image de l'étiquette (QImage, 300 dpi). d = donnees_faisceau()."""
    mm = DPI / 25.4
    W, H = int(largeur_mm * mm), int(hauteur_mm * mm)
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.TextAntialiasing)
    e = max(0.6, min(1.5, hauteur_mm / 40, largeur_mm / 60))      # échelle des textes selon la taille
    marge = 2.0 * mm
    haut_verdict = 6.0 * e * mm
    # --- code-barres en haut, centré, le plus grand possible sans dépasser 33 % de la hauteur
    a = code_image(d["code"], type_code)
    h_px, w_px = a.shape
    k = max(1, int(min((W - 2 * marge) / w_px, (H * 0.31) / h_px)))
    q = QImage(a.data, w_px, h_px, w_px, QImage.Format_Grayscale8)
    p.drawImage(QRectF((W - w_px * k) / 2, marge, w_px * k, h_px * k), q)
    y = marge + h_px * k + 0.6 * mm
    # --- texte : référence, compteur, verdict, date
    def ligne(texte, px_mm, gras, couleur="#000000", haut_mm=None):
        nonlocal y
        f = QFont("Arial"); f.setPixelSize(int(px_mm * mm)); f.setBold(gras)
        while QFontMetricsWidth(f, texte) > W - 2 * marge and f.pixelSize() > 8:
            f.setPixelSize(f.pixelSize() - 1)
        p.setFont(f); p.setPen(QColor(couleur))
        hl = haut_mm * mm if haut_mm else p.fontMetrics().height()
        p.drawText(QRectF(marge, y, W - 2 * marge, hl), Qt.AlignHCenter | Qt.AlignVCenter, texte)
        y += hl
    ligne(d["reference"], 4.4 * e, True)
    if d["compteur"]:
        ligne("N° " + d["compteur"], 3.0 * e, False)
    ligne(d["date"], 2.5 * e, False, "#333333")
    # --- verdict : bandeau en bas (plein noir si NOK)
    ok = d["verdict"] == "OK"
    r = QRectF(marge, H - marge - haut_verdict, W - 2 * marge, haut_verdict)
    p.setPen(QPen(QColor("black"), 0.35 * mm))
    p.setBrush(QColor("white") if ok else QColor("black"))
    p.drawRoundedRect(r, 1.2 * mm, 1.2 * mm)
    f = QFont("Arial"); f.setPixelSize(int(r.height() * 0.62)); f.setBold(True)
    p.setFont(f); p.setPen(QColor("black") if ok else QColor("white"))
    p.drawText(r, Qt.AlignCenter, f"FAISCEAU {d['verdict']}")
    p.end()
    return img


def QFontMetricsWidth(f, texte):
    from PyQt5.QtGui import QFontMetrics
    return QFontMetrics(f).horizontalAdvance(texte)


def imprimantes():
    return QPrinterInfo.availablePrinterNames()


def imprimer(img, largeur_mm=60.0, hauteur_mm=40.0, imprimante="", fichier_pdf=""):
    """Imprime l'étiquette. imprimante vide = imprimante par défaut de Windows.
    fichier_pdf : écrit un PDF au lieu d'imprimer (essai sans imprimante). Renvoie un message."""
    pr = QPrinter(QPrinter.HighResolution)
    if fichier_pdf:
        pr.setOutputFormat(QPrinter.PdfFormat); pr.setOutputFileName(str(fichier_pdf))
    elif imprimante:
        if imprimante not in imprimantes():
            raise RuntimeError(f"Imprimante « {imprimante} » introuvable. Disponibles : "
                               + (", ".join(imprimantes()) or "aucune"))
        pr.setPrinterName(imprimante)
    elif not QPrinterInfo.defaultPrinterName():
        raise RuntimeError("Aucune imprimante installée dans Windows.")
    pr.setPageSize(QPageSize(QSizeF(largeur_mm, hauteur_mm), QPageSize.Millimeter))
    pr.setPageMargins(0, 0, 0, 0, QPrinter.Millimeter)
    pr.setFullPage(True)
    p = QPainter()
    if not p.begin(pr):
        raise RuntimeError("Impossible d'ouvrir l'imprimante.")
    cible = p.viewport()
    p.drawImage(cible, img)
    p.end()
    return fichier_pdf or (imprimante or QPrinterInfo.defaultPrinterName())

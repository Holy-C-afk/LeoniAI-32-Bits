"""Étiquette du faisceau : dessin (code-barres + texte) et impression.

Le dessin est un QImage à 300 points par pouce, imprimable sur n'importe quelle imprimante
installée dans Windows (imprimante d'étiquettes comprise, avec son pilote).
Réglages dans config\\station.yaml, section « etiquette ».
"""
import re
from datetime import datetime

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, QSizeF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QImage, QPageSize, QPainter, QPen, QPolygonF
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo

from aiguilles.config import RACINE

DPI = 300
FORMATS = {"datamatrix": "DataMatrix", "qr": "QRCode", "code128": "Code128"}


def code_image(texte, type_code="datamatrix"):
    """Code-barres -> tableau numpy en niveaux de gris (0 = noir), avec 1 module de marge blanche."""
    import zxingcpp
    fmt = getattr(zxingcpp.BarcodeFormat, FORMATS.get(str(type_code).lower(), "DataMatrix"))
    if fmt == zxingcpp.BarcodeFormat.DataMatrix:      # carré, comme l'étiquette de l'usine
        b = zxingcpp.create_barcode(texte, fmt, force_square=True)
        a = np.array(zxingcpp.write_barcode_to_image(b, 1, False, False), dtype=np.uint8)
    else:
        a = np.array(zxingcpp.write_barcode(fmt, texte, 0, 0, 0), dtype=np.uint8)
    if a.ndim == 3:
        a = a[:, :, 0]
    if str(type_code).lower() == "code128":     # code linéaire : on étire la ligne en barres hautes
        a = np.repeat(a[:1], max(1, a.shape[1] // 4), axis=0)
    return a


def donnees_faisceau(fx, verdict, nom_poste="", suffixe="", prefixe="CA"):
    """Contenu de l'étiquette d'un faisceau (fx = dict du faisceau terminé)."""
    v = fx["verdicts"]
    nb_ok = sum(1 for x in v.values() if x)
    cpt = fx.get("compteur", "")
    brut = fx.get("etiquette", "")
    if re.fullmatch(r"\d{12}", cpt):       # étiquette Leoni : on la reconstruit, même si le champ a été reformaté
        brut = fx["reference"] + "T" + cpt
    return dict(
        # « CA » + code de l'étiquette d'origine (suffixe facultatif, vide par défaut)
        code=prefixe + re.sub(r"^CA-", "", brut or fx["reference"] + cpt, flags=re.I) + suffixe,
        reference=fx["reference"], compteur=fx.get("compteur", ""), verdict=verdict,
        matricule=fx.get("matricule", ""), equipe=fx.get("equipe", ""),
        connecteurs=f"{nb_ok}/{fx['n']} connecteurs OK", date=datetime.now().strftime("%d/%m/%Y  %H:%M"),
        poste=nom_poste)


def date_du_compteur(compteur):
    """Compteur AAMMJJhhmmss -> date et heure du faisceau ; sinon maintenant."""
    try:
        return datetime.strptime(compteur, "%y%m%d%H%M%S")
    except (ValueError, TypeError):
        return datetime.now()


def dessiner(d, largeur_mm=45.0, hauteur_mm=75.0, type_code="datamatrix", cfg=None):
    """Image de l'étiquette (QImage, 300 dpi), disposée comme l'étiquette de l'usine :
    code en haut, son texte, date, site, REF, OP (matricule), EQ (équipe), logo et module.
    Les positions sont données pour 45 x 75 mm, puis mises à l'échelle. cfg = section « etiquette »."""
    cfg = cfg or {}
    mm = DPI / 25.4
    W, H = int(largeur_mm * mm), int(hauteur_mm * mm)
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("white"))
    haut = float(cfg.get("marge_haut_mm", 4))                 # marge blanche ajoutée en haut
    utile = max(1.0, hauteur_mm - haut)
    k = min(largeur_mm / 45.0, utile / 75.0) * mm             # pixels par « mm du modèle »
    ky = max(k, min(utile / 75.0 * mm, k * 1.3))          # étiquette plus haute : on espace les lignes
    x0, y0 = (W - 45 * k) / 2, haut * mm + (utile * mm - 75 * ky) / 2
    p = QPainter(img)
    p.setRenderHint(QPainter.TextAntialiasing)

    # --- code, centré en haut (20 mm de côté au plus)
    a = code_image(d["code"], type_code)
    h_px, w_px = a.shape
    m = max(1, int(min(34 * k / w_px, 21 * k / h_px)))
    q = QImage(a.data, w_px, h_px, w_px, QImage.Format_Grayscale8)
    p.drawImage(QRectF((W - w_px * m) / 2, y0 + 3 * ky + (21 * ky - h_px * m) / 2, w_px * m, h_px * m), q)

    def texte(txt, x, y, haut, gras=False, largeur=None, centre=False):
        """Ligne de texte (positions en mm du modèle), réduite si elle dépasse."""
        place = (largeur or (45 - x - 1.5)) * k
        f = QFont("Arial"); f.setPixelSize(int(haut * k)); f.setBold(gras)
        while QFontMetrics(f).horizontalAdvance(txt) > place and f.pixelSize() > 8:
            f.setPixelSize(f.pixelSize() - 1)
        p.setFont(f); p.setPen(QColor("black"))
        p.drawText(QRectF(x0 + x * k, y0 + y * ky, place, haut * 1.4 * k),
                   (Qt.AlignHCenter if centre else Qt.AlignLeft) | Qt.AlignVCenter, txt)

    quand = date_du_compteur(d["compteur"])
    texte(d["code"], 1.5, 26.5, 2.3, largeur=42, centre=True)
    texte(f"DATE: {quand:%d.%m.%y}", 2.5, 33, 2.8, gras=True, largeur=25)
    texte(f"{quand:%H:%M}", 31, 33, 2.8, gras=True)
    texte(str(cfg.get("site", "LEONI AIN SBAA MOROCCO")), 2.5, 37.3, 2.8)
    texte("REF", 2.5, 43.3, 2.8, largeur=7)
    ref = str(d["reference"]).split("/")[0]          # rien à partir de la barre « / »
    texte(str(cfg.get("prefixe_ref", "CA")) + ref, 10, 42.8, 3.6, gras=True)
    texte("OP:", 2.5, 49.3, 2.8, gras=True, largeur=7)
    texte(str(d.get("matricule", "")), 10, 49.3, 2.8, gras=True, largeur=18)
    texte("EQ:", 2.5, 54, 2.8, gras=True, largeur=7)
    texte(str(d.get("equipe", "")), 10, 54, 2.8, gras=True, largeur=18)
    if cfg.get("bol"):
        texte(str(cfg["bol"]), 31, 52.8, 2.8, gras=True)

    # --- logo : config\logo_etiquette.png s'il existe, sinon deux losanges imbriqués
    zone = QRectF(x0 + 3 * k, y0 + 61 * ky, 9 * k, 11 * k)
    fichier = RACINE / "config" / "logo_etiquette.png"
    logo = QImage(str(fichier)) if fichier.exists() else QImage()
    if not logo.isNull():
        t = logo.scaled(int(zone.width()), int(zone.height()), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawImage(int(zone.x()), int(zone.y()), t)
    else:
        stylo = QPen(QColor("black"), 0.8 * k); stylo.setJoinStyle(Qt.MiterJoin)
        p.setPen(stylo)
        cx, cy = zone.center().x(), zone.center().y()
        for dx, dy, decal in ((3.0, 4.8, -0.9), (3.0, 4.8, 0.9)):
            p.drawPolygon(QPolygonF([QPointF(cx + decal * k, cy - dy * k), QPointF(cx + (decal + dx) * k, cy),
                                     QPointF(cx + decal * k, cy + dy * k), QPointF(cx + (decal - dx) * k, cy)]))
    texte(str(cfg.get("module", "Module Slave 1 BTJ")), 15, 65, 2.8, gras=True)
    if d.get("demo"):
        texte("DEMO", 32, 53, 3.4, gras=True)
    p.end()
    return img


def imprimantes():
    return QPrinterInfo.availablePrinterNames()


def choisir_imprimante(voulue, noms):
    """Le nom voulu s'il existe, sinon une imprimante TSC installée sous un autre nom (copie, autre
    modèle de pilote...). Renvoie "" si aucune."""
    if voulue in noms:
        return voulue
    for motif in ("ttp244", "tsc", "ttp"):
        for n in noms:
            if motif in re.sub(r"[^a-z0-9]", "", n.lower()):
                return n
    return ""


def imprimer(img, largeur_mm=60.0, hauteur_mm=40.0, imprimante="", fichier_pdf=""):
    """Imprime l'étiquette. imprimante vide = imprimante par défaut de Windows.
    fichier_pdf : écrit un PDF au lieu d'imprimer (essai sans imprimante). Renvoie un message."""
    pr = QPrinter(QPrinter.HighResolution)
    if fichier_pdf:
        pr.setOutputFormat(QPrinter.PdfFormat); pr.setOutputFileName(str(fichier_pdf))
    elif imprimante:
        trouvee = choisir_imprimante(imprimante, imprimantes())
        if not trouvee:
            raise RuntimeError("imprimante TSC absente")
        imprimante = trouvee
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

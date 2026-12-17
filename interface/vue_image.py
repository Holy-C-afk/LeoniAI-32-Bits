"""Zone d'image : zoom (molette, boutons), déplacement (clic-glisser), transitions douces.

- Zoom et recentrage animés (zoom sur une aiguille, retour à la vue entière).
- Fondu quand l'image annotée remplace l'image en direct.
- Étiquette d'état en haut à gauche (EN DIRECT, PHOTO CONTRÔLÉE...).
- Cercle autour de l'aiguille choisie.
- Bandeau ambre animé pour les consignes (connecteur mal placé).
"""
import math
import time

import cv2
from PyQt5.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import QSizePolicy, QWidget

ZOOM_MAX = 12.0
from . import theme
from .theme import COULEURS as C


def vers_qimage(image_bgr):
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()


def _police(px, gras=QFont.Normal):
    f = QFont("Segoe UI"); f.setPixelSize(int(px * theme.echelle)); f.setWeight(gras)
    return f


class VueImage(QWidget):
    zoom_change = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pix = None
        self.pix_avant = None            # image précédente pendant le fondu
        self.fondu = 1.0
        self.zoom = 1.0
        self.cx = self.cy = 0.5          # centre de la vue, en fraction de l'image
        self.message = "Démarrage de la caméra..."
        self._glisse = None
        self.alerte = ""                 # consigne affichée en grand sur l'image (ex. mal placé)
        self.etiquette = ("", QColor("white"), False)   # texte, couleur, clignote
        self.repere = None               # (fx, fy) aiguille entourée, en fraction de l'image
        self.repere_couleur = QColor("white")
        self.phase = 0.0
        self.balayage = None             # début du balayage affiché pendant le contrôle
        self.revelation = None           # (début, points) : onde sur les aiguilles après le contrôle
        self.barre = None                # barre d'outils flottante (posée en bas au centre)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(380)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._anim.setStartValue(0.0); self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._pas_anim)
        self._depart = self._arrivee = (1.0, 0.5, 0.5)

        self._anim_fondu = QVariantAnimation(self)
        self._anim_fondu.setDuration(260)
        self._anim_fondu.setStartValue(0.0); self._anim_fondu.setEndValue(1.0)
        self._anim_fondu.valueChanged.connect(self._pas_fondu)

        self._tic = QTimer(self)
        self._tic.timeout.connect(self._battement)
        self._tic.start(40)

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 150)
        self.setCursor(Qt.OpenHandCursor)

    # --- image ---
    def afficher(self, image_bgr, fondu=False):
        nouvelle = QPixmap.fromImage(vers_qimage(image_bgr))
        if not fondu:
            self.revelation = None
        if fondu and self.pix is not None:
            self.pix_avant = self.pix
            self.fondu = 0.0
            self._anim_fondu.stop(); self._anim_fondu.start()
        self.pix = nouvelle
        self.message = ""
        self.update()

    def _pas_fondu(self, v):
        self.fondu = v
        if v >= 1.0:
            self.pix_avant = None
        self.update()

    def afficher_alerte(self, texte=""):
        if texte != self.alerte:
            self.alerte = texte
            self.update()

    def afficher_message(self, texte):
        self.pix = None
        self.message = texte
        self.update()

    def definir_etiquette(self, texte, couleur="#ffffff", clignote=False, balayage=False):
        self.balayage = time.monotonic() if balayage else None
        if balayage:
            self.revelation = None
        self.etiquette = (texte, QColor(couleur), clignote)
        self.update()

    def entourer(self, fx=None, fy=None, couleur="#ffffff"):
        self.repere = None if fx is None else (fx, fy)
        self.repere_couleur = QColor(couleur)
        self.update()

    def _battement(self):
        self.phase = (self.phase + 0.08) % (2 * math.pi)
        if self.revelation and time.monotonic() - self.revelation[0] > 2.3:
            self.revelation = None
            self.update()
        if self.alerte or self.repere or self.etiquette[2] or self.balayage or self.revelation:
            self.update()

    # --- zoom ---
    def _aller(self, zoom, cx, cy, anime=True, duree=380):
        zoom = min(ZOOM_MAX, max(1.0, zoom))
        if not anime or self.pix is None:
            self._anim.stop()
            self.zoom, self.cx, self.cy = zoom, cx, cy
            self._borner()
            self.update()
            return
        self._anim.stop()
        self._anim.setDuration(duree)
        self._depart = (self.zoom, self.cx, self.cy)
        self._arrivee = (zoom, cx, cy)
        self._anim.start()

    def _pas_anim(self, t):
        (z0, x0, y0), (z1, x1, y1) = self._depart, self._arrivee
        # interpolation géométrique du zoom : le mouvement paraît régulier
        self.zoom = z0 * (z1 / z0) ** t
        self.cx = x0 + (x1 - x0) * t
        self.cy = y0 + (y1 - y0) * t
        self._borner()
        self.update()

    def zoomer(self, facteur):
        z = self._arrivee[0] if self._anim.state() == QVariantAnimation.Running else self.zoom
        self._aller(z * facteur, self.cx, self.cy, anime=True, duree=170)

    def vue_entiere(self, anime=True):
        self._aller(1.0, 0.5, 0.5, anime)

    def centrer(self, fx, fy, zoom=None):
        self._aller(zoom or self.zoom, fx, fy, anime=True)

    def _echelle(self, zoom=None):
        pw, ph = self.pix.width(), self.pix.height()
        return min(self.width() / pw, self.height() / ph) * (zoom or self.zoom)

    def _borner(self):
        if self.pix is None:
            return
        s = self._echelle()
        pw, ph = self.pix.width() * s, self.pix.height() * s
        for attr, taille_img, taille_vue in (("cx", pw, self.width()), ("cy", ph, self.height())):
            if taille_img <= taille_vue:
                setattr(self, attr, 0.5)
            else:
                m = taille_vue / 2 / taille_img
                setattr(self, attr, min(1 - m, max(m, getattr(self, attr))))

    def _rect_image(self, pix):
        s = min(self.width() / pix.width(), self.height() / pix.height()) * self.zoom
        pw, ph = pix.width() * s, pix.height() * s
        return QRectF(self.width() / 2 - self.cx * pw, self.height() / 2 - self.cy * ph, pw, ph)

    # --- dessin ---
    def paintEvent(self, _):
        if getattr(self, "_zoom_signale", None) != round(self.zoom, 2):
            self._zoom_signale = round(self.zoom, 2)
            self.zoom_change.emit(self.zoom)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # coins arrondis
        clip = QPainterPath(); clip.addRoundedRect(QRectF(self.rect()), 13, 13)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor(C["image"]))
        if self.pix is not None:
            self._borner()
            p.setRenderHint(QPainter.SmoothPixmapTransform, self.zoom < 3)
            if self.pix_avant is not None and self.fondu < 1.0:
                p.drawPixmap(self._rect_image(self.pix_avant), self.pix_avant, QRectF(self.pix_avant.rect()))
                p.setOpacity(self.fondu)
            r_img = self._rect_image(self.pix)
            p.drawPixmap(r_img, self.pix, QRectF(self.pix.rect()))
            p.setOpacity(1.0)
            if self.repere:
                self._dessiner_repere(p, r_img)
            if self.balayage:
                self._dessiner_balayage(p, r_img)
            elif self.revelation:
                self._dessiner_revelation(p, r_img)
        if self.message:
            self._dessiner_message(p)
        if self.etiquette[0] and self.pix is not None:
            self._dessiner_etiquette(p)
        if self.alerte and self.pix is not None:
            self._dessiner_alerte(p)
        p.end()

    def _dessiner_balayage(self, p, r_img):
        """Contrôle en cours : une simple ligne lumineuse qui descend sur l'image."""
        r = r_img.intersected(QRectF(self.rect()))
        t = ((time.monotonic() - self.balayage) / 0.6) % 2
        y = r.top() + r.height() * (t if t <= 1 else 2 - t)
        for largeur, couleur in ((11, QColor(45, 212, 191, 70)), (3, QColor(204, 251, 241))):
            p.setPen(QPen(couleur, largeur, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(r.left() + 8, y), QPointF(r.right() - 8, y))

    def reveler(self, points):
        """Fin du contrôle : une onde sur chaque aiguille, l'une après l'autre.
        points = [(fx, fy, ok)], en fraction de l'image."""
        self.revelation = (time.monotonic(), list(points)) if points else None
        self.update()

    def _dessiner_revelation(self, p, r_img):
        t0, points = self.revelation
        dt = time.monotonic() - t0
        rayon = max(14.0, r_img.width() * 0.022)
        p.setBrush(Qt.NoBrush)
        for i, (fx, fy, ok) in enumerate(points):
            duree = 0.55 if ok else 1.5
            a = (dt - i * 0.035) / duree
            if not 0 <= a <= 1:
                continue
            if not ok:
                a = (a * 3) % 1                  # aiguille NOK : trois ondes
            centre = QPointF(r_img.left() + fx * r_img.width(), r_img.top() + fy * r_img.height())
            couleur = QColor(52, 211, 153) if ok else QColor(248, 113, 113)
            couleur.setAlpha(int(255 * (1 - a)))
            p.setPen(QPen(couleur, 2 + 4 * (1 - a)))
            r = rayon * (0.6 + 1.3 * (1 - (1 - a) ** 3))
            p.drawEllipse(centre, r, r)

    def _dessiner_repere(self, p, r_img):
        fx, fy = self.repere
        c = QPointF(r_img.left() + fx * r_img.width(), r_img.top() + fy * r_img.height())
        k = (math.sin(self.phase * 1.5) + 1) / 2
        rayon = max(30.0, r_img.width() * 0.03) + 5 * k
        halo = QColor(self.repere_couleur); halo.setAlpha(int(110 + 100 * k))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 120), 6))
        p.drawEllipse(c, rayon, rayon)
        p.setPen(QPen(halo, 3, Qt.DashLine))
        p.drawEllipse(c, rayon, rayon)

    def _dessiner_etiquette(self, p):
        texte, couleur, clignote = self.etiquette
        f = _police(13, QFont.Bold)
        fm = QFontMetrics(f)
        w = fm.horizontalAdvance(texte) + 44
        r = QRectF(self.width() - w - 14, 14, w, 30)
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 190))
        p.drawRoundedRect(r, 15, 15)
        point = QColor(couleur)
        if clignote:
            point.setAlpha(int(110 + 145 * (math.sin(self.phase * 2) + 1) / 2))
        p.setBrush(point)
        p.drawEllipse(QPointF(r.left() + 17, r.center().y()), 5, 5)
        p.setPen(QColor("white")); p.setFont(f)
        p.drawText(r.adjusted(30, 0, -10, 0), Qt.AlignVCenter | Qt.AlignLeft, texte)

    def _dessiner_alerte(self, p):
        h = max(64, self.height() // 7)
        k = (math.sin(self.phase * 1.4) + 1) / 2
        r = QRectF(16, 56, self.width() - 32, h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(217, 119, 6, int(215 + 35 * k)))
        p.drawRoundedRect(r, 14, 14)
        p.setPen(QColor("white"))
        p.setFont(_police(max(18, h // 2 - 6), QFont.Black))
        p.drawText(r.adjusted(14, 0, -14, 0), Qt.AlignCenter | Qt.TextWordWrap, "⚠  " + self.alerte)

    def _dessiner_message(self, p):
        marge = min(40, self.width() // 10)
        r = QRectF(self.rect()).adjusted(marge, marge, -marge, -marge)
        p.setPen(QColor(C["message_image"]))
        p.setFont(_police(17, QFont.DemiBold))
        p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, self.message)

    # --- barre d'outils flottante ---
    def poser_barre(self, widget):
        self.barre = widget
        widget.setParent(self)
        widget.show()
        self._placer_barre()

    def _placer_barre(self):
        if self.barre is not None:
            t = self.barre.sizeHint()
            self.barre.resize(t)
            self.barre.move(int((self.width() - t.width()) / 2), self.height() - t.height() - 14)

    # --- souris ---
    def wheelEvent(self, e):
        self.zoomer(1.25 if e.angleDelta().y() > 0 else 0.8)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._anim.stop()
            self._glisse = QPointF(e.pos())
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._glisse is not None and self.pix is not None:
            s = self._echelle()
            d = QPointF(e.pos()) - self._glisse
            self._glisse = QPointF(e.pos())
            self.cx -= d.x() / (self.pix.width() * s)
            self.cy -= d.y() / (self.pix.height() * s)
            self._borner()
            self.update()

    def mouseReleaseEvent(self, e):
        self._glisse = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, e):
        self.vue_entiere()

    def resizeEvent(self, e):
        self._borner()
        self._placer_barre()
        super().resizeEvent(e)

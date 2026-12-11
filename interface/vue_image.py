"""Zone d'image avec zoom (molette ou boutons) et déplacement (clic-glisser)."""
import cv2
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QSizePolicy, QWidget

ZOOM_MAX = 12.0


def vers_qimage(image_bgr):
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()


class VueImage(QWidget):
    zoom_change = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pix = None
        self.zoom = 1.0
        self.cx = self.cy = 0.5          # centre de la vue, en fraction de l'image
        self.message = "Démarrage de la caméra..."
        self._glisse = None
        self.alerte = ""                 # consigne affichée en grand sur l'image (ex. mal placé)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 150)
        self.setCursor(Qt.OpenHandCursor)

    # --- image ---
    def afficher(self, image_bgr):
        self.pix = QPixmap.fromImage(vers_qimage(image_bgr))
        self.message = ""
        self.update()

    def afficher_alerte(self, texte=""):
        if texte != self.alerte:
            self.alerte = texte
            self.update()

    def afficher_message(self, texte):
        self.pix = None
        self.message = texte
        self.update()

    # --- zoom ---
    def zoomer(self, facteur):
        self.zoom = min(ZOOM_MAX, max(1.0, self.zoom * facteur))
        self._borner()
        self.update()

    def vue_entiere(self):
        self.zoom, self.cx, self.cy = 1.0, 0.5, 0.5
        self.update()

    def centrer(self, fx, fy, zoom=None):
        if zoom:
            self.zoom = min(ZOOM_MAX, max(1.0, zoom))
        self.cx, self.cy = fx, fy
        self._borner()
        self.update()

    def _echelle(self):
        pw, ph = self.pix.width(), self.pix.height()
        return min(self.width() / pw, self.height() / ph) * self.zoom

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

    # --- dessin ---
    def paintEvent(self, _):
        if getattr(self, "_zoom_signale", None) != self.zoom:
            self._zoom_signale = self.zoom
            self.zoom_change.emit(self.zoom)
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0e141f"))
        if self.pix is not None:
            self._borner()
            s = self._echelle()
            pw, ph = self.pix.width() * s, self.pix.height() * s
            x = self.width() / 2 - self.cx * pw
            y = self.height() / 2 - self.cy * ph
            p.setRenderHint(QPainter.SmoothPixmapTransform, self.zoom < 3)
            p.drawPixmap(QRectF(x, y, pw, ph), self.pix, QRectF(self.pix.rect()))
        if self.alerte and self.pix is not None:
            h = max(56, self.height() // 7)
            p.fillRect(0, 0, self.width(), h, QColor(199, 119, 0, 225))
            p.setPen(QColor("white"))
            f = QFont("Segoe UI"); f.setBold(True); f.setPixelSize(max(18, h // 2 - 4))
            p.setFont(f)
            p.drawText(self.rect().adjusted(10, 0, -10, h - self.height()), Qt.AlignCenter | Qt.TextWordWrap, self.alerte)
        if self.message:
            p.setPen(QColor("#9fb0c8"))
            p.setFont(QFont("Segoe UI", 13))
            marge = min(40, self.width() // 10)
            p.drawText(self.rect().adjusted(marge, marge, -marge, -marge),
                       Qt.AlignCenter | Qt.TextWordWrap, self.message)
        p.end()

    # --- souris ---
    def wheelEvent(self, e):
        self.zoomer(1.25 if e.angleDelta().y() > 0 else 0.8)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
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
        super().resizeEvent(e)

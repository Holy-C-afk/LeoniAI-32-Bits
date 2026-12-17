"""Éléments dessinés de l'écran : grande carte de verdict, étapes, aiguilles, compteurs, interrupteur.

Tout est dessiné à la main (QPainter) pour des transitions douces : changement de couleur
en fondu, verdict qui « apparaît », roue qui tourne pendant le contrôle.
"""
import math

from PyQt5.QtCore import (QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation,
                          pyqtSignal)
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QCheckBox, QSizePolicy, QWidget

from . import theme
from .theme import COULEURS as C, ETATS


def police(px, gras=QFont.Normal):
    f = QFont("Segoe UI")
    f.setPixelSize(int(round(px * theme.echelle)))
    f.setWeight(gras)
    return f


def anim_couleur(widget, depart, arrivee, duree=320, sur_valeur=None):
    a = QVariantAnimation(widget)
    a.setStartValue(QColor(depart))
    a.setEndValue(QColor(arrivee))
    a.setDuration(duree)
    a.setEasingCurve(QEasingCurve.OutCubic)
    if sur_valeur:
        a.valueChanged.connect(sur_valeur)
    return a


def dessiner_icone(p, centre, r, genre, couleur, angle=0.0):
    """Petits pictogrammes vectoriels : ok, nok, controle (roue), attente, alerte, pret, erreur."""
    p.save()
    p.translate(centre)
    stylo = QPen(couleur, max(2.0, r * 0.16), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(stylo)
    p.setBrush(Qt.NoBrush)
    if genre == "ok":
        chemin = QPainterPath(QPointF(-r * .45, r * .02))
        chemin.lineTo(-r * .12, r * .34)
        chemin.lineTo(r * .48, -r * .32)
        p.drawPath(chemin)
    elif genre in ("nok", "erreur"):
        d = r * .36
        p.drawLine(QPointF(-d, -d), QPointF(d, d))
        p.drawLine(QPointF(-d, d), QPointF(d, -d))
    elif genre == "controle":
        p.rotate(angle)
        pale = QColor(couleur); pale.setAlpha(60)
        p.setPen(QPen(pale, r * .14, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(0, 0), r * .5, r * .5)
        p.setPen(QPen(couleur, r * .14, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(-r * .5, -r * .5, r, r), 0, 100 * 16)
    elif genre == "alerte":
        p.drawLine(QPointF(0, -r * .38), QPointF(0, r * .1))
        p.setBrush(couleur); p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(0, r * .36), r * .09, r * .09)
    elif genre == "pret":            # connecteur à poser : flèche vers le bas
        p.drawLine(QPointF(0, -r * .4), QPointF(0, r * .3))
        p.drawLine(QPointF(-r * .3, r * .02), QPointF(0, r * .32))
        p.drawLine(QPointF(r * .3, r * .02), QPointF(0, r * .32))
    else:                            # attente : code-barres
        p.setPen(QPen(couleur, max(1.5, r * .08)))
        for i, l in enumerate((.10, .05, .12, .05, .08, .12, .05, .10)):
            x = -r * .42 + i * r * .12
            p.drawLine(QPointF(x, -r * .3), QPointF(x, r * .3))
    p.restore()


class CarteVerdict(QWidget):
    """Grande carte colorée : icône, titre (OK / NOK en très grand) et détail."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.couleur = QColor(ETATS["attente"][0])
        self.args = None
        self.genre = "attente"
        self.titre = ""
        self.detail = ""
        self.grand = False
        self.echelle = 1.0           # « pop » du titre à l'arrivée d'un verdict
        self.angle = 0.0
        self._anim = None
        self._pop = QVariantAnimation(self)
        self._pop.setDuration(420)
        self._pop.setStartValue(0.6)
        self._pop.setEndValue(1.0)
        self._pop.setEasingCurve(QEasingCurve.OutBack)
        self._pop.valueChanged.connect(self._sur_pop)
        self._roue = QTimer(self)
        self._roue.timeout.connect(self._tourner)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(214)
        self.setMinimumWidth(0)

    def _sur_pop(self, v):
        self.echelle = v
        self.update()

    def _tourner(self):
        self.angle = (self.angle - 9) % 360
        self.update()

    def definir(self, genre, titre, detail, couleur, grand=False):
        nouveau = (genre, titre, detail, grand) != (self.genre, self.titre, self.detail, self.grand)
        self.genre, self.titre, self.detail, self.grand = genre, titre, detail, grand
        self.args = genre
        cible = QColor(couleur)
        if cible != self.couleur:
            if self._anim:
                self._anim.stop()
            self._anim = anim_couleur(self, self.couleur, cible, 350, self._sur_couleur)
            self._anim.start()
        if genre == "controle":
            if not self._roue.isActive():
                self._roue.start(16)
        else:
            self._roue.stop()
        if nouveau and grand:
            self._pop.stop(); self._pop.start()
        elif nouveau:
            self.echelle = 1.0
        self.update()

    def _sur_couleur(self, c):
        self.couleur = c
        self.update()

    def _peindre_horizontal(self, p, r, blanc):
        h = r.height()
        ri = min(22.0, h * .3)
        ci = QPointF(r.left() + 14 + ri, r.center().y())
        p.setBrush(QColor(255, 255, 255, 40)); p.setPen(Qt.NoPen)
        p.drawEllipse(ci, ri, ri)
        dessiner_icone(p, ci, ri, self.genre, blanc, self.angle)
        x = ci.x() + ri + 14
        dispo = r.right() - 12 - x
        px = int(min(36, h * .56)) if self.grand else int(min(21, h * .36))
        ft = police(px, QFont.Black if self.grand else QFont.Bold)
        lt = QFontMetrics(ft).horizontalAdvance(self.titre)
        maxi = dispo * (.62 if self.detail else 1.0)
        if lt > maxi:
            ft.setPixelSize(max(12, int(px * maxi / lt)))
            lt = QFontMetrics(ft).horizontalAdvance(self.titre)
        p.setPen(blanc); p.setFont(ft)
        p.drawText(QRectF(x, r.top(), lt + 6, h), int(Qt.AlignLeft | Qt.AlignVCenter), self.titre)
        if not self.detail:
            return
        rd = QRectF(x + lt + 14, r.top() + 1, r.right() - 8 - (x + lt + 14), h - 2)
        options = int(Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap)
        for taille in (15, 14, 13, 12, 11, 10, 9):
            fd = police(taille, QFont.DemiBold)
            if QFontMetrics(fd).boundingRect(rd.toRect(), options, self.detail).height() <= rd.height():
                break
        p.setFont(fd)
        p.drawText(rd, options, self.detail)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, self.couleur.lighter(118))
        g.setColorAt(1, self.couleur.darker(118))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, 18, 18)
        # léger reflet en haut
        reflet = QLinearGradient(r.topLeft(), QPointF(r.left(), r.top() + r.height() * .5))
        reflet.setColorAt(0, QColor(255, 255, 255, 28)); reflet.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(reflet)
        p.drawRoundedRect(r, 18, 18)

        blanc = QColor("white")
        h = r.height()
        if r.width() > h * 2.6:            # bandeau dans l'en-tête : icône, titre et détail côte à côte
            self._peindre_horizontal(p, r, blanc)
            return
        # icône dans un cercle translucide
        ri = min(24.0, h * .11)
        ci = QPointF(r.center().x(), r.top() + 16 + ri)
        p.setBrush(QColor(255, 255, 255, 40)); p.setPen(Qt.NoPen)
        p.drawEllipse(ci, ri, ri)
        dessiner_icone(p, ci, ri, self.genre, blanc, self.angle)

        y = ci.y() + ri + 6
        # Le détail passe d'abord : sa police rétrécit si besoin, puis le titre prend la place restante
        # (tailles calculées sans l'effet « pop », pour que rien ne bouge pendant l'animation)
        options = int(Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap)
        larg, bas = r.width() - 32, r.bottom() - 12
        taille = min(84, h * .36) if self.grand else min(26, h * .14)
        graisse = QFont.Black if self.grand else QFont.Bold

        def hauteur(f, texte):
            return QFontMetrics(f).boundingRect(QRectF(0, 0, larg, 2000).toRect(), options, texte).height()

        def police_titre(px):
            f = police(px, graisse)
            if self.grand:          # titre long (FAISCEAU NOK) : tient en largeur
                l_titre = QFontMetrics(f).horizontalAdvance(self.titre)
                if l_titre > larg:
                    f.setPixelSize(max(12, int(f.pixelSize() * larg / l_titre)))
            return f

        for px_detail in (15, 14, 13, 12, 11, 10):
            fd = police(px_detail, QFont.DemiBold)
            hd = hauteur(fd, self.detail) if self.detail else 0
            px = taille
            while px > taille * .55 and y + hauteur(police_titre(px), self.titre) + 4 + hd > bas:
                px -= 1
            ft = police_titre(px)
            ht = hauteur(ft, self.titre)
            if y + ht + 4 + hd <= bas:
                break
        zone_titre = QRectF(r.left() + 16, y, larg, ht)
        p.setPen(blanc)
        if self.grand:
            f = QFont(ft)
            f.setPixelSize(max(8, int(ft.pixelSize() * self.echelle)))
            p.setFont(f)
            p.drawText(zone_titre, Qt.AlignCenter | Qt.TextDontClip, self.titre)
        else:
            p.setFont(ft)
            p.drawText(zone_titre, options, self.titre)
        p.setFont(fd)
        p.setPen(QColor(255, 255, 255, 225))
        p.drawText(QRectF(r.left() + 16, zone_titre.bottom() + 4, larg, hd + 2), options, self.detail)
        p.end()


class Etapes(QWidget):
    """Les 4 étapes du cycle, reliées par un trait ; l'étape en cours est mise en avant."""
    NOMS = ["Scanner", "Poser", "Contrôle", "Retirer"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.n = 1
        self.avance = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(380)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._sur_val)
        self.setFixedHeight(58)

    def _sur_val(self, v):
        self.avance = v
        self.update()

    def definir(self, n):
        if n != self.n:
            self.n = n
            self._anim.stop()
            self._anim.setStartValue(0.0); self._anim.setEndValue(1.0)
            self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        k = len(self.NOMS)
        marge = 30 * theme.echelle
        pas = (w - 2 * marge) / (k - 1)
        k = theme.echelle
        cy, r = 16 * k, 13 * k
        # trait de fond puis trait parcouru
        p.setPen(QPen(QColor(C["bord"]), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(marge, cy), QPointF(w - marge, cy))
        fin = marge + pas * max(0, self.n - 2 + self.avance) if self.n > 1 else marge
        p.setPen(QPen(QColor(C["vert_vif"]), 3, Qt.SolidLine, Qt.RoundCap))
        if self.n > 1:
            p.drawLine(QPointF(marge, cy), QPointF(min(fin, marge + pas * (self.n - 1)), cy))
        for i, nom in enumerate(self.NOMS, 1):
            c = QPointF(marge + pas * (i - 1), cy)
            if i < self.n:
                p.setPen(Qt.NoPen); p.setBrush(QColor(C["vert"]))
                p.drawEllipse(c, r, r)
                dessiner_icone(p, c, r * 1.25, "ok", QColor("white"))
                couleur_txt = QColor(C["vert_texte"])
            elif i == self.n:
                halo = QColor(C["accent"]); halo.setAlpha(int(70 * self.avance))
                p.setPen(Qt.NoPen); p.setBrush(halo)
                p.drawEllipse(c, r + 6 * self.avance, r + 6 * self.avance)
                p.setBrush(QColor(C["accent"]))
                p.drawEllipse(c, r, r)
                p.setPen(QColor("white")); p.setFont(police(13, QFont.Bold))
                p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, str(i))
                couleur_txt = QColor(C["texte"])
            else:
                p.setPen(QPen(QColor(C["bord"]), 2)); p.setBrush(QColor(C["surface"]))
                p.drawEllipse(c, r, r)
                p.setPen(QColor(C["texte_pale"])); p.setFont(police(12, QFont.DemiBold))
                p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, str(i))
                couleur_txt = QColor(C["texte_pale"])
            p.setPen(couleur_txt)
            p.setFont(police(12, QFont.Bold if i == self.n else QFont.DemiBold))
            p.drawText(QRectF(c.x() - 45 * k, cy + r + 6 * k, 90 * k, 20 * k), Qt.AlignHCenter | Qt.AlignTop, nom)
        p.end()


class GrilleAiguilles(QWidget):
    """Une pastille par aiguille (n°, angle) : vert = droite, rouge = inclinée. Clic = zoom dessus."""
    choisie = pyqtSignal(int)

    ESP = 6

    @property
    def L(self):
        return 54 * theme.echelle

    @property
    def H(self):
        return 46 * theme.echelle

    def __init__(self, parent=None):
        super().__init__(parent)
        self.aiguilles = []          # liste de (angle_deg, nok)
        self.selection = -1
        self.survol = -1
        self.vide = "Les aiguilles s'afficheront ici après le contrôle"
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def definir(self, aiguilles, selection=-1):
        self.aiguilles = list(aiguilles)
        self.selection = selection
        self.updateGeometry()
        self.update()

    def choisir(self, i):
        self.selection = i
        self.update()

    def _colonnes(self, w=None):
        w = w or self.width()
        return max(1, int((w + self.ESP) // (self.L + self.ESP)))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        if not self.aiguilles:
            return 40
        lignes = math.ceil(len(self.aiguilles) / self._colonnes(w))
        return int(lignes * (self.H + self.ESP) - self.ESP)

    def sizeHint(self):
        return QSize(320, self.heightForWidth(320))

    def _rects(self):
        cols = self._colonnes()
        larg = (self.width() - (cols - 1) * self.ESP) / cols
        for i in range(len(self.aiguilles)):
            l, c = divmod(i, cols)
            yield i, QRectF(c * (larg + self.ESP), l * (self.H + self.ESP), larg, self.H)

    def _index(self, pos):
        for i, r in self._rects():
            if r.contains(QPointF(pos)):
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._index(e.pos())
        if i != self.survol:
            self.survol = i
            self.update()

    def leaveEvent(self, _):
        self.survol = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._index(e.pos())
        if i >= 0:
            self.choisie.emit(i)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.aiguilles:
            p.setPen(QColor(C["texte_pale"])); p.setFont(police(12))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self.vide)
            p.end()
            return
        for i, r in self._rects():
            angle, nok = self.aiguilles[i]
            base = QColor(C["rouge_vif"] if nok else C["vert_vif"])
            fond = QColor(base); fond.setAlpha(150 if nok else 38)
            if i == self.survol:
                fond.setAlpha(fond.alpha() + 40)
            p.setBrush(fond)
            if i == self.selection:
                p.setPen(QPen(QColor(C["texte"]), 2.5))
            else:
                bord = QColor(base); bord.setAlpha(120)
                p.setPen(QPen(bord, 1))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 9, 9)
            p.setPen(QColor("white") if nok else QColor(C["texte_doux"]))
            p.setFont(police(10, QFont.DemiBold))
            p.drawText(r.adjusted(0, 4, 0, 0), Qt.AlignHCenter | Qt.AlignTop, f"n°{i + 1}")
            p.setPen(QColor("white") if nok else QColor(C["vert_texte"]))
            p.setFont(police(14, QFont.Bold))
            p.drawText(r.adjusted(0, 0, 0, -5), Qt.AlignHCenter | Qt.AlignBottom,
                       f"{angle:.1f}°".replace(".", ","))
        p.end()


class Compteurs(QWidget):
    """Compteurs du jour : OK, NOK, taux de bons, avec une barre de proportion animée."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ok = self.nok = 0
        self.part = 0.0              # part de OK affichée (animée)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(500)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._sur_val)
        self.setFixedHeight(74)

    def _sur_val(self, v):
        self.part = v
        self.update()

    def definir(self, ok, nok):
        self.ok, self.nok = ok, nok
        cible = ok / (ok + nok) if ok + nok else 0.0
        self._anim.stop()
        self._anim.setStartValue(float(self.part)); self._anim.setEndValue(float(cible))
        self._anim.start()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        total = self.ok + self.nok
        colonnes = [(str(self.ok), "OK", C["vert_texte"]), (str(self.nok), "NOK", C["rouge_texte"]),
                    (f"{round(100 * self.ok / total)} %" if total else "–", "BONS", C["texte"])]
        lc = w / 3
        k = theme.echelle
        for i, (val, nom, coul) in enumerate(colonnes):
            x = i * lc
            p.setPen(QColor(coul)); p.setFont(police(28, QFont.Bold))
            p.drawText(QRectF(x, 0, lc, 36 * k), Qt.AlignLeft | Qt.AlignVCenter, val)
            p.setPen(QColor(C["texte_pale"])); p.setFont(police(10, QFont.Bold))
            p.drawText(QRectF(x, 36 * k, lc, 16 * k), Qt.AlignLeft | Qt.AlignVCenter, nom)
        # barre
        y, hb = 60 * k, 8 * k
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["rouge"]) if total else QColor(C["bord"]))
        p.drawRoundedRect(QRectF(0, y, w, hb), hb / 2, hb / 2)
        if total and self.part > 0:
            p.setBrush(QColor(C["vert_vif"]))
            p.drawRoundedRect(QRectF(0, y, max(hb, w * self.part), hb), hb / 2, hb / 2)
        p.end()


class Interrupteur(QCheckBox):
    """Case à cocher en forme d'interrupteur, avec glissement du bouton."""

    def __init__(self, texte, parent=None):
        super().__init__(texte, parent)
        self.pos_bouton = 0.0                 # case décochée au départ
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._sur_val)
        self.toggled.connect(self._bascule)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(30)

    def _sur_val(self, v):
        self.pos_bouton = v
        self.update()

    def _bascule(self, coche):
        self._anim.stop()
        self._anim.setStartValue(self.pos_bouton); self._anim.setEndValue(1.0 if coche else 0.0)
        self._anim.start()

    def sizeHint(self):
        fm = QFontMetrics(police(13))
        return QSize(52 + fm.horizontalAdvance(self.text()), 30)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lw, lh = 40 * theme.echelle, 22 * theme.echelle
        y = (self.height() - lh) / 2
        piste = QRectF(0, y, lw, lh)
        off, on = QColor(C["bord"]), QColor(C["vert"])
        t = self.pos_bouton
        c = QColor(int(off.red() + (on.red() - off.red()) * t), int(off.green() + (on.green() - off.green()) * t),
                   int(off.blue() + (on.blue() - off.blue()) * t))
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawRoundedRect(piste, lh / 2, lh / 2)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(lh / 2 + t * (lw - lh), y + lh / 2), lh / 2 - 3, lh / 2 - 3)
        p.setPen(QColor(C["texte"]) if self.isChecked() else QColor(C["texte_doux"]))
        p.setFont(police(13, QFont.DemiBold))
        p.drawText(QRectF(lw + 12, 0, self.width() - lw - 12, self.height()), Qt.AlignVCenter | Qt.AlignLeft,
                   self.text())
        p.end()


class Pastille(QWidget):
    """Point de couleur qui « respire » (barre d'état)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.couleur = QColor(C["texte_doux"])
        self.phase = 0.0
        self.pulse = False
        self._t = QTimer(self)
        self._t.timeout.connect(self._tic)
        self._t.start(40)
        self.setFixedSize(22, 22)

    def _tic(self):
        if self.pulse:
            self.phase = (self.phase + 0.06) % (2 * math.pi)
            self.update()

    def definir(self, couleur, pulse=False):
        self.couleur = QColor(couleur)
        self.pulse = pulse
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(11, 11)
        if self.pulse:
            k = (math.sin(self.phase) + 1) / 2
            halo = QColor(self.couleur); halo.setAlpha(int(40 + 60 * k))
            p.setPen(Qt.NoPen); p.setBrush(halo)
            p.drawEllipse(c, 6 + 4 * k, 6 + 4 * k)
        p.setPen(Qt.NoPen); p.setBrush(self.couleur)
        p.drawEllipse(c, 5.5, 5.5)
        p.end()


class Faisceau(QWidget):
    """Connecteurs du faisceau : une case par connecteur (gris = à faire, vert = OK, rouge = NOK),
    la case du connecteur en cours est entourée."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.n = 0
        self.courant = 0             # numéro du connecteur en cours (1..n), 0 = aucun
        self.verdicts = {}           # numéro -> True (OK) / False (NOK)
        self.setFixedHeight(46)

    def definir(self, n, courant, verdicts):
        self.n, self.courant, self.verdicts = n, courant, dict(verdicts)
        self.setFixedHeight(int(46 * theme.echelle))
        self.update()

    def paintEvent(self, _):
        if not self.n:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = theme.echelle
        esp = 6 * k
        cote = min(self.height() - 4 * k, (self.width() - esp * (self.n - 1)) / self.n)
        y = (self.height() - cote) / 2
        for i in range(1, self.n + 1):
            r = QRectF((i - 1) * (cote + esp), y, cote, cote)
            v = self.verdicts.get(i)
            fond = C["surface3"] if v is None else (C["vert"] if v else C["rouge"])
            p.setPen(Qt.NoPen); p.setBrush(QColor(fond))
            p.drawRoundedRect(r, 8 * k, 8 * k)
            if i == self.courant:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(C["accent"]), 3 * k))
                p.drawRoundedRect(r.adjusted(1.5 * k, 1.5 * k, -1.5 * k, -1.5 * k), 7 * k, 7 * k)
            p.setPen(QColor("#ffffff" if v is not None else C["texte"]))
            p.setFont(police(14, QFont.Bold))
            p.drawText(r, Qt.AlignCenter, str(i))
        p.end()

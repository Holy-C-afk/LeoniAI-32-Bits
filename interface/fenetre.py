"""Fenêtre principale du poste de contrôle des aiguilles.

Déroulement pour l'opérateur :
  1. Matricule (une fois en début de poste).
  2. Scanner la référence du connecteur (la douchette tape le code + Entrée).
  3. Poser le connecteur : dès que l'image est immobile, la photo est prise et
     contrôlée (ou bouton Contrôler / F5).
  4. Verdict OK / NOK en grand, image annotée (vert = droite, rouge = inclinée).
  5. Connecteur suivant : le poser, il est contrôlé avec la même référence.
     Même connecteur reposé : « Autre prise ».

Disposition : barre du haut (titre, référence, matricule, heure), barre d'état, puis
l'image à gauche (avec sa barre de zoom flottante) et à droite la grande carte du
verdict, les étapes, les aiguilles une par une, les compteurs du jour et les commandes.
Tout est en layouts : la fenêtre s'adapte à la taille de l'écran.
"""
import argparse
import os
import shutil
import sys
import threading
import time
from datetime import datetime

import cv2
from PyQt5.QtCore import QSettings, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QGuiApplication, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMainWindow, QMessageBox, QPushButton, QScrollArea, QShortcut, QSizePolicy,
                             QToolButton, QVBoxLayout, QWidget)

from aiguilles import cycle, superviseurs
from aiguilles.cycle import EQUIPES
from aiguilles.config import References, charger_yaml, chemin
from aiguilles.detecteur import DetecteurPoints
from aiguilles.reference import decouper_etiquette, nettoyer
from aiguilles.stockage import Archive, propre

from . import etiquette as etiq
from .acquisition import Acquisition
from .journal import Journal
from . import theme
from .theme import COULEURS, ETATS, feuille_style
from .vue_image import VueImage
from .widgets import CarteVerdict, Compteurs, Etapes, Faisceau, GrilleAiguilles, Interrupteur, Pastille

ZOOM_AIGUILLE = 5.0
LARGEUR_PANNEAU = 380

# anciennes couleurs du bandeau -> états du nouveau thème
GENRE_BANDEAU = {"gris_bleu": "attente", "bleu": "pret", "orange": "alerte", "rouge": "erreur",
                 "vert_fonce": "ok", "vert": "ok"}


def icone_poste(taille=40):
    """Icône du poste : 3 aiguilles sur leur connecteur, dans un viseur, avec une coche verte."""
    from PyQt5.QtCore import QPointF, QRectF
    pix = QPixmap(taille, taille)
    pix.fill(Qt.transparent)
    t = float(taille)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    # fond noir arrondi avec un léger dégradé
    g = QLinearGradient(0, 0, 0, t)
    g.setColorAt(0, QColor("#1f1f1f")); g.setColorAt(1, QColor("#050505"))
    p.setBrush(g); p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 0, t, t), t * .24, t * .24)
    # coins de viseur turquoise
    p.setPen(QPen(QColor("#2dd4bf"), max(1.5, t * .055), Qt.SolidLine, Qt.RoundCap))
    m, l = t * .14, t * .17
    for x, y, dx, dy in ((m, m, 1, 1), (t - m, m, -1, 1), (m, t - m, 1, -1), (t - m, t - m, -1, -1)):
        p.drawLine(QPointF(x, y), QPointF(x + dx * l, y))
        p.drawLine(QPointF(x, y), QPointF(x, y + dy * l))
    # connecteur (socle) et 3 aiguilles droites
    p.setPen(Qt.NoPen); p.setBrush(QColor("#e5e7eb"))
    p.drawRoundedRect(QRectF(t * .26, t * .62, t * .48, t * .12), t * .03, t * .03)
    p.setPen(QPen(QColor("#f5c542"), max(1.5, t * .065), Qt.SolidLine, Qt.RoundCap))
    for x in (.36, .50, .64):
        p.drawLine(QPointF(t * x, t * .60), QPointF(t * x, t * .30))
    # coche verte
    c = QPointF(t * .74, t * .74); r = t * .15
    p.setPen(QPen(QColor("#0b0b0b"), max(1.0, t * .03))); p.setBrush(QColor("#22c55e"))
    p.drawEllipse(c, r, r)
    p.setPen(QPen(QColor("white"), max(1.2, t * .04), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline(QPointF(c.x() - r * .45, c.y()), QPointF(c.x() - r * .1, c.y() + r * .38),
                   QPointF(c.x() + r * .5, c.y() - r * .35))
    p.end()
    return pix


def bouton(texte, touche="", info="", nom=""):
    """Bouton large avec, à droite, la touche du clavier qui fait la même chose."""
    b = QPushButton()
    if nom:
        b.setObjectName(nom)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)          # le clavier (douchette) reste dans le champ Référence
    b.setMinimumHeight(48)
    h = QHBoxLayout(b)
    h.setContentsMargins(14, 0, 10, 0)
    lbl = QLabel(texte, objectName="libelle_bouton")
    lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
    h.addWidget(lbl)
    h.addStretch(1)
    if touche:
        k = QLabel(touche, objectName="touche")
        k.setAttribute(Qt.WA_TransparentForMouseEvents)
        k.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        h.addWidget(k, 0, Qt.AlignVCenter)
    b.touche = k if touche else None
    b.libelle = lbl
    if info:
        b.setToolTip(info)
    return b


def outil(texte, info=""):
    b = QToolButton()
    b.setText(texte)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.setToolTip(info)
    return b


def etiquette(texte, nom):
    return QLabel(texte, objectName=nom)


def souple(lbl):
    """Un texte long ne doit jamais élargir la fenêtre : il est coupé ou renvoyé à la ligne."""
    lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    lbl.setMinimumWidth(0)
    return lbl


def carte(titre="", info_widget=None):
    """Carte arrondie du panneau, avec un petit titre en capitales."""
    c = QFrame(objectName="carte")
    v = QVBoxLayout(c)
    v.setContentsMargins(16, 14, 16, 16)
    v.setSpacing(10)
    if titre:
        h = QHBoxLayout(); h.setSpacing(6)
        h.addWidget(etiquette(titre, "titre_carte"))
        h.addStretch(1)
        if info_widget is not None:
            h.addWidget(info_widget)
        v.addLayout(h)
    return c, v



AIDE_CAMERA = ("Vérifiez que la caméra est branchée et qu'aucun autre logiciel ne l'utilise, "
               "puis relancez le programme.")

class BoiteChamp(QFrame):
    """Champ de saisie dans une boîte arrondie, avec son libellé au-dessus (s'illumine au focus)."""

    def __init__(self, libelle, nom, texte_vide):
        super().__init__(objectName="boite_champ")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 2, 10, 2)
        v.setSpacing(0)
        v.addWidget(etiquette(libelle, "etiquette_champ"))
        self.champ = QLineEdit(objectName=nom)
        self.champ.setPlaceholderText(texte_vide)
        self.champ.installEventFilter(self)
        v.addWidget(self.champ)
        self.setCursor(Qt.IBeamCursor)

    def eventFilter(self, obj, e):
        if e.type() in (e.FocusIn, e.FocusOut):
            self.setProperty("actif", "true" if e.type() == e.FocusIn else "false")
            self.style().unpolish(self); self.style().polish(self)
        return False

    def mousePressEvent(self, _):
        self.champ.setFocus()


class Fenetre(QMainWindow):
    def __init__(self, args):
        super().__init__()
        self._rafale = ""
        self._fil_excel, self._excel_a_faire = None, False
        self.saisie, self.attente_saisie = "", None
        self.operateur_fixe = bool(getattr(args, "matricule", None))   # essais : déjà rempli
        self._minuterie_scan = QTimer(self, singleShot=True)
        self._minuterie_scan.timeout.connect(self._fin_de_rafale)
        QApplication.instance().installEventFilter(self)
        self.args = args
        self.cfg = charger_yaml("station.yaml")
        cfg_ui = self.cfg.get("interface") or {}          # section facultative de station.yaml
        self.seuil_changement = float(cfg_ui.get("seuil_changement", 4.0))   # image changée = autre connecteur
        self.duree_scan_s = float(cfg_ui.get("duree_scan_s", 0.35))          # animation courte : ne retarde pas le verdict
        self.pose_vu = False             # manuel : le connecteur à contrôler est posé
        self.attente_sup = False         # touche 4 : on attend le QR d'un superviseur
        self._dernier_verdict = None
        self.fichier_superviseurs = chemin(cfg_ui.get("fichier_superviseurs", "config/superviseurs.yaml"))
        self.delai_superviseur_s = float(cfg_ui.get("delai_superviseur_s", 60))
        self._minuterie_sup = QTimer(self, singleShot=True)
        self._minuterie_sup.timeout.connect(lambda: self._annuler_autorisation("Autorisation expirée"))
        self.a_valider = False           # faisceau terminé, en attente de la touche 7
        self.dernier_ctrl = None         # dernier connecteur contrôlé (pour le signaler)
        self._t_verif, self.presence = 0.0, cycle.Presence()
        self.part_changee = float(cfg_ui.get("part_changee", 0.03))         # part de l'image qui change = retiré
        self.seuil_nette = float(cfg_ui.get("seuil_nette", 15.0))            # en dessous : « image floue »
        self.nom_poste = self.cfg.get("nom_poste", "")
        self.refs = References()
        stock = dict(self.cfg["stockage"])
        if args.essai:   # essai sur PC sans caméra : archive à part, le journal de production reste propre
            stock.update(dossier="resultats_essai", journal_csv="resultats_essai/journal.csv")
        self.archive = Archive(chemin(stock["dossier"]), chemin(stock["journal_csv"]),
                               self.nom_poste, stock.get("garder_image_brute", True))
        self.journal = Journal(chemin(stock["dossier"]))
        self.dossier_resultats = chemin(stock["dossier"])

        # état
        self.etat = "attente"          # attente | pret | controle | resultat
        self.reference = ""
        self.num_controle = 0
        self.prise = 0
        self.id_ligne = None
        self.resultat = None
        self.idx_aiguille = -1
        self.net_live = 0.0
        self.scene_controlee = None    # vignette de la dernière photo contrôlée
        self.vignette = None
        self.camera_dispo = None       # None = démarrage, True / False
        self.message_camera = ""
        self.jeton = 0                 # numéro de la demande de contrôle en cours
        self.mal_place = ""            # consigne si le dernier essai auto a vu un connecteur mal placé
        self.dernier_essai = 0.0
        self.precedent = ""            # verdict du connecteur précédent (affiché en attendant le suivant)
        self.texte_bandeau = ""
        self.reessai_s = float(cfg_ui.get("reessai_mal_place_s", 2.0))
        # sans douchette : référence utilisée d'office, la photo part dès qu'un connecteur est posé
        self.nb_connecteurs = int(cfg_ui.get("nb_connecteurs", 6))   # par faisceau, si absent de references.yaml
        cfg_et = self.cfg.get("etiquette") or {}                       # impression de l'étiquette du faisceau
        self.et_imprimante = str(cfg_et.get("imprimante") or "").strip()    # vide = imprimante par défaut de Windows
        self.et_largeur = float(cfg_et.get("largeur_mm", 60))
        self.et_hauteur = float(cfg_et.get("hauteur_mm", 40))
        self.et_code = str(cfg_et.get("code", "qr"))
        self.et_suffixe = str(cfg_et.get("suffixe", ""))               # ajouté à la fin du code imprimé
        self.et_prefixe = str(cfg_et.get("prefixe_code", "CA"))       # ajouté au début du code imprimé
        self.et_auto = bool(cfg_et.get("impression_auto", False))     # imprimer toute seule en fin de faisceau
        self.test_lecteur = bool(getattr(args, "test_lecteur", False))  # aucune impression, faisceau forcé NOK
        if self.test_lecteur:
            self.et_auto = False
        self.dernier_faisceau = None   # faisceau terminé (verdict connu), imprimable
        self.fx = None                 # faisceau en cours : référence, compteur, n, courant, verdicts
        self.avec_matricule = bool(cfg_ui.get("matricule", False))   # pas de matricule au poste
        self.matricule_chiffres = max(1, int(cfg_ui.get("matricule_chiffres", 4)))
        self.ref_auto = "" if args.simulation else str(cfg_ui.get("reference_auto") or "").strip()

        self.setWindowTitle("Contrôle aiguilles - " + self.nom_poste)
        icone = QIcon()
        for n in (16, 24, 32, 48, 64, 128, 256):
            icone.addPixmap(icone_poste(n))
        self.setWindowIcon(icone)
        self.reglages = QSettings("Leoni", "ControleAiguilles")
        theme.appliquer(args.theme or self.reglages.value("theme", "clair"))
        self.genre_bandeau = "attente"
        self.setStyleSheet(feuille_style())
        self.setMinimumSize(900, 600)
        self._construire()
        self._raccourcis()
        self._compteurs()
        self._etat_attente()

        # caméra
        cfg_cam = dict(self.cfg["camera"])
        if args.simulation:
            cfg_cam.update(type="dossier", dossier=args.simulation, pause_s=args.pause)
        det_force = DetecteurPoints(args.points) if args.points else None
        self.acq = Acquisition(cfg_cam, self.refs, self.cfg["detection"], self.archive, det_force,
                               nettete_min=float(cfg_ui.get("nettete_min_photo", 0.0)),
                               mouvement_max=float(cfg_ui.get("mouvement_max", 2.5)),
                               stable_s=float(cfg_ui.get("stable_s", 0.6)),
                               periode_ms=150 if args.simulation else 40,
                               ratio_min=float(cfg_ui.get("ratio_aiguilles_min", 0.5)),
                               marge_bord=float(cfg_ui.get("marge_bord", 0.02)))
        self.acq.image_live.connect(self._sur_image_live)
        self.acq.resultat.connect(self._sur_resultat)
        self.acq.erreur.connect(self._sur_erreur)
        self.acq.vide.connect(self._sur_vide)
        self.acq.presence.connect(self._sur_presence)
        self.acq.mal_place.connect(self._sur_mal_place)
        self.acq.camera_ok.connect(self._sur_camera)
        self.acq.start()

        # Sécurité : un contrôle sans réponse ne doit jamais bloquer l'écran
        self.minuterie = QTimer(self)
        self.minuterie.setSingleShot(True)
        self.minuterie.timeout.connect(self._sans_reponse)
        self.delai_controle_s = float(cfg_ui.get("delai_controle_s", 60))

        horloge = QTimer(self)
        horloge.timeout.connect(self._heure)
        horloge.start(1000)
        self._heure()

        if args.reference:
            self.ed_ref.setText(args.reference)

    # ------------------------------------------------------------------ construction
    def _construire(self):
        central = QWidget(objectName="fond")
        self.setCentralWidget(central)
        racine = QVBoxLayout(central)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)
        barre = self._barre_etat()               # ses messages vont dans l'en-tête
        entete = self._entete()
        entete.layout().insertWidget(entete.layout().indexOf(self.boite_ref), barre, 1)
        racine.addWidget(entete)

        corps = QHBoxLayout()
        corps.setContentsMargins(18, 16, 18, 16)
        corps.setSpacing(18)
        corps.addWidget(self._zone_image(), 1)
        corps.addWidget(self._panneau())
        racine.addLayout(corps, 1)
        self.corps = corps

    def _entete(self):
        entete = QFrame(objectName="entete")
        h = QHBoxLayout(entete)
        h.setContentsMargins(12, 4, 12, 4)
        h.setSpacing(10)

        logo = QLabel()
        pm = icone_poste(90); pm.setDevicePixelRatio(3.0)   # net sur les écrans à 125-150 %
        logo.setPixmap(pm)
        h.addWidget(logo)
        self.bloc_titre = QWidget()
        titres = QVBoxLayout(self.bloc_titre); titres.setSpacing(0); titres.setContentsMargins(0, 0, 0, 0)
        titre = QLabel("Contrôle aiguilles", objectName="titre")
        titre.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)   # jamais coupé
        titres.addWidget(titre)
        titres.addWidget(QLabel(self.nom_poste or "Poste de contrôle", objectName="sous_titre"))
        h.addWidget(self.bloc_titre)
        h.addSpacing(10)

        boite_ref = BoiteChamp("FAISCEAU", "champ_ref", "")
        self.ed_ref = boite_ref.champ
        self.ed_ref.returnPressed.connect(self._sur_scan)
        boite_ref.setMinimumWidth(300)
        self.boite_ref = boite_ref
        boite_ref.setMaximumWidth(620)
        boite_ref.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        h.addWidget(boite_ref, 2)

        boite_mat = BoiteChamp("MATRICULE", "champ_mat", "")
        self.ed_mat = boite_mat.champ
        boite_mat.setFixedWidth(120)
        self.boite_mat = boite_mat
        h.addWidget(boite_mat)
        boite_mat.setVisible(self.avec_matricule)
        boite_eq = BoiteChamp("ÉQUIPE", "champ_mat", "")
        self.ed_eq = boite_eq.champ
        self.ed_eq.setMaxLength(3)
        boite_eq.setFixedWidth(76)
        h.addWidget(boite_eq)
        self.boite_eq = boite_eq
        boite_eq.setVisible(self.avec_matricule)
        for champ in (self.ed_ref, self.ed_mat, self.ed_eq):     # remplis par la douchette et le pavé
            champ.setReadOnly(True); champ.setFocusPolicy(Qt.NoFocus)
        self.carte_verdict = CarteVerdict()
        boite_mat.setEnabled(False); boite_eq.setEnabled(False)     # rien avant le scan
        h.insertWidget(2, self.carte_verdict)

        heure = QVBoxLayout(); heure.setSpacing(0)
        self.lbl_heure = QLabel("", objectName="horloge", alignment=Qt.AlignRight)
        self.lbl_date = QLabel("", objectName="date", alignment=Qt.AlignRight)
        heure.addWidget(self.lbl_heure); heure.addWidget(self.lbl_date)
        h.addLayout(heure)
        self.b_theme = QPushButton(objectName="theme")
        self.b_theme.setFixedSize(30, 30)
        self.b_theme.setCursor(Qt.PointingHandCursor); self.b_theme.setFocusPolicy(Qt.NoFocus)
        self.b_theme.clicked.connect(self._changer_theme)
        self._icone_theme()
        h.addWidget(self.b_theme)
        return entete

    def _barre_etat(self):
        barre = QWidget()
        h = QHBoxLayout(barre)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.pastille = Pastille()
        h.addWidget(self.pastille)
        self.bandeau = souple(QLabel("", objectName="texte_etat"))
        h.addWidget(self.bandeau, 1)
        return barre

    def _zone_image(self):
        cadre = QFrame(objectName="cadre_image")
        c = QVBoxLayout(cadre); c.setContentsMargins(1, 1, 1, 1)
        self.vue = VueImage()
        c.addWidget(self.vue)

        # barre d'outils flottante, posée sur l'image
        barre = QFrame()
        barre.setStyleSheet("QFrame { background: rgba(0,0,0,0.78); border: 1px solid rgba(255,255,255,0.10);"
                            " border-radius: 20px; } QLabel { background: transparent; border: none; }")
        h = QHBoxLayout(barre); h.setContentsMargins(8, 4, 8, 4); h.setSpacing(2)
        b_zm = outil("−", "Zoom arrière (molette)"); b_zm.clicked.connect(lambda: self.vue.zoomer(0.8))
        self.lbl_zoom = QLabel("×1,0")
        self.lbl_zoom.setFixedWidth(46); self.lbl_zoom.setAlignment(Qt.AlignCenter)
        self.lbl_zoom.setObjectName("zoom_barre")
        b_zp = outil("+", "Zoom avant (molette)"); b_zp.clicked.connect(lambda: self.vue.zoomer(1.25))
        b_tout = outil("⤢  Vue entière", "Toute l'image (double-clic)"); b_tout.clicked.connect(self._vue_entiere)
        sep = QFrame(); sep.setFixedSize(1, 22); sep.setStyleSheet("background: rgba(255,255,255,0.15); border:none;")
        self.b_prec = outil("◀", "Aiguille précédente (Page préc.)")
        self.b_prec.clicked.connect(lambda: self._aiguille(-1))
        self.lbl_aiguille = QLabel("")
        self.lbl_aiguille.setAlignment(Qt.AlignCenter)
        self.lbl_aiguille.setMinimumWidth(190)
        self.b_suiv = outil("▶", "Aiguille suivante (Page suiv.)")
        self.b_suiv.clicked.connect(lambda: self._aiguille(+1))
        for w in (b_zm, self.lbl_zoom, b_zp, b_tout, sep, self.b_prec, self.lbl_aiguille, self.b_suiv):
            h.addWidget(w)
        self.vue.poser_barre(barre)
        self.barre_outils = barre
        self.vue.zoom_change.connect(lambda z: self.lbl_zoom.setText(f"×{z:.1f}".replace(".", ",")))
        return cadre

    def _panneau(self):
        contenu = QWidget(objectName="panneau")
        v = QVBoxLayout(contenu)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(12)

        # Faisceau : une case par connecteur
        self.lbl_info_fx = etiquette("", "info_carte"); self.lbl_info_fx.setMinimumWidth(0)
        zone_info = self.lbl_info_fx
        c, cv_ = carte("FAISCEAU", zone_info)
        self.vue_fx = Faisceau()
        cv_.addWidget(self.vue_fx)
        self.lbl_fx = souple(etiquette("", "aide")); self.lbl_fx.setWordWrap(True)
        cv_.addWidget(self.lbl_fx)
        v.addWidget(c)

        # Étapes du cycle + photo automatique
        c, cv_ = carte("CYCLE")
        cv_.setSpacing(4)
        self.etapes = Etapes()
        cv_.addWidget(self.etapes)
        self.chk_auto = Interrupteur("Photo automatique  (0)")
        self.chk_auto.setChecked(bool((self.cfg.get("interface") or {}).get("photo_auto", True))); self.chk_auto.setFocusPolicy(Qt.NoFocus)
        self.chk_auto.toggled.connect(lambda _: self._etat_pret() if self.etat == "pret" else None)
        cv_.addWidget(self.chk_auto)
        v.addWidget(c)

        # Aiguilles une par une
        self.lbl_info_aig = etiquette("", "info_carte"); self.lbl_info_aig.setMinimumWidth(0)
        c, cv_ = carte("AIGUILLES", self.lbl_info_aig)
        self.grille = GrilleAiguilles()
        self.grille.choisie.connect(self._aller_aiguille)
        cv_.addWidget(self.grille)
        v.addWidget(c)

        # Compteurs du jour
        c, cv_ = carte("AUJOURD'HUI")          # l'Excel du jour se crée tout seul
        self.compteurs = Compteurs()
        cv_.addWidget(self.compteurs)
        v.addWidget(c)

        # Informations facultatives (repliées par défaut)
        self.b_infos = QPushButton("＋  Série / lot, remarque (facultatif)", objectName="lien")
        self.b_infos.setCursor(Qt.PointingHandCursor); self.b_infos.setFocusPolicy(Qt.NoFocus)
        self.b_infos.clicked.connect(self._basculer_infos)
        v.addWidget(self.b_infos, 0, Qt.AlignLeft)
        self.b_infos.hide()                      # aucune saisie facultative au poste
        self.carte_infos, cv_ = carte()
        gi = QGridLayout(); gi.setHorizontalSpacing(10); gi.setVerticalSpacing(8)
        self.ed_serie = QLineEdit(objectName="champ_petit")
        self.ed_rem = QLineEdit(objectName="champ_petit")
        self.ed_serie.setPlaceholderText("si présent")
        self.ed_rem.setPlaceholderText("Entrée pour enregistrer")
        self.ed_serie.returnPressed.connect(self._enregistrer_champs)
        self.ed_rem.returnPressed.connect(self._enregistrer_champs)
        gi.addWidget(etiquette("Série / lot", "petit_titre"), 0, 0); gi.addWidget(self.ed_serie, 0, 1)
        gi.addWidget(etiquette("Remarque", "petit_titre"), 1, 0); gi.addWidget(self.ed_rem, 1, 1)
        gi.setColumnStretch(1, 1)
        cv_.addLayout(gi)
        self.carte_infos.hide()
        v.addWidget(self.carte_infos)

        v.addStretch(1)
        aide = souple(QLabel("1 ◀    3 ▶    2 vue entière    0 auto", objectName="aide"))
        aide.setWordWrap(True)
        v.addWidget(aide)

        # Défilement du milieu seulement si l'écran est petit : le verdict (en haut) et
        # les boutons (en bas) restent toujours visibles
        zone = QScrollArea(objectName="defilement")
        zone.setWidget(contenu)
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        colonne = QWidget()
        col = QVBoxLayout(colonne)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(12)
        col.addWidget(zone, 1)

        # Commandes (secours : tout est automatique en temps normal) : toujours visibles
        g = QGridLayout(); g.setHorizontalSpacing(8); g.setVerticalSpacing(8)
        self.b_controler = bouton("Contrôler", "7", "Forcer la photo et le contrôle maintenant", "principal")
        self.b_signaler = bouton("⚑ Signaler erreur", "4",
                                 "Le verdict est faux : la photo est mise de côté dans resultats\\a_verifier "
                                 "pour améliorer le modèle")
        self.b_autre = bouton("Autre prise", "8", "Même connecteur reposé : nouvelle photo")
        self.b_nouveau = bouton("Nouveau", "Échap", "Tout effacer et attendre une nouvelle référence")
        self.b_controler.clicked.connect(self._controler_maintenant)
        self.b_signaler.clicked.connect(self._signaler)
        self.b_autre.clicked.connect(self._autre_prise)
        self.b_nouveau.clicked.connect(self._nouveau)
        g.addWidget(self.b_controler, 0, 0); g.addWidget(self.b_signaler, 0, 1)
        g.addWidget(self.b_autre, 1, 0); g.addWidget(self.b_nouveau, 1, 1)
        self.b_imprimer = bouton("Imprimer l'étiquette", "9", "Imprimer l'étiquette du faisceau terminé "
                                 "(référence, compteur, code-barres, verdict)")
        self.b_imprimer.clicked.connect(self._imprimer)
        g.addWidget(self.b_imprimer, 2, 0, 1, 2)
        col.addLayout(g)
        self.boutons_cmd = (self.b_controler, self.b_signaler, self.b_autre, self.b_nouveau, self.b_imprimer)
        self.colonne = colonne
        colonne.setFixedWidth(LARGEUR_PANNEAU)
        return colonne

    def _adapter_taille(self):
        """Tout s'ajuste à la taille de l'écran : rien n'est coupé sur un petit écran
        (1024 × 768), et tout grandit sur un grand écran."""
        w, h = self.width(), self.height()
        compact = h < 820 or w < 1280
        e = round(min(1.6, max(1.0, min(w / 1500, h / 900))), 1)   # textes plus grands sur grand écran
        if e != theme.echelle:
            theme.echelle = e
            self.setStyleSheet(feuille_style())
            self.etapes.setFixedHeight(int(58 * e))
            self.compteurs.setFixedHeight(int(74 * e))
            self.chk_auto.setMinimumHeight(int(30 * e))
            self.grille.updateGeometry()
            self.barre_outils.setStyleSheet(self.barre_outils.styleSheet())
            self.lbl_zoom.setFixedWidth(int(46 * e))
            self.lbl_aiguille.setMinimumWidth(int(190 * e))
            self._texte_aiguille(self.lbl_aiguille.text())
            self.vue._placer_barre()
            for wdg in self.findChildren(QWidget):
                wdg.update()
        self.colonne.setFixedWidth(int(min(560, max(300, w * 0.28))))
        self.carte_verdict.setFixedSize(int(min(320, max(230, w * 0.18))), int(min(46, max(40, h * 0.042))))
        larg_col = int(min(560, max(300, w * 0.28)))
        for b in self.boutons_cmd:
            b.setMinimumHeight(40 if compact else int(min(72, max(48, h * 0.055))))
            if b.touche is not None:               # la touche du clavier seulement s'il y a la place
                b.touche.setVisible(True)
        marge = 10 if compact else 18
        self.corps.setContentsMargins(marge, marge - 2, marge, marge - 2)
        self.corps.setSpacing(marge)
        self.bloc_titre.setVisible(w >= 1750)
        self.lbl_date.setVisible(not compact)
        self.boite_mat.setFixedWidth(100 if w < 1180 else 120)
        self.boite_ref.setMinimumWidth(220 if w < 1180 else 300)
        self.boite_ref.setMaximumWidth(int(max(300, w * 0.19)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "colonne"):
            self._adapter_taille()


    def _icone_theme(self):
        sombre = theme.theme_actuel == "sombre"
        self.b_theme.setText("☀" if sombre else "☾")
        self.b_theme.setToolTip("Passer en thème clair" if sombre else "Passer en thème sombre")

    def _changer_theme(self):
        """Thème clair <-> sombre ; le choix est retenu pour le prochain lancement."""
        theme.appliquer("clair" if theme.theme_actuel == "sombre" else "sombre")
        self.reglages.setValue("theme", theme.theme_actuel)
        self.setStyleSheet(feuille_style())
        self._icone_theme()
        self._bandeau(self.texte_bandeau, self.genre_bandeau)
        cv = self.carte_verdict
        self._verdict(cv.titre, cv.detail, cv.genre, cv.grand)
        for w in self.findChildren(QWidget):
            w.update()

    def _basculer_infos(self):
        visible = not self.carte_infos.isVisible()
        self.carte_infos.setVisible(visible)
        self.b_infos.setText(("−" if visible else "＋") + "  Série / lot, remarque (facultatif)")
        if visible:
            self.ed_serie.setFocus()

    def _raccourcis(self):
        QShortcut(Qt.Key_F5, self, activated=self._controler_maintenant)
        QShortcut(Qt.Key_F2, self, activated=self._autre_prise)
        QShortcut(Qt.Key_F8, self, activated=self._signaler)
        QShortcut(Qt.Key_F9, self, activated=self._imprimer)
        QShortcut(Qt.Key_Escape, self, activated=self._nouveau)
        QShortcut(Qt.Key_PageDown, self, activated=lambda: self._aiguille(+1))
        QShortcut(Qt.Key_PageUp, self, activated=lambda: self._aiguille(-1))

    # ------------------------------------------------------------------ affichage
    def _heure(self):
        maintenant = datetime.now()
        self.lbl_heure.setText(maintenant.strftime("%H:%M:%S"))
        self.lbl_date.setText(maintenant.strftime("%d/%m/%Y"))

    def _bandeau(self, texte, couleur="pret"):
        genre = GENRE_BANDEAU.get(couleur, couleur)
        self.texte_bandeau = texte
        self.genre_bandeau = genre
        coul = ETATS[genre][1]
        self.bandeau.setText(texte)
        self.bandeau.setToolTip(texte)
        self.bandeau.setStyleSheet(f"color:{coul};")
        self.pastille.definir(coul, pulse=genre in ("pret", "alerte", "erreur"))
        self.pastille.setVisible(bool(texte))

    def _verdict(self, titre, detail, genre, grand=False):
        self._dernier_verdict = (titre, detail, genre, grand)
        self.carte_verdict.definir(genre, titre, detail, ETATS[genre][0], grand)

    def _compteurs(self):
        lignes = self.journal.lire()
        ok = sum(1 for l in lignes if l.get("verdict") == "OK")
        self.compteurs.definir(ok, len(lignes) - ok)

    def _boutons(self):
        a_resultat = self.resultat is not None
        self.b_autre.setEnabled(bool(self.reference) and self.etat in ("resultat", "pret"))
        self.b_controler.setEnabled(bool(self.reference) and self.etat != "controle"
                                    and not self._attente_operateur())
        self.b_signaler.setEnabled(bool(self.dernier_ctrl) and self.etat in ("resultat", "pret"))
        self.b_signaler.libelle.setText("⚑ Annuler" if self.dernier_ctrl and self.dernier_ctrl.get("corrige")
                                        else "⚑ Signaler erreur")
        reimprimer = bool(self.dernier_faisceau) and not self.a_valider
        self.b_imprimer.setEnabled(reimprimer)
        self.b_imprimer.libelle.setText("Réimprimer l'étiquette" if reimprimer and self.et_auto
                                        else "Imprimer l'étiquette")
        self.b_prec.setEnabled(a_resultat and self.etat == "resultat")
        self.b_suiv.setEnabled(a_resultat and self.etat == "resultat")
        if self.attente_sup:
            for b in (self.b_controler, self.b_autre, self.b_imprimer):
                b.setEnabled(False)

    def _texte_aiguille(self, texte="", couleur=""):
        self.lbl_aiguille.setText(texte)
        self.lbl_aiguille.setStyleSheet(f"font-size:{round(13 * theme.echelle)}px; font-weight:700; "
                                        f"color:{couleur or '#cbd5e1'};")

    def _etapes(self, n):
        self.etapes.definir(n)

    def _vider_aiguilles(self, texte="Les aiguilles s'afficheront ici après le contrôle"):
        self.grille.vide = texte
        self.grille.definir([])
        self.vue.entourer()
        self.lbl_info_aig.setText("")

    def _etat_attente(self):
        self._fermer_faisceau()
        self.etat = "attente"
        self.saisie = ""
        self.a_valider = False
        self.dernier_ctrl = None
        self._surligner()
        self.ed_ref.clear()
        self.reference = ""
        self.resultat = None
        self.mal_place = ""
        self.vue.afficher_alerte()
        self.vue.definir_etiquette("EN DIRECT", COULEURS["rouge_vif"], clignote=True)
        self._etapes(1)
        self._bandeau("", "attente")
        self._verdict("Scan", "", "attente")
        self._maj_faisceau()
        self._texte_aiguille()
        self._vider_aiguilles()
        self._boutons()
        if self.ref_auto:
            self._passer_ref_auto()

    def _passer_ref_auto(self):
        """Pas de référence à scanner : on part directement sur la référence automatique."""
        self.ed_ref.setText(self.ref_auto)
        self.reference = self.ref_auto
        self._nouveau_faisceau(self.ref_auto, "")
        self.num_controle += 1
        self.prise = 1
        self.id_ligne = None
        self.ed_serie.clear(); self.ed_rem.clear()
        self._etat_pret()

    def _etat_pret(self, mal_place=""):
        self.etat = "pret"
        self.resultat = None
        self.idx_aiguille = -1
        self.mal_place = mal_place
        self._texte_aiguille()
        self._etapes(2)
        params = self.refs.params(self.reference)
        nb = params.get("nb_aiguilles", "?")
        self._vider_aiguilles(f"{nb} aiguilles attendues")
        self.vue.definir_etiquette("EN DIRECT", COULEURS["rouge_vif"], clignote=True)
        num = f" {self.fx['courant']}/{self.fx['n']}" if self.fx else ""
        self.vue.afficher_alerte("PLACEZ LE CONNECTEUR CORRECTEMENT" if mal_place else "")
        self._bandeau("", "pret")
        if mal_place:
            self._verdict("Mal placé", "", "alerte")
        else:
            self._verdict(f"Connecteur{num}", "" if self.chk_auto.isChecked() else "7" if self.pose_vu else "Posez", "pret")
        if self.camera_dispo is False:
            self._verdict("Caméra absente", AIDE_CAMERA, "erreur")
        if not mal_place:
            self.vue.vue_entiere()
        self._boutons()
        self._maj_faisceau()

    # ------------------------------------------------------------------ faisceau
    def _nouveau_faisceau(self, reference, compteur, etiquette=""):
        self._fermer_faisceau()
        self.pose_vu = False
        self.presence.oublier()
        self.dernier_faisceau = None      # l'étiquette précédente n'est plus imprimable
        n = self.refs.params(reference).get("nb_connecteurs", self.nb_connecteurs)
        nom = propre(reference) + "_" + (propre(compteur) or datetime.now().strftime("%Y%m%d_%H%M%S"))
        self.fx = cycle.nouveau_faisceau(reference, compteur, etiquette, n, nom)
        self._maj_faisceau()

    def _faisceau_fini(self):
        return cycle.termine(self.fx)

    def _nom_faisceau(self):
        if not self.fx:
            return self.reference
        return f"{self.fx['reference']}" + (f"  n°{self.fx['compteur']}" if self.fx["compteur"] else "")

    def _connecteur_suivant(self):
        self.fx["courant"] = min(self.fx["n"], self.fx["courant"] + 1)
        self.num_controle += 1
        self.prise = 1
        self.id_ligne = None
        self.ed_serie.clear(); self.ed_rem.clear()
        self.pose_vu = False
        self.presence.oublier()
        self._etat_pret()

    def _fermer_faisceau(self):
        """Faisceau abandonné avant la fin (nouvelle étiquette, Nouveau) : noté INCOMPLET au journal."""
        fx, self.fx = self.fx, None
        if fx and fx["verdicts"] and fx["id_ligne"] is None:
            self._enregistrer_faisceau(fx, "INCOMPLET")

    def _enregistrer_faisceau(self, fx, verdict):
        v = fx["verdicts"]
        # seule une étiquette de faisceau OK peut être imprimée : un faisceau NOK n'a pas d'étiquette
        self.dernier_faisceau = dict(fx, verdicts=dict(v), verdict="OK", matricule=self.ed_mat.text().strip(),
                                     equipe=self.ed_eq.text().strip()) if verdict == "OK" else None
        fx["id_ligne"] = self.journal.faisceau(dict(
            matricule=self.ed_mat.text().strip(), equipe=self.ed_eq.text().strip(),
            poste=self.nom_poste, reference=fx["reference"], compteur=fx["compteur"],
            etiquette=fx["etiquette"], nb_connecteurs=fx["n"],
            nb_ok=sum(1 for x in v.values() if x), nb_nok=sum(1 for x in v.values() if not x), verdict=verdict,
            connecteurs_nok=", ".join(f"n°{k}" for k in sorted(v) if not v[k]),
            corriges=", ".join(f"n°{k} (caméra {'OK' if c else 'NOK'}, autorisé par {fx.get('autorise', {}).get(k, '?')})"
                               for k, c in sorted(fx["corriges"].items()))),
            fx["id_ligne"])
        try:
            self.archive.resume_faisceau(fx["dossier"], [
                f"Faisceau : {verdict}", f"Référence : {fx['reference']}", f"Compteur : {fx['compteur']}",
                f"Étiquette lue : {fx['etiquette']}", f"Date : {datetime.now():%d/%m/%Y %H:%M:%S}",
                f"Poste : {self.nom_poste}", f"Matricule : {self.ed_mat.text().strip()}",
                f"Équipe : {self.ed_eq.text().strip()}"]
                + [f"Connecteur {k} : {'OK' if v[k] else 'NOK'}"
                   + (f" (corrigé par opérateur, caméra {'OK' if fx['corriges'][k] else 'NOK'})"
                      if k in fx["corriges"] else "") for k in sorted(v)])
        except OSError as e:
            print("Résumé du faisceau non écrit :", e)
        QTimer.singleShot(0, self._excel)       # après l'écriture du dernier contrôle au journal

    def _imprimer(self, *_):
        """Imprime l'étiquette du dernier faisceau terminé (référence, compteur, code-barres, verdict)."""
        if self.attente_sup:
            return
        if self.test_lecteur:
            self._bandeau("Test lecteur : impression coupée", "alerte")
            return
        if self.a_valider:
            self._bandeau("7 = valider", "alerte")
            return
        fx = self.dernier_faisceau
        if fx and not fx["compteur"]:
            self._bandeau("Pas d'étiquette", "alerte")
            return
        if not fx:
            self._bandeau("Pas d'étiquette : faisceau non OK", "alerte")
            return
        try:
            d = etiq.donnees_faisceau(fx, fx["verdict"], self.nom_poste, self.et_suffixe, self.et_prefixe)
            img = etiq.dessiner(d, self.et_largeur, self.et_hauteur, self.et_code, self.cfg.get("etiquette"))
            cible = etiq.imprimer(img, self.et_largeur, self.et_hauteur, self.et_imprimante)
        except Exception as e:
            self._bandeau(f"Impression impossible : {e}", "erreur")
            return
        self._bandeau("Étiquette imprimée  ·  9 = réimprimer", "ok" if fx["verdict"] == "OK" else "nok")

    def _maj_faisceau(self):
        fx = self.fx
        if not fx:
            self.vue_fx.definir(0, 0, {})
            self.lbl_info_fx.setText("")
            self.lbl_fx.setText("")
            return
        self.vue_fx.definir(fx["n"], 0 if self._faisceau_fini() and self.etat == "resultat" else fx["courant"],
                            fx["verdicts"])
        self.lbl_info_fx.setText(f"{len(fx['verdicts'])}/{fx['n']}")
        nok = cycle.connecteurs_nok(fx)
        if self._faisceau_fini():
            etat = "FAISCEAU NOK" if nok else "FAISCEAU OK"
        else:
            etat = f"connecteur {fx['courant']} sur {fx['n']}"
        self.lbl_fx.setText(f"{self._nom_faisceau()}  ·  {etat}"
                            + (f"  ·  NOK : {', '.join(f'n°{k}' for k in nok)}" if nok else ""))

    # ------------------------------------------------------------------ actions
    def eventFilter(self, obj, e):
        """Clavier du poste : la douchette et un pavé numérique (chiffres + Échap).
        Toutes les touches sont lues ici. Une rafale de 8 caractères ou plus est l'étiquette
        du faisceau ; sinon chaque chiffre est une saisie (matricule, équipe) ou une commande."""
        if e.type() != e.KeyPress or obj is not (QApplication.focusWidget() or self) or obj.window() is not self:
            return False
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
            self._fin_de_rafale()
            return True
        c = e.text()
        if not c or not c.isprintable():
            return False                        # Échap, F1-F12... : raccourcis
        if not e.isAutoRepeat():                # une touche maintenue ne compte qu'une fois
            self._rafale += c
            self._minuterie_scan.start(120)     # la douchette envoie ses caractères bien plus vite
        return True

    def _fin_de_rafale(self):
        self._minuterie_scan.stop()
        texte, self._rafale = self._rafale, ""
        if len(texte) >= 8 and (self.attente_sup or superviseurs.est_code(texte)):
            self._scan_superviseur(texte)       # un QR superviseur n'est jamais pris pour une étiquette
            return
        if len(texte) >= 8:
            self.ed_ref.setText(texte.strip())
            self._sur_scan()
            return
        for c in texte:
            self._touche(c)

    def _touche(self, c):
        """Un chiffre du pavé numérique."""
        if c not in "0123456789":
            return
        if self.attente_sup:                    # seule la touche 4 (annuler) reste active
            if c == "4":
                self._signaler()
            return
        if self.saisie == "matricule":
            self.ed_mat.setText(self.ed_mat.text() + c)
            if len(self.ed_mat.text()) >= self.matricule_chiffres:
                self.saisie = "equipe"
            self._afficher_saisie()
        elif self.saisie == "equipe":
            if c in EQUIPES:
                self.ed_eq.setText(EQUIPES[c])
                self.saisie = ""
                self._demarrer_faisceau(*self.attente_saisie)
        else:
            action = {"7": self.b_controler, "8": self.b_autre, "9": self.b_imprimer, "4": self.b_signaler}.get(c)
            if action is not None:
                if action.isEnabled():
                    action.click()
                elif c == "9":
                    self._imprimer()            # affiche pourquoi l'étiquette ne s'imprime pas
            elif c == "1":
                self._aiguille(-1)
            elif c == "3":
                self._aiguille(+1)
            elif c == "2":
                self._vue_entiere()
            elif c == "0":
                self.chk_auto.setChecked(not self.chk_auto.isChecked())

    # ------------------------------------------------------------------ saisie de l'opérateur
    def _demander_operateur(self, ref, compteur, brut):
        """Après le scan : matricule puis équipe, avant de commencer le faisceau."""
        if self.etat == "controle":
            self._annuler()
        self._fermer_faisceau()                 # avant d'effacer : garde l'ancien opérateur
        self.attente_saisie = (ref, compteur, brut)
        self.saisie = "matricule"
        self.etat = "saisie"
        self.reference = ""
        self.resultat = None
        self.dernier_faisceau = None
        self.ed_mat.clear(); self.ed_eq.clear()
        self.ed_ref.setText(f"{ref}  {compteur}".strip())
        self.vue.afficher_alerte()
        self.vue.definir_etiquette("EN DIRECT", COULEURS["rouge_vif"], clignote=True)
        self._texte_aiguille()
        self._vider_aiguilles()
        self._maj_faisceau()
        self._boutons()
        self._afficher_saisie()

    def _surligner(self, champ=None):
        """Matricule et équipe sont inactifs, sauf celui dont c'est le tour (encadré)."""
        for boite in (self.boite_mat, self.boite_eq):
            actif = champ is not None and champ.parentWidget() is boite
            boite.setEnabled(actif)
            boite.setProperty("actif", "true" if actif else "false")
            boite.style().unpolish(boite); boite.style().polish(boite)

    def _afficher_saisie(self):
        self._surligner(self.ed_mat if self.saisie == "matricule" else self.ed_eq)
        titre = "Matricule" if self.saisie == "matricule" else "Équipe"
        self._verdict(titre, "", "alerte")
        self._bandeau("", "alerte")

    def _matricule_ok(self, prendre_focus=True):
        """Matricule et équipe saisis ? (gardés d'un faisceau à l'autre)"""
        if not self.avec_matricule:
            return True
        for champ, titre, texte in ((self.ed_mat, "Matricule", ""),
                                    (self.ed_eq, "Équipe", "")):
            if not champ.text().strip():
                self._verdict(titre, texte, "alerte")
                return False
        return True

    def _sur_scan(self):
        brut = self.ed_ref.text().strip()
        ref, compteur = decouper_etiquette(brut, [k for k in self.refs.data if k != "defaut"])
        if not ref:
            return
        if self.a_valider:              # d'abord valider le faisceau terminé
            self._bandeau("7 = valider", "alerte")
            return
        self._log(f"scan {brut}")
        if self.avec_matricule and not self.operateur_fixe:
            self._demander_operateur(ref, compteur, brut)
        else:
            self._demarrer_faisceau(ref, compteur, brut)

    def _demarrer_faisceau(self, ref, compteur, brut):
        if not self._matricule_ok():
            return
        self.ed_ref.setText(f"{ref}  {compteur}".strip())
        self._surligner()
        if self.etat == "controle":     # nouvelle référence : la demande en cours est abandonnée
            self._annuler()
        self.reference = ref
        self._nouveau_faisceau(ref, compteur, brut)
        self.num_controle += 1
        self.prise = 1
        self.id_ligne = None
        self.ed_serie.clear(); self.ed_rem.clear()
        self._etat_pret()                  # mode manuel : la photo est prise avec la touche 7

    def _autre_prise(self):
        if not self.reference or self.etat == "controle" or self.attente_sup:
            return
        fx = self.fx
        if fx and self.etat == "pret" and fx["courant"] not in fx["verdicts"] and fx["courant"] > 1:
            fx["courant"] -= 1          # suivant pas encore contrôlé : on reprend le précédent
        if self.a_valider:
            self.dernier_faisceau = None
        self._log("autre prise")
        self.prise += 1
        self.id_ligne = None
        self._etat_pret()

    def _attente_operateur(self):
        if self.chk_auto.isChecked() or not self.camera_dispo:
            return ""
        return cycle.attente_operateur(self.etat, self.fx, self.pose_vu)

    def _controler_maintenant(self):
        if self.attente_sup or self.etat in ("attente", "saisie"):     # rien sans étiquette ni opérateur
            return
        if self.a_valider and self.etat == "resultat":
            self._valider_faisceau()
            return
        attente = self._attente_operateur()
        if attente:                                  # manuel : retirer, puis poser ; 7 ne fait rien avancer
            self._bandeau(attente, "alerte")
            return
        if self.etat == "resultat":
            if self.fx and not self._faisceau_fini():
                self._connecteur_suivant()
            else:                                    # même connecteur : nouvelle prise
                self.prise += 1
                self.id_ligne = None
        if self.etat != "controle" and self._matricule_ok():
            self._lancer(auto=False)

    def _lancer(self, auto):
        if not self._matricule_ok(prendre_focus=not auto):
            return
        if not self.camera_dispo or not self.acq.isRunning():
            self.etat = "pret"
            self._verdict("Caméra absente", AIDE_CAMERA, "erreur")
            self._bandeau("Caméra absente", "erreur")
            self._boutons()
            return
        self.etat = "controle"
        self.jeton += 1
        self.dernier_essai = time.monotonic()
        self._etapes(3)
        self._verdict("Contrôle…", "", "controle")
        self.vue.definir_etiquette("ANALYSE…", COULEURS["accent"], clignote=True, balayage=True)
        self._vider_aiguilles("Mesure des aiguilles…")
        self._boutons()
        self.scene_controlee = self.vignette
        fx = self.fx
        self.acq.demander_controle(self.reference, auto=auto, jeton=self.jeton,
                                   matricule=self.ed_mat.text().strip(),
                                   faisceau=dict(compteur=fx["compteur"], connecteur=fx["courant"],
                                                 dossier=fx["dossier"]) if fx else None)
        self.minuterie.start(int(self.delai_controle_s * 1000))

    def _annuler(self):
        """Abandonne le contrôle en cours : sa réponse, si elle arrive, sera ignorée."""
        self.jeton += 1
        self.minuterie.stop()
        self.etat = "pret" if self.reference else "attente"

    def _sans_reponse(self):
        if self.etat != "controle":
            return
        self._annuler()
        self._verdict("ERREUR", f"Pas de réponse après {self.delai_controle_s:g} s. "
                      "Vérifiez la caméra puis réessayez (7).", "erreur")
        self._bandeau("Contrôle abandonné", "erreur")
        self._boutons()

    def _nouveau(self):
        self._rafale = ""
        if self.attente_sup:
            self._annuler_autorisation("Autorisation annulée")
            return
        if self.a_valider:
            self._bandeau("7 = valider", "alerte")
            return
        self._log("Échap")
        if self.saisie == "equipe" or (self.saisie == "matricule" and self.ed_mat.text()):
            self.saisie = "matricule"           # Échap pendant la saisie : on recommence le matricule
            self.ed_mat.clear()
            self._afficher_saisie()
            return
        if self.etat == "controle":
            self._annuler()
        self.ed_ref.clear(); self.ed_serie.clear(); self.ed_rem.clear()
        self.vue.vue_entiere()
        self._etat_attente()

    def _signaler(self):
        """Touche 4 : demande à changer le verdict du dernier connecteur. Rien ne change tant qu'un
        superviseur n'a pas scanné son QR (une autorisation = une seule correction)."""
        if self.attente_sup:
            self._annuler_autorisation("Autorisation annulée")
            return
        d = self.dernier_ctrl
        if self.etat not in ("resultat", "pret") or not d:
            return
        if not superviseurs.charger(self.fichier_superviseurs):
            self._bandeau("Aucun superviseur enregistré", "erreur")
            return
        self.attente_sup = True
        avant = self._dernier_verdict
        self._verdict("QR superviseur", f"n°{d['courant']}\n4 = annuler" if d["courant"] else "4 = annuler", "alerte")
        self._dernier_verdict = avant           # à remettre après l'autorisation ou l'annulation
        self._bandeau("Appelez un superviseur", "alerte")
        self._log("autorisation demandée")
        self._minuterie_sup.start(int(self.delai_superviseur_s * 1000))
        self._boutons()

    def _fin_autorisation(self):
        self.attente_sup = False
        self._minuterie_sup.stop()
        if self._dernier_verdict:
            self._verdict(*self._dernier_verdict)

    def _annuler_autorisation(self, message):
        if not self.attente_sup:
            return
        self._fin_autorisation()
        self._log(message.lower())
        self._bandeau(message, "alerte")
        self._boutons()

    def _scan_superviseur(self, texte):
        if not self.attente_sup:
            self._bandeau("Appuyez d'abord sur 4", "alerte")
            return
        nom = superviseurs.reconnaitre(texte, self.fichier_superviseurs)
        if not nom:
            self._bandeau("QR non autorisé", "erreur")
            self._log("QR non autorisé")
            return
        self._fin_autorisation()
        self._appliquer_correction(nom)

    def _appliquer_correction(self, superviseur):
        """Inverse le verdict de la caméra (NOK -> OK s'il n'y a pas de pliage, OK -> NOK s'il y en a
        un) ou annule la correction. La caméra, la correction, l'opérateur et le superviseur sont notés
        au journal ; la photo est copiée dans resultats\\a_verifier\\."""
        d = self.dernier_ctrl
        if self.etat not in ("resultat", "pret") or not d:
            return
        corriger = not d.get("corrige")
        camera = "OK" if d["ok"] else "NOK"
        final = (not d["ok"]) if corriger else d["ok"]
        texte = "OK" if final else "NOK"
        if corriger:
            r = d["r"]
            dest = self.dossier_resultats / "a_verifier" / datetime.now().strftime("%Y-%m-%d")
            try:
                dest.mkdir(parents=True, exist_ok=True)
                annote = str(r["fichier"])
                for f in (annote, r.get("fichier_brut", ""), annote.replace("_annote.jpg", ".json")):
                    if f and os.path.exists(f):
                        shutil.copy2(f, dest)
            except Exception as e:
                print("Copie impossible :", e)
        d["corrige"] = corriger
        note = (f"{'corrigé' if corriger else 'correction annulée'} par opérateur "
                f"{self.ed_mat.text().strip()}").strip()
        if d["id"]:
            self.journal.modifier(d["id"], verdict=texte, verdict_camera=camera, correction=note,
                                  superviseur=superviseur)
        self._log(f"{note}, autorisé par {superviseur} : connecteur {d['courant']}, caméra {camera}, final {texte}")
        fx = self.fx
        if fx:
            k = d["courant"]
            cycle.corriger(fx, k, d["ok"], corriger)
            fx.setdefault("autorise", {})[k] = superviseur
            if self._faisceau_fini():
                nok = cycle.connecteurs_nok(fx)
                mauvais = bool(nok) or self.test_lecteur
                self._enregistrer_faisceau(fx, "NOK" if mauvais else "OK")
                self._verdict("FAISCEAU NOK" if mauvais else "FAISCEAU OK",
                              (", ".join(f"n°{n}" for n in nok) if nok else "corrigé opérateur" if fx["corriges"]
                               else "") + "\n7 = valider", "nok" if mauvais else "ok", grand=True)
            elif self.etat == "resultat":
                self._verdict(texte, f"{k}/{fx['n']}{' corrigé' if corriger else ''}\nRetirez",
                              "ok" if final else "nok", grand=True)
            self._maj_faisceau()
        if self.etat == "resultat" and corriger:
            self.vue.definir_etiquette(f"CORRIGÉ PAR OPÉRATEUR  ·  {texte}",
                                       COULEURS["vert_vif"] if final else COULEURS["rouge_vif"])
        num = f"n°{d['courant']} " if fx else ""
        self._bandeau(f"{num}corrigé par opérateur : {texte}" if corriger else f"{num}correction annulée : {texte}",
                      "alerte")
        self._compteurs()
        self._boutons()
        self._excel()

    def _enregistrer_champs(self):
        if self.id_ligne and self.journal.modifier(self.id_ligne, serie_lot=self.ed_serie.text().strip(),
                                                   remarque=self.ed_rem.text().strip()):
            self._bandeau(self.texte_bandeau.split("  ·  remarque")[0] + "  ·  remarque enregistrée", "pret")

    def _excel(self):
        """Met à jour l'Excel du jour (resultats\\excel) en arrière-plan : l'écran ne se fige pas."""
        self._excel_a_faire = True
        if self._fil_excel and self._fil_excel.is_alive():
            return                              # le fil en cours repassera
        self._fil_excel = threading.Thread(target=self._ecrire_excel, daemon=True)
        self._fil_excel.start()

    def _ecrire_excel(self):
        while self._excel_a_faire:
            self._excel_a_faire = False
            try:
                self.journal.exporter_excel()
            except Exception as e:              # le journal CSV reste complet
                print("Excel non créé :", e)

    def _vue_entiere(self):
        self.idx_aiguille = -1
        if self.etat == "resultat":
            self._texte_aiguille("◀ ▶  voir chaque aiguille")
            self.grille.choisir(-1)
        self.vue.entourer()
        self.vue.vue_entiere()

    def _aiguille(self, pas):
        if self.etat != "resultat" or not self.resultat:
            return
        aig = self.resultat["res"].aiguilles
        if not aig:
            return
        self._aller_aiguille((self.idx_aiguille + pas) % len(aig))

    def _aller_aiguille(self, i):
        """Zoom animé sur l'aiguille n° i+1 (clic sur sa pastille ou ◀ ▶)."""
        if self.etat != "resultat" or not self.resultat:
            return
        aig = self.resultat["res"].aiguilles
        if not 0 <= i < len(aig):
            return
        self.idx_aiguille = i
        a = aig[i]
        h, w = self.resultat["annotee"].shape[:2]
        x = (a.base[0] + a.pointe[0]) / 2
        y = (a.base[1] + a.pointe[1]) / 2
        self.vue.centrer(x / w, y / h, max(self.vue.zoom, ZOOM_AIGUILLE))
        self.vue.entourer(x / w, y / h, COULEURS["rouge_vif"] if a.nok else COULEURS["vert_vif"])
        self.grille.choisir(i)
        etat = "NOK" if a.nok else "OK"
        self._texte_aiguille(f"Aiguille {self.idx_aiguille + 1}/{len(aig)} · {a.angle_deg:.1f}° {etat}".replace(".", ","),
                             "#f87171" if a.nok else "#4ade80")

    # ------------------------------------------------------------------ signaux du fil caméra
    def _sur_camera(self, ok, message):
        self.camera_dispo = ok
        self.message_camera = message
        if not ok:
            if self.etat == "controle":
                self._annuler()
                self._boutons()
            print("Caméra :", message)
            self.vue.afficher_message("Caméra absente\n\n" + AIDE_CAMERA)
            self._bandeau("Caméra absente", "erreur")
            self._verdict("Caméra absente", AIDE_CAMERA, "erreur")

    def _sur_image_live(self, image, nettete, pose):
        self.net_live = nettete
        g = cv2.cvtColor(cv2.resize(image, (160, int(160 * image.shape[0] / image.shape[1]))), cv2.COLOR_BGR2GRAY)
        self.vignette = cv2.GaussianBlur(g, (5, 5), 0)
        if self.etat in ("attente", "pret"):
            self.vue.afficher(image)
        auto = self.chk_auto.isChecked()
        if self.attente_sup:                        # rien n'avance pendant qu'on attend le superviseur
            return
        if self.etat == "resultat":
            if self.a_valider or not self.fx:       # faisceau terminé : on attend la touche 7
                return
            self._verifier_presence(pose=True)      # attendre que le connecteur soit retiré
            if not auto and self._scene_nouvelle():
                self.vue.afficher(image)
            return
        if not auto:
            if self.etat == "pret" and self.fx:     # 7 permis seulement quand le connecteur est posé
                self._verifier_presence(pose)
            return
        if not (pose and self.camera_dispo) or self.etat != "pret":
            return
        # connecteur posé : contrôle ; mal placé : nouvel essai dès qu'il bouge, sinon toutes les 2 s
        reessai = self.mal_place and time.monotonic() - self.dernier_essai >= self.reessai_s
        if self._scene_nouvelle() or reessai:
            self._lancer(auto=True)

    def _verifier_presence(self, pose):
        """Demande au modèle combien d'aiguilles sont visibles (au plus toutes les 0,8 s)."""
        t = time.monotonic()
        if pose and self.camera_dispo and t - self._t_verif >= 0.8:
            self._t_verif = t
            self.acq.demander_verification(self.reference, self.jeton)

    def _sur_presence(self, nb, jeton):
        """Retrait : deux vérifications de suite presque sans aiguille. Posé : au moins la moitié."""
        if jeton != self.jeton or self.a_valider or not self.fx or self.attente_sup:
            return
        attendu = int(self.refs.params(self.reference).get("nb_aiguilles") or 0)
        if self.etat == "resultat":
            if not self.presence.retrait(nb, attendu):
                return
            self._log(f"retrait vu ({nb} aiguilles), connecteur suivant")
            self._connecteur_suivant()
            self.scene_controlee = self.vignette    # en automatique : photo quand un connecteur est reposé
        elif self.etat == "pret" and not self.chk_auto.isChecked():
            pose = self.presence.pose(nb, attendu, self.pose_vu)
            if pose == self.pose_vu:
                return
            self.pose_vu = pose
            self._log("connecteur posé" if pose else "connecteur retiré")
            self._etat_pret()

    def _valider_faisceau(self):
        """Touche 7 après le dernier connecteur : le faisceau est clos, puis imprimé s'il est OK."""
        self.a_valider = False
        self._log("faisceau validé")
        imprimer = self.et_auto and bool(self.dernier_faisceau)
        self._etat_attente()
        if imprimer:
            self._imprimer()

    def _log(self, texte):
        """Journal des événements du poste : resultats\\interface\\evenements_AAAA-MM-JJ.log"""
        fx = f"  [{self.fx['reference']} {self.fx['compteur']} {self.fx['courant']}/{self.fx['n']}]" if self.fx else ""
        try:
            self.journal.dossier.mkdir(parents=True, exist_ok=True)
            with open(self.journal.dossier / f"evenements_{datetime.now():%Y-%m-%d}.log", "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%H:%M:%S}  {texte}{fx}\n")
        except OSError as e:
            print("Événement non noté :", e)

    def _scene_nouvelle(self):
        """Vrai si l'image a changé depuis la dernière photo contrôlée (connecteur changé ou reposé)."""
        if self.scene_controlee is None or self.vignette is None:
            return True
        if self.scene_controlee.shape != self.vignette.shape:
            return True
        ecart = cv2.absdiff(self.scene_controlee, self.vignette)
        # changement d'ensemble, ou net sur une partie de l'image (petit connecteur sur fond fixe)
        return float(ecart.mean()) > self.seuil_changement or float((ecart > 25).mean()) > self.part_changee

    def _sur_vide(self, reference, jeton):
        # contrôle auto sans aucune aiguille : pas de connecteur, on attend qu'il soit posé
        if jeton != self.jeton or self.etat != "controle":
            return
        self.minuterie.stop()
        self.pose_vu = False
        self._etat_pret()

    def _sur_mal_place(self, raison, jeton):
        if jeton != self.jeton or self.etat != "controle":
            return
        self.minuterie.stop()
        self._etat_pret(mal_place=raison)

    def _sur_erreur(self, message, jeton):
        if jeton != self.jeton:
            return                      # demande déjà annulée
        self.minuterie.stop()
        self.etat = "pret" if self.reference else "attente"
        self._verdict("Erreur", message, "erreur")
        self._bandeau("Erreur pendant le contrôle", "erreur")
        self.vue.definir_etiquette("EN DIRECT", COULEURS["rouge_vif"], clignote=True)
        self._boutons()

    def _sur_resultat(self, r):
        if r.get("jeton") != self.jeton or self.etat != "controle":
            return                      # demande annulée (Nouveau, autre référence...)
        self.minuterie.stop()
        reste = self.duree_scan_s - (time.monotonic() - self.dernier_essai)
        if reste > 0.01:                # laisser voir le balayage avant le verdict
            QTimer.singleShot(int(reste * 1000) + 1, lambda: self._sur_resultat(r))
            return
        self.etat = "resultat"
        self.resultat = r
        self.idx_aiguille = -1
        res = r["res"]
        nette = r["nettete"] >= self.seuil_nette
        angle_max = max((a.angle_deg for a in res.aiguilles), default=0.0)
        self.vue.afficher(r["annotee"], fondu=True)
        self.vue.vue_entiere(anime=False)
        self.vue.entourer()
        fx = self.fx
        self._t_verif = time.monotonic()
        self.presence.oublier()
        if fx:
            cycle.noter(fx, res.ok)
            self.a_valider = self._faisceau_fini()
        num = f"{fx['courant']}/{fx['n']}" if fx else ""
        if fx and self._faisceau_fini():
            # dernier connecteur : verdict du faisceau entier (NOK dès qu'un connecteur est NOK)
            nok = cycle.connecteurs_nok(fx)
            mauvais = bool(nok) or self.test_lecteur
            self._enregistrer_faisceau(fx, "NOK" if mauvais else "OK")
            self._verdict("FAISCEAU NOK" if mauvais else "FAISCEAU OK",
                          (", ".join(f"n°{k}" for k in nok) + "\n" if nok else "TEST\n" if self.test_lecteur else "")
                          + ("corrigé opérateur\n" if fx["corriges"] and not nok else "") + "7 = valider",
                          "nok" if mauvais else "ok", grand=True)
        else:
            self._verdict("OK" if res.ok else "NOK", f"{num}\nRetirez" if fx else num, "ok" if res.ok else "nok", grand=True)
        self.vue.definir_etiquette(f"PHOTO CONTRÔLÉE  ·  {'OK' if res.ok else 'NOK'}",
                                   COULEURS["vert_vif"] if res.ok else COULEURS["rouge_vif"])
        h, w = r["annotee"].shape[:2]
        self.vue.reveler([((a.base[0] + a.pointe[0]) / 2 / w, (a.base[1] + a.pointe[1]) / 2 / h, not a.nok)
                          for a in res.aiguilles])
        self.grille.definir([(a.angle_deg, a.nok) for a in res.aiguilles])
        self.lbl_info_aig.setText(f"{len(res.aiguilles)} vues  ·  {res.nb_nok} NOK"
                                  .replace(".", ","))
        self._bandeau("" if nette else "Image floue", "alerte" if not nette else "pret")
        self._texte_aiguille("◀ ▶  voir chaque aiguille")
        self.vue.afficher_alerte()
        self.mal_place = ""
        self.precedent = f"{r['reference']} {'OK' if res.ok else 'NOK'}"
        self._etapes(4)
        self.id_ligne = self.journal.ajouter(dict(
            poste=self.nom_poste, matricule=self.ed_mat.text().strip(), equipe=self.ed_eq.text().strip(),
            reference=r["reference"],
            compteur=fx["compteur"] if fx else "", etiquette=fx["etiquette"] if fx else "", connecteur=f"{fx['courant']}/{fx['n']}" if fx else "",
            controle_n=self.num_controle, prise=self.prise, serie_lot=self.ed_serie.text().strip(),
            remarque=self.ed_rem.text().strip(), verdict="OK" if res.ok else "NOK",
            verdict_camera="OK" if res.ok else "NOK", motif=res.motif,
            nb_aiguilles=len(res.aiguilles), nb_nok=res.nb_nok, nb_manquantes=res.nb_manquantes,
            angle_max_deg=f"{angle_max:.2f}", seuil_deg=res.seuils_texte, nettete=f"{r['nettete']:.0f}",
            aiguilles_defaut=", ".join(f"n°{i} ({a.angle_deg:.1f}°)".replace(".", ",")
                                       for i, a in enumerate(res.aiguilles, 1) if a.nok),
            image_annotee=r["fichier"], image_brute=r.get("fichier_brut", "")))
        self.dernier_ctrl = dict(r=r, id=self.id_ligne, courant=fx["courant"] if fx else 0, ok=bool(res.ok))
        self._log(f"verdict {'OK' if res.ok else 'NOK'}")
        self._compteurs()
        self._maj_faisceau()
        self._boutons()
    def closeEvent(self, e):
        self.acq.arreter()
        self._fermer_faisceau()                 # faisceau en cours : noté incomplet
        if self.journal.lire():
            self._excel()
        if self._fil_excel:
            self._fil_excel.join(60)
        super().closeEvent(e)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Interface du poste de contrôle des aiguilles")
    ap.add_argument("--simulation", help="dossier d'images à la place de la caméra")
    ap.add_argument("--points", help="JSON de points (démo sans modèle IA)")
    ap.add_argument("--reference", help="référence pré-remplie")
    ap.add_argument("--matricule", help="matricule pré-rempli")
    ap.add_argument("--equipe", help="équipe pré-remplie")
    ap.add_argument("--fenetre", action="store_true", help="ne pas ouvrir en plein écran")
    ap.add_argument("--pause", type=float, default=0.0,
                    help="simulation : secondes pendant lesquelles chaque photo reste « posée »")
    ap.add_argument("--theme", choices=["sombre", "clair"], help="thème de l'écran (sinon le dernier choisi)")
    ap.add_argument("--essai", action="store_true",
                    help="archiver dans resultats_essai\\ au lieu de resultats\\")
    ap.add_argument("--etiquette", help="texte scanné à valider dès l'ouverture")
    ap.add_argument("--test-lecteur", action="store_true", help="aucune impression, faisceau forcé NOK")
    a = ap.parse_args(argv)

    # Écrans à 125 % / 150 % : garder l'échelle exacte de Windows (sinon Qt arrondit à 200 %)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    if hasattr(QGuiApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv[:1])
    app.setFont(QFont("Segoe UI", 10))
    f = Fenetre(a)
    if a.matricule:
        f.ed_mat.setText(a.matricule)
    if a.equipe or (a.essai and a.matricule):
        f.ed_eq.setText(a.equipe or "A")
    if a.fenetre:
        f.resize(1400, 860); f.show()
    else:
        f.showMaximized()
    if a.test_lecteur:
        f.ref_auto = ""
        f.setWindowTitle("TEST LECTEUR - aucune impression")
    if a.etiquette:
        def scanner():
            f.ed_ref.setText(a.etiquette)
            f._sur_scan()
        QTimer.singleShot(1500, scanner)
    elif a.essai and a.matricule and a.reference:
        # mode essai : la référence pré-remplie est validée tout de suite (comme un scan)
        QTimer.singleShot(1500, f._sur_scan)
    return app.exec_()

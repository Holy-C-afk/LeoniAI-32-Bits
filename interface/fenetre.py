"""Fenêtre principale du poste de contrôle des aiguilles.

Déroulement pour l'opérateur :
  1. Matricule (une fois en début de poste).
  2. Scanner la référence du connecteur (la douchette tape le code + Entrée).
  3. Poser le connecteur : dès que l'image est immobile, la photo est prise et
     contrôlée (ou bouton Contrôler / F5).
  4. Verdict OK / NOK en grand, image annotée (vert = droite, rouge = inclinée).
  5. Connecteur suivant : scanner sa référence. Même connecteur reposé : « Autre prise ».

Disposition : en-tête (titre, matricule, référence), bandeau d'état, puis
l'image à gauche (avec sa barre de zoom) et le panneau de commande à droite.
Tout est en layouts : la fenêtre s'adapte à la taille de l'écran.
"""
import argparse
import os
import sys
import time
from datetime import datetime

import cv2
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QLineEdit, QMainWindow, QMessageBox, QPushButton, QScrollArea,
                             QShortcut, QSizePolicy, QVBoxLayout, QWidget)

from aiguilles.config import References, charger_yaml, chemin
from aiguilles.detecteur import DetecteurPoints
from aiguilles.reference import nettoyer
from aiguilles.stockage import Archive

from .acquisition import Acquisition
from .journal import Journal
from .theme import COULEURS, FEUILLE_STYLE
from .vue_image import VueImage

ZOOM_AIGUILLE = 5.0
LARGEUR_PANNEAU = 330


def icone_oeil(taille=40):
    pix = QPixmap(taille, taille)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(COULEURS["bleu"])); p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, taille, taille, taille * .22, taille * .22)
    p.setBrush(QColor("white"))
    p.drawEllipse(int(taille * .14), int(taille * .3), int(taille * .72), int(taille * .4))
    p.setBrush(QColor(COULEURS["entete"]))
    p.drawEllipse(int(taille * .36), int(taille * .32), int(taille * .28), int(taille * .36))
    p.setPen(QPen(QColor("white"), 2)); p.setBrush(QColor("white"))
    p.drawEllipse(int(taille * .45), int(taille * .41), int(taille * .08), int(taille * .08))
    p.end()
    return pix


def bouton(texte, style, info=""):
    b = QPushButton(texte)
    b.setProperty("style", style)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)          # le clavier (douchette) reste dans le champ Référence
    if info:
        b.setToolTip(info)
    return b


def etiquette(texte, nom):
    lbl = QLabel(texte, objectName=nom)
    return lbl


def souple(lbl):
    """Un texte long ne doit jamais élargir la fenêtre : il est coupé ou renvoyé à la ligne."""
    lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    lbl.setMinimumWidth(0)
    return lbl


class Fenetre(QMainWindow):
    def __init__(self, args):
        super().__init__()
        self.args = args
        self.cfg = charger_yaml("station.yaml")
        cfg_ui = self.cfg.get("interface") or {}          # section facultative de station.yaml
        self.seuil_changement = float(cfg_ui.get("seuil_changement", 4.0))   # image changée = autre connecteur
        self.seuil_nette = float(cfg_ui.get("seuil_nette", 15.0))            # en dessous : « image floue »
        self.nom_poste = self.cfg.get("nom_poste", "")
        self.refs = References()
        stock = self.cfg["stockage"]
        self.archive = Archive(chemin(stock["dossier"]), chemin(stock["journal_csv"]),
                               self.nom_poste, stock.get("garder_image_brute", True))
        self.journal = Journal(chemin(stock["dossier"]))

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
        self.reessai_s = float(cfg_ui.get("reessai_mal_place_s", 2.0))

        self.setWindowTitle("Contrôle aiguilles - " + self.nom_poste)
        self.setWindowIcon(QIcon(icone_oeil(64)))
        self.setStyleSheet(FEUILLE_STYLE)
        self.setMinimumSize(1024, 640)
        self._construire()
        self._raccourcis()
        self._compteurs()
        self._etat_attente()

        # caméra
        cfg_cam = dict(self.cfg["camera"])
        if args.simulation:
            cfg_cam.update(type="dossier", dossier=args.simulation)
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
        racine.addWidget(self._entete())

        self.bandeau = souple(QLabel("", objectName="bandeau"))
        racine.addWidget(self.bandeau)

        corps = QHBoxLayout()
        corps.setContentsMargins(16, 16, 16, 12)
        corps.setSpacing(16)
        corps.addLayout(self._zone_image(), 1)
        corps.addWidget(self._panneau())
        racine.addLayout(corps, 1)

    def _entete(self):
        entete = QFrame(objectName="entete")
        h = QHBoxLayout(entete)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(12)

        logo = QLabel(); logo.setPixmap(icone_oeil(40))
        h.addWidget(logo)
        titres = QVBoxLayout(); titres.setSpacing(0)
        titre = QLabel("CONTRÔLE AIGUILLES", objectName="titre")
        titre.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)   # jamais coupé
        self.lbl_sous_titre = QLabel(self.nom_poste, objectName="sous_titre")
        titres.addWidget(titre)
        titres.addWidget(self.lbl_sous_titre)
        h.addLayout(titres)
        h.addStretch(1)

        h.addWidget(etiquette("Matricule", "etiquette"))
        self.ed_mat = QLineEdit(objectName="champ")
        self.ed_mat.setFixedWidth(110)
        self.ed_mat.setPlaceholderText("n°")
        self.ed_mat.returnPressed.connect(lambda: self.ed_ref.setFocus())
        h.addWidget(self.ed_mat)
        h.addSpacing(12)
        h.addWidget(etiquette("Référence", "etiquette"))
        self.ed_ref = QLineEdit(objectName="champ_ref")
        self.ed_ref.setMinimumWidth(220)
        self.ed_ref.setMaximumWidth(460)
        self.ed_ref.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.ed_ref.setPlaceholderText("scannez l'étiquette")
        self.ed_ref.returnPressed.connect(self._sur_scan)
        h.addWidget(self.ed_ref, 2)
        return entete

    def _zone_image(self):
        v = QVBoxLayout()
        v.setSpacing(10)
        cadre = QFrame(objectName="cadre_image")
        c = QVBoxLayout(cadre); c.setContentsMargins(1, 1, 1, 1)
        self.vue = VueImage()
        c.addWidget(self.vue)
        v.addWidget(cadre, 1)

        bas = QHBoxLayout(); bas.setSpacing(8)
        b_zm = bouton("−", "outil", "Zoom arrière (molette)"); b_zm.clicked.connect(lambda: self.vue.zoomer(0.8))
        self.lbl_zoom = QLabel("×1,0", objectName="zoom")
        b_zp = bouton("+", "outil", "Zoom avant (molette)"); b_zp.clicked.connect(lambda: self.vue.zoomer(1.25))
        b_tout = bouton("Vue entière", "outil", "Toute l'image (double-clic)"); b_tout.clicked.connect(self._vue_entiere)
        b_tout.setMinimumWidth(130)                  # jamais écrasé
        for w in (b_zm, self.lbl_zoom, b_zp, b_tout):
            bas.addWidget(w)
        bas.addStretch(1)
        self.b_prec = bouton("◀", "outil", "Aiguille précédente (Page préc.)")
        self.b_prec.clicked.connect(lambda: self._aiguille(-1))
        self.lbl_aiguille = QLabel("", objectName="aiguille", alignment=Qt.AlignCenter)
        self.lbl_aiguille.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.lbl_aiguille.setMinimumWidth(150)
        self.lbl_aiguille.setMaximumWidth(260)
        self.b_suiv = bouton("▶", "outil", "Aiguille suivante (Page suiv.)")
        self.b_suiv.clicked.connect(lambda: self._aiguille(+1))
        for w in (self.b_prec, self.lbl_aiguille, self.b_suiv):
            bas.addWidget(w)
        v.addLayout(bas)
        self.vue.zoom_change.connect(lambda z: self.lbl_zoom.setText(f"×{z:.1f}".replace(".", ",")))
        return v

    def _panneau(self):
        contenu = QWidget(objectName="panneau")
        v = QVBoxLayout(contenu)
        v.setContentsMargins(0, 0, 4, 0)
        v.setSpacing(12)

        # Verdict
        self.carte_verdict = QFrame(objectName="carte_verdict")
        cv_ = QVBoxLayout(self.carte_verdict)
        cv_.setContentsMargins(16, 14, 16, 14); cv_.setSpacing(4)
        self.lbl_verdict = souple(QLabel("", objectName="verdict", alignment=Qt.AlignCenter))
        self.lbl_detail = souple(QLabel("", objectName="verdict_detail", alignment=Qt.AlignCenter))
        self.lbl_detail.setWordWrap(True)
        self.lbl_verdict.setWordWrap(True)
        cv_.addWidget(self.lbl_verdict)
        cv_.addWidget(self.lbl_detail)
        v.addWidget(self.carte_verdict)

        # Étapes du mode automatique (rappel pour l'opérateur)
        self.lbl_etapes = souple(QLabel("", objectName="etapes"))
        self.lbl_etapes.setWordWrap(True)
        v.addWidget(self.lbl_etapes)

        # Commandes manuelles : secours si le mode automatique ne suffit pas
        carte = QFrame(objectName="carte")
        g = QGridLayout(carte); g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(8); g.setVerticalSpacing(8)
        g.addWidget(etiquette("COMMANDES MANUELLES (SECOURS)", "titre_carte"), 0, 0, 1, 2)
        self.b_controler = bouton("Contrôler  F5", "outil", "Forcer la photo et le contrôle maintenant")
        self.b_autre = bouton("Autre prise  F2", "outil", "Même connecteur reposé : nouvelle photo")
        self.b_nouveau = bouton("Nouveau  Échap", "outil", "Tout effacer et attendre une nouvelle référence")
        self.b_excel = bouton("Excel", "outil", "Exporter les contrôles du jour dans Excel")
        self.b_controler.clicked.connect(self._controler_maintenant)
        self.b_autre.clicked.connect(self._autre_prise)
        self.b_nouveau.clicked.connect(self._nouveau)
        self.b_excel.clicked.connect(self._excel)
        g.addWidget(self.b_controler, 1, 0); g.addWidget(self.b_autre, 1, 1)
        g.addWidget(self.b_nouveau, 2, 0); g.addWidget(self.b_excel, 2, 1)
        self.chk_auto = QCheckBox("Photo automatique (recommandé)")
        self.chk_auto.setChecked(True); self.chk_auto.setFocusPolicy(Qt.NoFocus)
        self.chk_auto.toggled.connect(lambda _: self._etat_pret() if self.etat == "pret" else None)
        g.addWidget(self.chk_auto, 3, 0, 1, 2)
        v.addWidget(carte)

        # Informations facultatives
        carte = QFrame(objectName="carte")
        g = QGridLayout(carte); g.setContentsMargins(14, 12, 14, 14)
        g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        g.addWidget(etiquette("INFORMATIONS (FACULTATIF)", "titre_carte"), 0, 0, 1, 2)
        self.ed_serie = QLineEdit(objectName="champ_petit")
        self.ed_rem = QLineEdit(objectName="champ_petit")
        self.ed_serie.setPlaceholderText("si présent")
        self.ed_rem.setPlaceholderText("Entrée pour enregistrer")
        self.ed_serie.returnPressed.connect(self._enregistrer_champs)
        self.ed_rem.returnPressed.connect(self._enregistrer_champs)
        g.addWidget(etiquette("Série / lot", "petit_titre"), 1, 0)
        g.addWidget(self.ed_serie, 1, 1)
        g.addWidget(etiquette("Remarque", "petit_titre"), 2, 0)
        g.addWidget(self.ed_rem, 2, 1)
        g.setColumnStretch(1, 1)
        v.addWidget(carte)

        # Compteurs du jour
        carte = QFrame(objectName="carte")
        h = QHBoxLayout(carte); h.setContentsMargins(14, 8, 14, 8); h.setSpacing(8)
        h.addWidget(etiquette("AUJOURD'HUI", "titre_carte"))
        h.addStretch(1)
        self.lbl_nb_ok = QLabel("0", objectName="nb_ok")
        self.lbl_nb_nok = QLabel("0", objectName="nb_nok")
        h.addWidget(self.lbl_nb_ok); h.addWidget(QLabel("OK", objectName="legende"))
        h.addSpacing(14)
        h.addWidget(self.lbl_nb_nok); h.addWidget(QLabel("NOK", objectName="legende"))
        v.addWidget(carte)

        v.addStretch(1)
        aide = souple(QLabel("La référence reste valable pour les connecteurs suivants : scannez seulement "
                             "quand elle change.  Image : molette = zoom, glisser = déplacer, double-clic = vue entière.",
                             objectName="aide"))
        aide.setWordWrap(True)
        v.addWidget(aide)

        # Défilement si l'écran est petit : rien n'est jamais écrasé
        zone = QScrollArea(objectName="defilement")
        zone.setWidget(contenu)
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setFixedWidth(LARGEUR_PANNEAU)
        return zone

    def _raccourcis(self):
        QShortcut(Qt.Key_F5, self, activated=self._controler_maintenant)
        QShortcut(Qt.Key_F2, self, activated=self._autre_prise)
        QShortcut(Qt.Key_Escape, self, activated=self._nouveau)
        QShortcut(Qt.Key_PageDown, self, activated=lambda: self._aiguille(+1))
        QShortcut(Qt.Key_PageUp, self, activated=lambda: self._aiguille(-1))

    # ------------------------------------------------------------------ affichage
    def _heure(self):
        t = datetime.now().strftime("%d/%m/%Y  ·  %H:%M:%S")
        self.lbl_sous_titre.setText(f"{self.nom_poste}  ·  {t}" if self.nom_poste else t)

    def _bandeau(self, texte, couleur="bleu"):
        self.bandeau.setText(texte)
        self.bandeau.setToolTip(texte)
        self.bandeau.setStyleSheet(f"background:{COULEURS[couleur]};")

    def _verdict(self, titre, detail, couleur, grand=False):
        self.lbl_verdict.setText(titre)
        self.lbl_detail.setText(detail)
        self.lbl_verdict.setStyleSheet(f"font-size:{56 if grand else 24}px;")
        self.carte_verdict.setStyleSheet(f"QFrame#carte_verdict {{ background:{COULEURS[couleur]}; }}")

    def _compteurs(self):
        lignes = self.journal.lire()
        ok = sum(1 for l in lignes if l.get("verdict") == "OK")
        self.lbl_nb_ok.setText(str(ok))
        self.lbl_nb_nok.setText(str(len(lignes) - ok))

    def _boutons(self):
        a_resultat = self.resultat is not None
        self.b_autre.setEnabled(bool(self.reference) and self.etat in ("resultat", "pret"))
        self.b_controler.setEnabled(bool(self.reference) and self.etat != "controle")
        self.b_prec.setEnabled(a_resultat and self.etat == "resultat")
        self.b_suiv.setEnabled(a_resultat and self.etat == "resultat")

    def _texte_aiguille(self, texte="", couleur=""):
        self.lbl_aiguille.setText(texte)
        self.lbl_aiguille.setStyleSheet(f"color:{couleur};" if couleur else "")

    def _etapes(self, n):
        """Rappel des 4 étapes du mode automatique, l'étape en cours en gras."""
        etapes = ["Scanner la référence", "Poser le connecteur",
                  "Photo et contrôle automatiques", "Retirer le connecteur"]
        lignes = []
        for i, e in enumerate(etapes, 1):
            if i < n:
                lignes.append(f"<span style='color:{COULEURS['vert_texte']}'>✓ {e}</span>")
            elif i == n:
                lignes.append(f"<b style='color:white'>▶ {i}. {e}</b>")
            else:
                lignes.append(f"<span style='color:{COULEURS['texte_doux']}'>{i}. {e}</span>")
        self.lbl_etapes.setText("<br>".join(lignes))

    def _etat_attente(self):
        self.etat = "attente"
        self.reference = ""
        self.resultat = None
        self.mal_place = ""
        self.vue.afficher_alerte()
        self._etapes(1)
        self._bandeau("EN ATTENTE   ·   scannez la référence du connecteur", "gris_bleu")
        self._verdict("EN ATTENTE", "Scannez la référence du connecteur", "gris")
        self._texte_aiguille()
        self._boutons()
        self.ed_ref.setFocus()
        self.ed_ref.selectAll()

    def _etat_pret(self, mal_place=""):
        self.etat = "pret"
        self.resultat = None
        self.idx_aiguille = -1
        self.mal_place = mal_place
        self._texte_aiguille()
        self._etapes(2)
        params = self.refs.params(self.reference)
        msg = "Posez le connecteur" if self.chk_auto.isChecked() else "Posez le connecteur puis F5"
        detail = f"{params.get('nb_aiguilles', '?')} aiguilles   ·   seuil {params['seuil_deg']:g}°".replace(".", ",")
        self.vue.afficher_alerte("PLACEZ LE CONNECTEUR CORRECTEMENT" if mal_place else "")
        if mal_place:
            self._bandeau(f"CONNECTEUR MAL PLACÉ   ·   {self.reference}   ·   la photo sera prise dès qu'il sera bien placé",
                          "orange")
            self._verdict("Placez le connecteur correctement", mal_place, "orange")
        elif params["connue"]:
            suite = f"   ·   précédent : {self.precedent}" if self.precedent else ""
            self._bandeau(f"CONTRÔLE n°{self.num_controle}   ·   prise {self.prise}   ·   {self.reference}{suite}")
            self._verdict(msg, detail, "orange")
        else:
            self._bandeau(f"RÉFÉRENCE INCONNUE : {self.reference}   ·   absente de references.yaml, "
                          "réglages par défaut", "orange")
            self._verdict("Réf. inconnue", f"{msg} (réglages par défaut : {detail})\n"
                          "ou scannez une autre référence", "orange")
        if self.camera_dispo is False:
            self._verdict("Caméra absente", "Pas de photo possible : " + self.message_camera, "rouge")
        if not mal_place:
            self.vue.vue_entiere()
        self._boutons()

    # ------------------------------------------------------------------ actions
    def _matricule_ok(self):
        if self.ed_mat.text().strip():
            return True
        self._verdict("Matricule ?", "Saisissez votre matricule en haut de l'écran", "orange")
        self.ed_mat.setFocus()
        return False

    def _sur_scan(self):
        ref = nettoyer(self.ed_ref.text())
        self.ed_ref.setText(ref)
        if not ref:
            return
        if not self._matricule_ok():
            return
        if self.etat == "controle":     # nouvelle référence : la demande en cours est abandonnée
            self._annuler()
        self.reference = ref
        self.num_controle += 1
        self.prise = 1
        self.id_ligne = None
        self.ed_serie.clear(); self.ed_rem.clear()
        self._etat_pret()
        if not self.chk_auto.isChecked():
            self._lancer(auto=False)
        self.ed_ref.selectAll()

    def _autre_prise(self):
        if not self.reference or self.etat == "controle":
            return
        self.prise += 1
        self.id_ligne = None
        self._etat_pret()
        self.ed_ref.setFocus(); self.ed_ref.selectAll()

    def _controler_maintenant(self):
        if self.etat == "attente":
            if self.ed_ref.text().strip():
                self._sur_scan()
            return
        if self.etat == "resultat":       # même connecteur : nouvelle prise
            self.prise += 1
            self.id_ligne = None
        if self.etat != "controle" and self._matricule_ok():
            self._lancer(auto=False)

    def _lancer(self, auto):
        if not self.camera_dispo or not self.acq.isRunning():
            self.etat = "pret"
            self._verdict("Caméra absente", "Pas de photo possible. " + (self.message_camera or
                          "La caméra n'est pas encore prête.") , "rouge")
            self._bandeau("CAMÉRA NON DISPONIBLE   ·   fermez uEye Cockpit, vérifiez le câble, relancez", "rouge")
            self._boutons()
            return
        self.etat = "controle"
        self.jeton += 1
        self.dernier_essai = time.monotonic()
        self._etapes(3)
        self._verdict("Contrôle...", "Photo et mesure en cours  (Échap pour annuler)", "bleu")
        self._boutons()
        self.scene_controlee = self.vignette
        self.acq.demander_controle(self.reference, auto=auto, jeton=self.jeton)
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
                      "Vérifiez la caméra puis réessayez (F5).", "rouge")
        self._bandeau("CONTRÔLE ABANDONNÉ", "rouge")
        self._boutons()

    def _nouveau(self):
        if self.etat == "controle":
            self._annuler()
        self.ed_ref.clear(); self.ed_serie.clear(); self.ed_rem.clear()
        self.vue.vue_entiere()
        self._etat_attente()

    def _enregistrer_champs(self):
        if self.id_ligne and self.journal.modifier(self.id_ligne, serie_lot=self.ed_serie.text().strip(),
                                                   remarque=self.ed_rem.text().strip()):
            self._bandeau(self.bandeau.text().split("   ·   remarque")[0] + "   ·   remarque enregistrée", "bleu")
        self.ed_ref.setFocus(); self.ed_ref.selectAll()

    def _excel(self):
        try:
            f = self.journal.exporter_excel()
        except Exception as e:
            QMessageBox.warning(self, "Excel", f"Export impossible :\n{e}")
            return
        self._bandeau(f"Excel créé : {f}", "vert_fonce")
        try:
            os.startfile(str(f))
        except Exception:
            pass
        self.ed_ref.setFocus()

    def _vue_entiere(self):
        self.idx_aiguille = -1
        if self.etat == "resultat":
            self._texte_aiguille("◀ ▶  voir chaque aiguille")
        self.vue.vue_entiere()

    def _aiguille(self, pas):
        if self.etat != "resultat" or not self.resultat:
            return
        aig = self.resultat["res"].aiguilles
        if not aig:
            return
        self.idx_aiguille = (self.idx_aiguille + pas) % len(aig)
        a = aig[self.idx_aiguille]
        h, w = self.resultat["annotee"].shape[:2]
        x = (a.base[0] + a.pointe[0]) / 2
        y = (a.base[1] + a.pointe[1]) / 2
        self.vue.centrer(x / w, y / h, max(self.vue.zoom, ZOOM_AIGUILLE))
        etat = "NOK" if a.nok else "OK"
        self._texte_aiguille(f"Aiguille {self.idx_aiguille + 1}/{len(aig)} · {a.angle_deg:.1f}° {etat}".replace(".", ","),
                             COULEURS["rouge_texte"] if a.nok else COULEURS["vert_texte"])

    # ------------------------------------------------------------------ signaux du fil caméra
    def _sur_camera(self, ok, message):
        self.camera_dispo = ok
        self.message_camera = message
        if not ok:
            if self.etat == "controle":
                self._annuler()
                self._boutons()
            self.vue.afficher_message("Caméra non disponible\n\n" + message +
                                      "\n\nCorrigez puis relancez le programme.")
            self._bandeau("CAMÉRA NON DISPONIBLE", "rouge")

    def _sur_image_live(self, image, nettete, pose):
        self.net_live = nettete
        g = cv2.cvtColor(cv2.resize(image, (160, int(160 * image.shape[0] / image.shape[1]))), cv2.COLOR_BGR2GRAY)
        self.vignette = cv2.GaussianBlur(g, (5, 5), 0)
        if self.etat in ("attente", "pret"):
            self.vue.afficher(image)
        if not (self.chk_auto.isChecked() and pose and self.camera_dispo):
            return
        if self.etat == "pret":
            # connecteur posé : contrôle ; mal placé : nouvel essai dès qu'il bouge, sinon toutes les 2 s
            reessai = self.mal_place and time.monotonic() - self.dernier_essai >= self.reessai_s
            if self._scene_nouvelle() or reessai:
                self._lancer(auto=True)
        elif self.etat == "resultat" and self._scene_nouvelle():
            # l'image a changé : connecteur retiré ou suivant posé -> nouveau contrôle, même référence
            self.num_controle += 1
            self.prise = 1
            self.id_ligne = None
            self.ed_serie.clear(); self.ed_rem.clear()
            self._etat_pret()
            self._lancer(auto=True)

    def _scene_nouvelle(self):
        """Vrai si l'image a changé depuis la dernière photo contrôlée (connecteur changé ou reposé)."""
        if self.scene_controlee is None or self.vignette is None:
            return True
        if self.scene_controlee.shape != self.vignette.shape:
            return True
        return float(cv2.absdiff(self.scene_controlee, self.vignette).mean()) > self.seuil_changement

    def _sur_vide(self, reference, jeton):
        # contrôle auto sans aucune aiguille : pas de connecteur, on attend qu'il soit posé
        if jeton != self.jeton or self.etat != "controle":
            return
        self.minuterie.stop()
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
        self._verdict("ERREUR", message + "\nCorrigez puis F5, ou scannez une autre référence.", "rouge")
        self._bandeau("ERREUR PENDANT LE CONTRÔLE", "rouge")
        self._boutons()
        self.ed_ref.setFocus(); self.ed_ref.selectAll()

    def _sur_resultat(self, r):
        if r.get("jeton") != self.jeton or self.etat != "controle":
            return                      # demande annulée (Nouveau, autre référence...)
        self.minuterie.stop()
        self.etat = "resultat"
        self.resultat = r
        self.idx_aiguille = -1
        res = r["res"]
        nette = r["nettete"] >= self.seuil_nette
        angle_max = max((a.angle_deg for a in res.aiguilles), default=0.0)
        self.vue.afficher(r["annotee"])
        self.vue.vue_entiere()
        if res.ok:
            self._verdict("OK", f"{len(res.aiguilles)} aiguilles droites   ·   max {angle_max:.1f}°".replace(".", ","),
                          "vert", grand=True)
        else:
            self._verdict("NOK", res.motif, "rouge", grand=True)
        self._bandeau(f"CONTRÔLE n°{self.num_controle}   ·   prise {self.prise} enregistrée   ·   "
                      f"{'images nettes' if nette else 'image floue'}   ·   {r['reference']}"
                      f"{'' if r['params'].get('connue', True) else '  (réf. inconnue, réglages par défaut)'}",
                      "bleu" if nette else "orange")
        self._texte_aiguille("◀ ▶  voir chaque aiguille")
        self.vue.afficher_alerte()
        self.mal_place = ""
        self.precedent = f"{r['reference']} {'OK' if res.ok else 'NOK'}"
        self._etapes(4)
        self.id_ligne = self.journal.ajouter(dict(
            poste=self.nom_poste, matricule=self.ed_mat.text().strip(), reference=r["reference"],
            controle_n=self.num_controle, prise=self.prise, serie_lot=self.ed_serie.text().strip(),
            remarque=self.ed_rem.text().strip(), verdict="OK" if res.ok else "NOK", motif=res.motif,
            nb_aiguilles=len(res.aiguilles), nb_nok=res.nb_nok, nb_manquantes=res.nb_manquantes,
            angle_max_deg=f"{angle_max:.2f}", seuil_deg=res.seuil_deg, nettete=f"{r['nettete']:.0f}",
            image_annotee=r["fichier"]))
        self._compteurs()
        self._boutons()
        self.ed_ref.setFocus(); self.ed_ref.selectAll()   # prêt pour le scan suivant

    def closeEvent(self, e):
        self.acq.arreter()
        super().closeEvent(e)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Interface du poste de contrôle des aiguilles")
    ap.add_argument("--simulation", help="dossier d'images à la place de la caméra")
    ap.add_argument("--points", help="JSON de points (démo sans modèle IA)")
    ap.add_argument("--reference", help="référence pré-remplie")
    ap.add_argument("--matricule", help="matricule pré-rempli")
    ap.add_argument("--fenetre", action="store_true", help="ne pas ouvrir en plein écran")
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
    if a.fenetre:
        f.resize(1400, 860); f.show()
    else:
        f.showMaximized()
    if a.matricule:
        f.ed_ref.setFocus()
    else:
        f.ed_mat.setFocus()
    return app.exec_()

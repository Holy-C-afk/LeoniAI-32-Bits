"""Cycle complet à l'écran, touche par touche, sans caméra, sans modèle et sans imprimante."""
import copy
import os
import time
from argparse import Namespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import cv2
import numpy as np
import pytest

pytest.importorskip("PyQt5")
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import interface.fenetre as F
from aiguilles import superviseurs

ETIQUETTE = "CA293891156RT261217000001"


def points(plie=False):
    """16 aiguilles droites sur 2 rangées ; plie=True : la 3e penchée d'environ 22 degrés."""
    pts = [[200 + 100 * c, 400 + 200 * r, 200 + 100 * c, 350 + 200 * r] for r in range(2) for c in range(8)]
    if plie:
        pts[2][2] += 20
    return {"points": pts}


class Poste:
    def __init__(self, dossier, monkeypatch, plie=False):
        self.impressions, self.nb = [], 0
        monkeypatch.setattr(F.etiq, "imprimer", lambda *a, **k: self.impressions.append(1) or "essai")
        vrai = F.charger_yaml

        def charger(nom):
            cfg = copy.deepcopy(vrai(nom))
            if nom == "station.yaml":
                cfg["stockage"].update(dossier=str(dossier / "res"), journal_csv=str(dossier / "res" / "j.csv"))
                cfg["interface"].update(duree_scan_s=0.05, photo_auto=False, matricule=True, reference_auto="",
                                        fichier_superviseurs=str(dossier / "sup.yaml"))
            return cfg
        monkeypatch.setattr(F, "charger_yaml", charger)
        self.code_sup = superviseurs.ajouter("Chef Test", dossier / "sup.yaml")
        (dossier / "img").mkdir()
        cv2.imwrite(str(dossier / "img" / "a.png"), np.full((1024, 1280, 3), 90, np.uint8))
        (dossier / "p.json").write_text(json.dumps(points(plie)))
        self.app = QApplication.instance() or QApplication([])
        self.f = F.Fenetre(Namespace(simulation=str(dossier / "img"), points=str(dossier / "p.json"),
                                     reference=None, matricule=None, equipe=None, essai=False, pause=0.0,
                                     theme="clair", test_lecteur=False, etiquette=None))
        self.f.show()
        # présence du connecteur simulée : self.nb aiguilles « vues » par la caméra
        self.f.acq.demander_verification = lambda ref, j: QTimer.singleShot(
            10, lambda: self.f._sur_presence(self.nb, j))
        self.attendre(lambda: self.f.camera_dispo)

    def attendre(self, condition, delai=15):
        fin = time.monotonic() + delai
        while not condition():
            assert time.monotonic() < fin, f"bloqué : {self.f.etat} {self.f.carte_verdict.titre}"
            QTest.qWait(20)

    def touches(self, texte, delai_ms=200):
        for c in texte:
            QTest.keyClick(QApplication.focusWidget() or self.f, c, Qt.NoModifier, 2)
            QTest.qWait(delai_ms)

    def scanner(self):
        self.touches(ETIQUETTE, 0)
        self.attendre(lambda: self.f.etat == "saisie")
        self.touches("2313" + "2")
        self.attendre(lambda: self.f.fx)

    def poser(self):
        self.nb = 16
        self.attendre(lambda: self.f.pose_vu)

    def retirer(self):
        self.nb = 0
        self.attendre(lambda: self.f.etat == "pret")

    def controler(self):
        self.poser()
        self.touches("7")
        self.attendre(lambda: self.f.etat == "resultat")

    def faisceau(self):
        for k in range(6):
            self.controler()
            if k < 5:
                self.retirer()

    def signaler(self):
        """Touche 4 puis QR du superviseur."""
        self.touches("4")
        self.attendre(lambda: self.f.attente_sup)
        self.touches(self.code_sup, 0)
        self.attendre(lambda: not self.f.attente_sup)

    def fermer(self):
        self.f.close()


@pytest.fixture
def poste(tmp_path, monkeypatch, request):
    p = Poste(tmp_path, monkeypatch, plie=getattr(request, "param", False))
    yield p
    p.fermer()


def test_cycle_ok_puis_impression_a_la_validation(poste):
    f = poste.f
    poste.scanner()
    assert (f.ed_mat.text(), f.ed_eq.text()) == ("2313", "B")
    poste.touches("7")                                  # rien de posé : refusé
    assert f.etat == "pret" and f.fx["verdicts"] == {}
    poste.controler()
    poste.touches("7")                                  # pas retiré : refusé
    assert f.fx["courant"] == 1
    poste.retirer()
    assert f.fx["courant"] == 2
    poste.touches("7")                                  # pas encore posé : refusé
    assert f.etat == "pret" and 2 not in f.fx["verdicts"]
    for k in range(2, 7):
        poste.controler()
        if k < 6:
            poste.retirer()
    assert f.a_valider and not poste.impressions
    poste.touches("9")                                  # pas avant la validation
    assert not poste.impressions
    poste.touches("7", 500)
    assert f.etat == "attente" and len(poste.impressions) == 1
    poste.touches("9", 500)                             # réimpression
    assert len(poste.impressions) == 2


def test_signaler_un_ok_bloque_impression_et_annulation(poste):
    f = poste.f
    poste.scanner()
    poste.faisceau()
    poste.signaler()
    assert f.fx["verdicts"][6] is False
    poste.signaler()                                    # annule la correction (autorisation aussi)
    assert f.fx["verdicts"][6] is True
    poste.signaler()
    poste.touches("7", 500)
    assert f.etat == "attente" and not poste.impressions
    lignes = f.journal.lire()
    assert lignes[-1]["verdict"] == "NOK" and lignes[-1]["verdict_camera"] == "OK"
    assert f.journal.lire_faisceaux()[-1]["verdict"] == "NOK"


@pytest.mark.parametrize("poste", [True], indirect=True)
def test_nok_camera_corrige_en_ok_imprime(poste):
    f = poste.f
    poste.scanner()
    for k in range(6):
        poste.controler()
        assert f.fx["verdicts"][k + 1] is False
        poste.signaler()
        if k < 5:
            poste.retirer()
    poste.touches("7", 500)
    assert len(poste.impressions) == 1
    assert f.journal.lire()[-1]["verdict_camera"] == "NOK"


def test_reprise_echap_et_photo_automatique(poste):
    f = poste.f
    poste.scanner()
    poste.controler()
    poste.touches("8")                                  # autre prise du même connecteur
    assert f.etat == "pret" and f.fx["courant"] == 1
    poste.touches("0")                                  # automatique : la photo part toute seule
    assert f.chk_auto.isChecked()
    poste.touches("0")
    assert not f.chk_auto.isChecked()
    QTest.keyClick(f, Qt.Key_Escape)
    QTest.qWait(300)
    assert f.etat == "attente" and f.fx is None and not poste.impressions


def test_sans_autorisation_rien_ne_change(poste):
    f = poste.f
    poste.scanner()
    poste.faisceau()
    poste.touches("4")
    assert f.attente_sup and f.fx["verdicts"][6] is True
    poste.touches("789")                                # bloqué pendant l'attente
    assert f.a_valider and f.etat == "resultat" and not poste.impressions
    poste.touches("SUP000000000000", 0)                 # QR inconnu
    QTest.qWait(400)
    assert f.attente_sup and f.fx["verdicts"][6] is True
    poste.touches("4")                                  # abandon
    assert not f.attente_sup and f.carte_verdict.titre == "FAISCEAU OK"
    poste.touches(poste.code_sup, 0)                    # QR sans demande : sans effet
    QTest.qWait(400)
    assert f.fx["verdicts"][6] is True and f.ed_ref.text().startswith("293891156R")
    poste.signaler()
    assert f.fx["verdicts"][6] is False
    assert f.journal.lire()[-1]["superviseur"] == "Chef Test"
    assert "Chef Test" in f.journal.lire_faisceaux()[-1]["corriges"]
    poste.touches("7", 500)
    assert f.etat == "attente" and not poste.impressions

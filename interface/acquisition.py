"""Caméra et contrôle dans un fil séparé, pour que l'écran ne se fige jamais.

Le fil lit la caméra en continu et envoie :
  - image_live : image réduite + netteté + "connecteur posé" (image immobile un court instant)
  - resultat   : après une demande de contrôle (photo pleine résolution -> controler())
  - erreur     : message à afficher
"""
import time

import cv2
from PyQt5.QtCore import QThread, pyqtSignal

from aiguilles import camera as cam
from aiguilles.affichage import annoter
from aiguilles.station import controler

LARGEUR_LIVE = 1280


class Acquisition(QThread):
    image_live = pyqtSignal(object, float, bool)   # image BGR réduite, netteté, connecteur posé
    presence = pyqtSignal(int, int)                # vérification du retrait : aiguilles vues, jeton
    resultat = pyqtSignal(dict)                    # contient le jeton de la demande
    erreur = pyqtSignal(str, int)                  # message, jeton
    vide = pyqtSignal(str, int)                    # contrôle auto sans aucune aiguille vue (pas de connecteur)
    mal_place = pyqtSignal(str, int)               # contrôle auto : connecteur vu mais mal placé (raison, jeton)
    camera_ok = pyqtSignal(bool, str)              # False : caméra absente ou perdue (le fil s'arrête)

    def __init__(self, cfg_cam, refs, cfg_det, archive, det_force=None,
                 nettete_min=0.0, mouvement_max=2.5, stable_s=0.6, periode_ms=40,
                 ratio_min=0.5, marge_bord=0.02):
        super().__init__()
        self.cfg_cam, self.refs, self.cfg_det = cfg_cam, refs, cfg_det
        self.archive, self.det_force = archive, det_force
        self.nettete_min, self.mouvement_max, self.stable_s = nettete_min, mouvement_max, stable_s
        self.periode_ms = periode_ms
        self.ratio_min, self.marge_bord = ratio_min, marge_bord
        self._demande = None
        self._verif = None
        self._arret = False

    def demander_controle(self, reference, auto=False, jeton=0, matricule="", faisceau=None):
        """auto=True : si aucune aiguille n'est vue, on considère qu'il n'y a pas de
        connecteur posé : rien n'est archivé et le signal vide est envoyé.
        jeton : renvoyé avec la réponse, l'écran ignore les réponses à une demande annulée."""
        self._demande = (reference, auto, jeton, matricule, faisceau)

    def demander_verification(self, reference, jeton):
        """Le connecteur est-il encore là ? Compte les aiguilles vues, sans rien enregistrer."""
        self._verif = (reference, jeton)

    def arreter(self):
        self._arret = True
        self.wait(15000)              # le chargement du modèle peut être en cours

    def run(self):
        try:
            camera = cam.ouvrir(self.cfg_cam)
        except Exception as e:
            self.camera_ok.emit(False, str(e))
            return
        self.camera_ok.emit(True, "")
        precedent, depuis, echecs = None, None, 0
        chauffe = self.det_force is not None     # modèle déjà prêt (points de démo)
        try:
            while not self._arret:
                try:
                    img = camera.lire()
                except Exception as e:
                    img, erreur_lecture = None, str(e)
                else:
                    erreur_lecture = "aucune image reçue"
                if img is None:
                    echecs += 1
                    if echecs >= 150:          # environ 3 s sans image : caméra perdue
                        self.camera_ok.emit(False, "Caméra perdue : " + erreur_lecture)
                        return
                    self.msleep(20)
                    continue
                echecs = 0
                f = LARGEUR_LIVE / img.shape[1]
                petite = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else img
                gris = cv2.cvtColor(petite, cv2.COLOR_BGR2GRAY)
                net = float(cv2.Laplacian(gris, cv2.CV_64F).var())
                g = cv2.GaussianBlur(cv2.resize(gris, (320, int(320 * gris.shape[0] / gris.shape[1]))), (5, 5), 0)
                mouvement = float(cv2.absdiff(g, precedent).mean()) if precedent is not None else 99.0
                precedent = g
                maintenant = time.monotonic()
                if mouvement <= self.mouvement_max and net >= self.nettete_min:  # nettete_min = 0 : pas exigé
                    depuis = depuis or maintenant
                else:
                    depuis = None
                pose = depuis is not None and maintenant - depuis >= self.stable_s
                self.image_live.emit(petite, net, pose)
                if not chauffe:          # charger le modèle dès l'ouverture : le 1er contrôle n'attend plus
                    chauffe = True
                    try:
                        controler(img, "defaut", self.refs, self.cfg_det)
                    except Exception as e:
                        print("Préparation du modèle impossible :", e)

                if self._demande is not None:
                    (reference, auto, jeton, matricule, faisceau), self._demande = self._demande, None
                    self._controler(img, reference, net, auto, jeton, matricule, faisceau)
                if self._verif is not None:
                    (reference, jeton), self._verif = self._verif, None
                    try:
                        res, _ = controler(img, reference, self.refs, self.cfg_det, self.det_force)
                        self.presence.emit(len(res.aiguilles), jeton)
                    except Exception as e:
                        print("Vérification du retrait impossible :", e)
                self.msleep(self.periode_ms)
        finally:
            try:
                camera.fermer()
            except Exception:
                pass

    def verifier_placement(self, res, params, forme):
        """Connecteur bien placé ? Renvoie None si oui, sinon la consigne pour l'opérateur.
        - aiguille trop près du bord de l'image : connecteur décentré, une partie est coupée ;
        - moins de ratio_min des aiguilles attendues : connecteur penché, de travers ou trop loin.
        (Une ou deux aiguilles manquantes restent un vrai NOK, pas un mauvais placement.)"""
        h, w = forme[:2]
        m = self.marge_bord * w
        for a in res.aiguilles:
            for x, y in (a.base, a.pointe):
                if x < m or y < m or x > w - m or y > h - m:
                    return "Connecteur décentré : des aiguilles sont coupées au bord de l'image. Centrez-le sous la caméra."
        attendu = int(params.get("nb_aiguilles") or 0)
        if attendu and len(res.aiguilles) < self.ratio_min * attendu:
            return (f"Seulement {len(res.aiguilles)} aiguilles vues sur {attendu}. "
                    "Posez le connecteur bien à plat, face à la caméra.")
        return None

    def _controler(self, image, reference, net, auto=False, jeton=0, matricule="", faisceau=None):
        try:
            res, params = controler(image, reference, self.refs, self.cfg_det, self.det_force)
            if not res.aiguilles:           # pas de connecteur : jamais de verdict ni d'archive
                self.vide.emit(reference, jeton)
                return
            if auto:
                raison = self.verifier_placement(res, params, image.shape)
                if raison:                      # rien n'est archivé : on attend un meilleur placement
                    self.mal_place.emit(raison, jeton)
                    return
            annotee = annoter(image, res, reference)
            # chaque contrôle OK ou NOK est archivé : image brute + image annotée + détail JSON
            fichier = self.archive.enregistrer(reference, image, annotee, res, matricule=matricule,
                                               faisceau=faisceau)
            brute = str(fichier).replace("_annote.jpg", "_brut.png")
            self.resultat.emit(dict(reference=reference, image=image, annotee=annotee, res=res,
                                    params=params, fichier=str(fichier), nettete=net, jeton=jeton,
                                    fichier_brut=brute if self.archive.garder_brut else ""))
        except Exception as e:
            self.erreur.emit(str(e) or e.__class__.__name__, jeton)

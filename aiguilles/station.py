"""Programme du poste de contrôle.

Boucle : 1) lire la référence (étiquette)  2) prendre la photo  3) détecter les
aiguilles  4) calculer les angles -> OK / NOK  5) afficher  6) archiver.

  python -m aiguilles.station                       # poste réel (config/station.yaml)
  python -m aiguilles.station --simulation DOSSIER  # sans caméra, images d'un dossier
"""
import argparse, sys
import cv2

from . import camera as cam
from .affichage import annoter, montrer
from .config import References, charger_yaml, chemin
from .detecteur import DetecteurPoints, detecteur_pour
from .mesure import mesurer
from .reference import decoder_image, lire_clavier, nettoyer
from .stockage import Archive


def lire_reference_fenetre(camera, larg, dernier=""):
    """Vue caméra en direct + saisie de la référence dans la fenêtre.
    La douchette "tape" dans la fenêtre active : la référence s'affiche puis Entrée valide.
    Echap efface, q seul + Entrée quitte."""
    texte = ""
    while True:
        img = camera.lire()
        if img is None:
            continue
        vue = img.copy()
        e = max(1.0, img.shape[1] / 1500)
        cv2.rectangle(vue, (0, 0), (vue.shape[1], int(70 * e)), (60, 60, 60), -1)
        cv2.putText(vue, f"Scannez l'etiquette : {texte}_", (int(15 * e), int(48 * e)),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3 * e, (255, 255, 255), int(3 * e))
        if dernier:
            cv2.putText(vue, dernier, (int(15 * e), vue.shape[0] - int(20 * e)),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0 * e, (0, 255, 255), int(2 * e))
        montrer("Controle aiguilles", vue, larg)
        k = cv2.waitKey(30)
        if k in (13, 10):
            if texte:
                return texte
        elif k == 27:
            texte = ""
        elif k == 8:
            texte = texte[:-1]
        elif 32 < k < 127:
            texte += chr(k)


def lire_reference(cfg_ref, camera, camera_etiquette, fenetre=None, dernier=""):
    mode = cfg_ref.get("mode", "douchette")
    if mode in ("douchette", "manuel"):
        if fenetre:
            return nettoyer(lire_reference_fenetre(camera, fenetre, dernier))
        return lire_clavier()
    source = camera_etiquette or camera
    print("Présentez l'étiquette devant la caméra...")
    for _ in range(100):
        img = source.lire()
        if img is not None:
            ref = decoder_image(img)
            if ref:
                return ref
    print("Code non lu : saisie manuelle.")
    return lire_clavier()


def controler(image, reference, refs, cfg_det, detecteur_force=None):
    params = refs.params(reference)
    det = detecteur_force or detecteur_pour(chemin(params.get("modele", cfg_det["modele"])),
                                            cfg_det.get("confiance", 0.4), cfg_det.get("imgsz", 1280))
    res = mesurer(det(image), params)
    return res, params


def main(argv=None):
    ap = argparse.ArgumentParser(description="Poste de contrôle des aiguilles")
    ap.add_argument("--simulation", help="dossier d'images à la place de la caméra")
    ap.add_argument("--reference", help="référence fixe (pas de lecture d'étiquette)")
    ap.add_argument("--points", help="JSON de points (démo sans modèle IA)")
    ap.add_argument("--une-fois", action="store_true", help="un seul contrôle puis arrêt")
    ap.add_argument("--sans-affichage", action="store_true")
    a = ap.parse_args(argv)

    cfg = charger_yaml("station.yaml")
    refs = References()
    cfg_cam = dict(cfg["camera"])
    if a.simulation:
        cfg_cam.update(type="dossier", dossier=a.simulation)
    camera = cam.ouvrir(cfg_cam)
    cam_etq = None
    if cfg["reference"].get("mode") == "camera" and cfg["reference"].get("camera_etiquette") is not None:
        cam_etq = cam.CameraWebcam(cfg["reference"]["camera_etiquette"])
    archive = Archive(chemin(cfg["stockage"]["dossier"]), chemin(cfg["stockage"]["journal_csv"]),
                      cfg.get("nom_poste", ""), cfg["stockage"].get("garder_image_brute", True))
    det_force = DetecteurPoints(a.points) if a.points else None
    larg = cfg["affichage"].get("largeur_fenetre", 1280)
    attente = cfg["affichage"].get("duree_verdict_ms", 0)
    print(f"=== {cfg.get('nom_poste', 'Poste')} prêt. Ctrl+C pour arrêter. ===")
    dernier = ""
    try:
        while True:
            reference = a.reference or lire_reference(
                cfg["reference"], camera, cam_etq, None if a.sans_affichage else larg, dernier)
            if reference.lower() in ("q", "quit", "stop"):
                break
            params = refs.params(reference)
            if not params["connue"]:
                print(f"Attention : référence '{reference}' absente de references.yaml, paramètres par défaut.")
            image = camera.lire()
            if image is None:
                print("Pas d'image caméra."); continue
            res, params = controler(image, reference, refs, cfg["detection"], det_force)
            annotee = annoter(image, res, reference)
            fichier = archive.enregistrer(reference, image, annotee, res)
            print(f"[{'OK ' if res.ok else 'NOK'}] {reference} : {res.motif}  ->  {fichier}")
            dernier = f"Precedent : {reference} {'OK' if res.ok else 'NOK'} ({res.motif})"
            if not a.sans_affichage:
                montrer("Controle aiguilles", annotee, larg)
                if (cv2.waitKey(attente) & 0xFF) == ord("q"):
                    break
            if a.une_fois:
                break
    except KeyboardInterrupt:
        pass
    finally:
        camera.fermer()
        if cam_etq:
            cam_etq.fermer()
        if not a.sans_affichage:
            cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())

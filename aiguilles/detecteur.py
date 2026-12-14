"""Détection des aiguilles : renvoie une liste de (base, pointe) en pixels."""
import json
from pathlib import Path


class DetecteurYolo:
    """Modèle YOLOv8-pose entraîné (2 points par aiguille : 0 = base, 1 = pointe)."""

    def __init__(self, chemin_modele, confiance=0.4, imgsz=1280):
        if not Path(chemin_modele).exists():
            raise FileNotFoundError(
                f"Modèle introuvable : {chemin_modele}. Entraînez-le (scripts/entrainer.py) "
                "ou copiez votre best.pt dans le dossier models/.")
        from ultralytics import YOLO
        self.model = YOLO(str(chemin_modele))
        self.confiance, self.imgsz = confiance, imgsz

    def __call__(self, image):
        # iou bas : deux détections sur la même aiguille (pliée) sont fusionnées
        r = self.model(image, conf=self.confiance, iou=0.3, imgsz=self.imgsz, verbose=False)[0]
        pins = []
        if r.keypoints is not None:
            for kp in r.keypoints.xy.cpu().numpy():
                pins.append((tuple(map(float, kp[0])), tuple(map(float, kp[1]))))
        return pins


class DetecteurPoints:
    """Points placés à la main dans un JSON (démo / tests, sans IA).
    Format : {"points": [[base_x, base_y, pointe_x, pointe_y], ...]}"""

    def __init__(self, chemin_json):
        pts = json.load(open(chemin_json, encoding="utf-8"))["points"]
        self.pins = [((p[0], p[1]), (p[2], p[3])) for p in pts]

    def __call__(self, image):
        return list(self.pins)


_cache = {}


def detecteur_pour(chemin_modele, confiance=0.4, imgsz=1280):
    """Un modèle n'est chargé qu'une fois, même si plusieurs références l'utilisent."""
    cle = str(chemin_modele)
    if cle not in _cache:
        _cache[cle] = DetecteurYolo(chemin_modele, confiance, imgsz)
    return _cache[cle]

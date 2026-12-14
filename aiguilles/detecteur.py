"""Détection des aiguilles : renvoie une liste de (base, pointe) en pixels.

Deux façons de faire tourner le modèle YOLOv8-pose :
  - DetecteurYolo : le fichier .pt avec ultralytics + PyTorch (PC 64 bits) ;
  - DetecteurOnnx : le même modèle exporté en .onnx, lu par OpenCV seul. Sert sur le
    poste usine en Windows 32 bits, où PyTorch n'existe pas.
detecteur_pour() choisit tout seul : si ultralytics n'est pas installé, il prend le
fichier .onnx posé à côté du .pt (models/best.onnx à côté de models/best.pt).
Pour créer le .onnx : scripts/exporter_onnx.py (sur le PC perso).
"""
import json
from pathlib import Path

import cv2
import numpy as np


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


class DetecteurOnnx:
    """Modèle YOLOv8-pose exporté en ONNX, exécuté par OpenCV (pas besoin de PyTorch).
    Même pré-traitement que ultralytics : image mise au carré imgsz (bandes grises 114),
    puis tri des détections par confiance et fusion des doublons (NMS)."""

    def __init__(self, chemin_modele, confiance=0.4, imgsz=1280, iou=0.3):
        if not Path(chemin_modele).exists():
            raise FileNotFoundError(
                f"Modèle introuvable : {chemin_modele}. Exportez-le sur le PC perso "
                "(scripts/exporter_onnx.py) et copiez best.onnx dans le dossier models/.")
        self.net = cv2.dnn.readNetFromONNX(str(chemin_modele))
        self.confiance, self.imgsz, self.iou = confiance, imgsz, iou

    def __call__(self, image):
        h, w = image.shape[:2]
        t = self.imgsz
        r = min(t / h, t / w)
        nw, nh = int(round(w * r)), int(round(h * r))
        px, py = (t - nw) / 2, (t - nh) / 2
        carre = np.full((t, t, 3), 114, np.uint8)
        x0, y0 = int(round(px - 0.1)), int(round(py - 0.1))
        carre[y0:y0 + nh, x0:x0 + nw] = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = cv2.dnn.blobFromImage(carre, 1 / 255.0, (t, t), swapRB=True, crop=False)
        self.net.setInput(blob)
        sortie = self.net.forward()[0].T                 # (N, 4 + 1 + 3 * nb_points)
        sortie = sortie[sortie[:, 4] >= self.confiance]
        if not len(sortie):
            return []
        cx, cy, bw, bh = sortie[:, 0], sortie[:, 1], sortie[:, 2], sortie[:, 3]
        boites = np.stack([cx - bw / 2, cy - bh / 2, bw, bh], 1)
        garder = cv2.dnn.NMSBoxes(boites.tolist(), sortie[:, 4].tolist(), self.confiance, self.iou)
        pins = []
        for i in np.array(garder).reshape(-1):
            kp = sortie[i, 5:].reshape(-1, 3)
            pts = [((x - x0) / r, (y - y0) / r) for x, y, _ in kp[:2]]
            pins.append((tuple(map(float, pts[0])), tuple(map(float, pts[1]))))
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
        chemin_modele = Path(chemin_modele)
        onnx = chemin_modele.with_suffix(".onnx")
        if chemin_modele.suffix.lower() == ".onnx":
            _cache[cle] = DetecteurOnnx(chemin_modele, confiance, imgsz)
        else:
            try:
                import ultralytics  # noqa: F401  (absent sur le poste 32 bits)
                _cache[cle] = DetecteurYolo(chemin_modele, confiance, imgsz)
            except ImportError:
                _cache[cle] = DetecteurOnnx(onnx, confiance, imgsz)
    return _cache[cle]

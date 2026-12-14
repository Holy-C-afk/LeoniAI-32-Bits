"""Exporte models/best.pt en models/best.onnx (PC perso, après chaque entraînement).

Le fichier .onnx est le même modèle, lu par OpenCV seul : il sert sur le poste usine
en Windows 32 bits, où PyTorch / ultralytics ne s'installent pas.
    .venv\Scripts\python.exe scripts\exporter_onnx.py
(preparer_cle_usb.bat le lance tout seul). Les outils d'export (paquet « onnx ») sont
installés à part dans outils_onnx\, sans toucher à .venv.
"""
import argparse
import subprocess
import sys

import _chemin  # noqa: F401
from aiguilles.config import RACINE, charger_yaml, chemin

OUTILS = RACINE / "outils_onnx"

try:
    import onnx  # noqa: F401
except ImportError:
    if not OUTILS.exists():
        print("Installation des outils d'export ONNX dans outils_onnx\\ ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--target", str(OUTILS),
                               "onnx", "onnxslim", "protobuf", "ml_dtypes"])
    sys.path.append(str(OUTILS))

ap = argparse.ArgumentParser()
ap.add_argument("--modele", default=None, help="fichier .pt (par défaut celui de station.yaml)")
a = ap.parse_args()
cfg = charger_yaml("station.yaml")["detection"]
from ultralytics import YOLO

f = YOLO(str(chemin(a.modele or cfg["modele"]))).export(format="onnx", imgsz=int(cfg.get("imgsz", 1280)),
                                                         opset=12, simplify=True, dynamic=False)
print("Modèle exporté :", f)

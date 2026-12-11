"""Entraînement du modèle YOLOv8-pose sur l'export Roboflow.

1. Dans Roboflow : Export -> format "YOLOv8" (pose), télécharger le zip,
   le décompresser dans dataset/ (on doit avoir dataset/data.yaml).
2. python scripts/entrainer.py                    # repart de models/best.pt s'il existe
   python scripts/entrainer.py --depart yolov8n-pose.pt --epochs 150
Le meilleur modèle est copié dans models/best.pt (l'ancien est gardé en models/best_AAAAMMJJ_HHMM.pt).
"""
import argparse, shutil, time
import _chemin  # noqa: F401
from aiguilles.config import chemin


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="dataset/data.yaml")
    ap.add_argument("--depart", default=None, help="modèle de départ (défaut : models/best.pt sinon yolov8n-pose.pt)")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--batch", type=int, default=8)
    a = ap.parse_args()
    from ultralytics import YOLO
    best = chemin("models/best.pt")
    depart = a.depart or (str(best) if best.exists() else "yolov8n-pose.pt")
    print("Modèle de départ :", depart)
    r = YOLO(depart).train(data=str(chemin(a.data)), epochs=a.epochs, imgsz=a.imgsz, batch=a.batch,
                           project=str(chemin("models/runs")), name="pose", exist_ok=False,
                           fliplr=0.0)  # pas de miroir : garde la géométrie réelle
    nouveau = chemin(r.save_dir) / "weights" / "best.pt"
    if best.exists():
        shutil.copy(best, chemin(f"models/best_{time.strftime('%Y%m%d_%H%M')}.pt"))
    shutil.copy(nouveau, best)
    print("Nouveau modèle :", best)


if __name__ == "__main__":
    main()

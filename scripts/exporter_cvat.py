"""Exporte les annotations du projet CVAT « aiguilles » vers dataset/ au format YOLOv8-pose.

  python scripts/exporter_cvat.py

Lit les annotations directement dans CVAT (Docker, conteneur cvat_server), puis écrit :
  dataset/images/train + labels/train   <- tâches Bon et tordu (entraînement)
  dataset/images/val   + labels/val     <- tâche Test (validation)
  dataset/images/test  + labels/test    <- tâche Limite (contrôle final)
  dataset/data.yaml
Les photos d'origine (dataset/Photos_300) sont copiées, jamais modifiées.
Une ligne par aiguille : 0 cx cy w h  base_x base_y 2  pointe_x pointe_y 2  (valeurs entre 0 et 1).
"""
import json
import shutil
import subprocess

import _chemin  # noqa: F401
import cv2
from aiguilles.config import chemin

SPLITS = {"Bon": "train", "tordu": "train", "Test": "val", "Limite": "test"}
MARGE = 18  # px autour des 2 points pour la boîte

SCRIPT = r"""
import json
from cvat.apps.engine.models import Task, LabeledShape
out = {}
for t in Task.objects.filter(project_id=2):
    noms = {im.frame: im.path for im in t.data.images.all()}
    img = {}
    for p in LabeledShape.objects.filter(job__segment__task_id=t.id, parent__isnull=True, type='skeleton'):
        els = {e.label.name: e.points for e in p.elements.all() if not e.outside}
        if 'base' in els and 'pointe' in els:
            img.setdefault(noms[p.frame], []).append([els['base'], els['pointe']])
    out[t.name] = {'images': list(noms.values()), 'aiguilles': img}
print('JSON' + json.dumps(out))
"""


def lire_cvat():
    r = subprocess.run(["docker", "exec", "cvat_server", "python", "/home/django/manage.py",
                        "shell", "-c", SCRIPT], capture_output=True, text=True, check=True)
    ligne = [l for l in r.stdout.splitlines() if l.startswith("JSON")][-1]
    return json.loads(ligne[4:])


def main():
    donnees = lire_cvat()
    racine = chemin("dataset")
    for s in set(SPLITS.values()):
        for d in ("images", "labels"):
            dossier = racine / d / s
            if dossier.exists():
                shutil.rmtree(dossier)
            dossier.mkdir(parents=True)
    for tache, split in SPLITS.items():
        t = donnees[tache]
        n_aig = 0
        for nom in t["images"]:
            src = racine / nom  # Photos_300/...
            dest = nom.replace("Photos_300/", "").replace("/", "__")
            shutil.copy(src, racine / "images" / split / dest)
            h, w = cv2.imread(str(src)).shape[:2]
            lignes = []
            for (bx, by), (px, py) in t["aiguilles"].get(nom, []):
                x0, x1 = min(bx, px) - MARGE, max(bx, px) + MARGE
                y0, y1 = min(by, py) - MARGE, max(by, py) + MARGE
                lignes.append("0 %.6f %.6f %.6f %.6f %.6f %.6f 2 %.6f %.6f 2" % (
                    (x0 + x1) / 2 / w, (y0 + y1) / 2 / h, (x1 - x0) / w, (y1 - y0) / h,
                    bx / w, by / h, px / w, py / h))
            n_aig += len(lignes)
            (racine / "labels" / split / dest).with_suffix(".txt").write_text("\n".join(lignes) + "\n")
        print(f"{tache:7s} -> {split:5s} : {len(t['images'])} images, {n_aig} aiguilles")
    (racine / "data.yaml").write_text(
        f"path: {racine.as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        "kpt_shape: [2, 3]\nflip_idx: [0, 1]\nnames:\n  0: aiguille\n", encoding="utf-8")
    print("Écrit :", racine / "data.yaml")


if __name__ == "__main__":
    main()

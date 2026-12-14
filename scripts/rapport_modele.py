"""Rapport complet sur le modèle models/best.pt (Test = validation, Limite = contrôle).

  python scripts/rapport_modele.py
Écrit rapport_modele/rapport.md + graphiques PNG + images annotées.
Vérité terrain = annotations CVAT exportées dans dataset/labels/ (scripts/exporter_cvat.py).
"""
import json
import math
from pathlib import Path

import _chemin  # noqa: F401
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from aiguilles.config import References, charger_yaml, chemin
from aiguilles.detecteur import detecteur_pour
from aiguilles.mesure import mesurer

SORTIE = chemin("rapport_modele")
JEUX = {"Test": "val", "Limite": "test"}


def lire_verite(fichier, w, h):
    pins = []
    for l in Path(fichier).read_text().split("\n"):
        v = l.split()
        if len(v) >= 11:
            pins.append(((float(v[5]) * w, float(v[6]) * h), (float(v[8]) * w, float(v[9]) * h)))
    return pins


def apparier(gt, pr, dmax):
    """Associe chaque aiguille vraie à la prédite la plus proche (sur la base)."""
    paires, libres = [], set(range(len(pr)))
    for i, (gb, gp) in enumerate(gt):
        if not libres:
            break
        j = min(libres, key=lambda j: math.dist(gb, pr[j][0]) + math.dist(gp, pr[j][1]))
        if math.dist(gp, pr[j][1]) < dmax:
            paires.append((i, j))
            libres.discard(j)
    return paires


def matrice(ax, m, titre, lab=("OK", "NOK")):
    ax.imshow(m, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(m[i][j]), ha="center", va="center", fontsize=16,
                    color="white" if m[i][j] > np.max(m) / 2 else "black")
    ax.set_xticks([0, 1], [f"prédit {l}" for l in lab])
    ax.set_yticks([0, 1], [f"vrai {l}" for l in lab])
    ax.set_title(titre)


def main():
    SORTIE.mkdir(exist_ok=True)
    (SORTIE / "images").mkdir(exist_ok=True)
    cfg, refs = charger_yaml("station.yaml"), References()
    params = refs.params("defaut")
    seuil = params["seuil_deg"]
    det = detecteur_pour(chemin(cfg["detection"]["modele"]), cfg["detection"].get("confiance", 0.4),
                         cfg["detection"].get("imgsz", 1280))
    from ultralytics import YOLO
    yolo = YOLO(str(chemin(cfg["detection"]["modele"])))
    L = ["# Rapport du modèle de détection des aiguilles", "",
         f"Modèle : `models/best.pt` (entraîné sur Colab, Bon + tordu = 168 images). "
         f"Seuil d'inclinaison : {seuil}° (config/references.yaml, référence « defaut »).", ""]
    resume = {}
    for nom, split in JEUX.items():
        # 1. métriques YOLO standard
        r = yolo.val(data=str(chemin("dataset/data.yaml")), split=split, imgsz=1280, batch=4,
                     plots=False, verbose=False, project=str(SORTIE / "val"), name=split, exist_ok=True)
        # 2. points, angles, verdicts
        err_b, err_p, err_ang, err_dep = [], [], [], []
        pin_m = np.zeros((2, 2), int)
        img_m = np.zeros((2, 2), int)
        lignes_img, n_gt, n_pr, n_app = [], 0, 0, 0
        for f in sorted(chemin(f"dataset/images/{split}").glob("*.jpg")):
            im = cv2.imread(str(f))
            h, w = im.shape[:2]
            gt = lire_verite(chemin(f"dataset/labels/{split}") / (f.stem + ".txt"), w, h)
            pr = det(im)
            res_gt = mesurer(gt, params)
            res_pr = mesurer(pr, params)
            n_gt, n_pr = n_gt + len(gt), n_pr + len(pr)
            # les résultats de mesure sont triés : on apparie sur ces listes triées
            ag, ap = res_gt.aiguilles, res_pr.aiguilles
            paires = apparier([(a.base, a.pointe) for a in ag], [(a.base, a.pointe) for a in ap],
                              0.4 * res_gt.px_par_mm * params["pas_mm"])
            n_app += len(paires)
            for i, j in paires:
                g, p = ag[i], ap[j]
                err_b.append(math.dist(g.base, p.base))
                err_p.append(math.dist(g.pointe, p.pointe))
                err_ang.append(p.angle_deg - g.angle_deg)
                err_dep.append((p.decalage_mm - g.decalage_mm) * 1000)
                pin_m[int(g.nok)][int(p.nok)] += 1
            if "NOK" in f.stem:
                vrai = 1
            elif "OK" in f.stem:
                vrai = 0
            else:
                vrai = int(not res_gt.ok)  # Limite : verdict des annotations
            pred = int(not res_pr.ok)
            img_m[vrai][pred] += 1
            lignes_img.append((f.stem, "NOK" if vrai else "OK", "NOK" if pred else "OK",
                               max([a.angle_deg for a in ag] or [0]), max([a.angle_deg for a in ap] or [0]),
                               len(pr), res_pr.motif))
            for a in ap:
                b, p = tuple(map(int, a.base)), tuple(map(int, a.pointe))
                c = (0, 0, 255) if a.nok else (0, 200, 0)
                cv2.line(im, b, p, c, 3 if a.nok else 1)
                cv2.circle(im, b, 4, (0, 0, 255), -1)
                cv2.circle(im, p, 4, (0, 255, 0), -1)
                if a.nok:
                    cv2.putText(im, f"{a.angle_deg:.1f}", (p[0] + 8, p[1] - 8), 0, 0.8, (0, 0, 255), 2)
            cv2.putText(im, f"{'NOK' if pred else 'OK'}  {f.stem}", (190, 330), 0, 1.2,
                        (0, 0, 255) if pred else (0, 200, 0), 3)
            cv2.imwrite(str(SORTIE / "images" / f"{nom}_{f.stem}.jpg"), im[300:650, 170:1090])

        eb, ep, ea, ed = map(np.array, (err_b, err_p, err_ang, err_dep))
        resume[nom] = dict(eb=eb, ep=ep, ea=ea, pin=pin_m, img=img_m)
        juste = img_m[0][0] + img_m[1][1]
        L += [f"## {nom} ({len(lignes_img)} images, {n_gt} aiguilles annotées)", "",
              "### Détection (métriques YOLO)", "",
              "| | Précision | Rappel | mAP50 | mAP50-95 |", "|---|---|---|---|---|",
              f"| Boîtes | {r.box.mp:.3f} | {r.box.mr:.3f} | {r.box.map50:.3f} | {r.box.map:.3f} |",
              f"| Points (pose) | {r.pose.mp:.3f} | {r.pose.mr:.3f} | {r.pose.map50:.3f} | {r.pose.map:.3f} |", "",
              f"Aiguilles détectées : {n_pr} pour {n_gt} annotées ; appariées : {n_app} "
              f"({100 * n_app / max(n_gt, 1):.1f} %).", "",
              "### Précision des points (prédit comparé à l'annotation)", "",
              "| | Moyenne | Médiane | 95 % des cas sous | Max |", "|---|---|---|---|---|",
              f"| Erreur base (px) | {eb.mean():.1f} | {np.median(eb):.1f} | {np.percentile(eb, 95):.1f} | {eb.max():.1f} |",
              f"| Erreur pointe (px) | {ep.mean():.1f} | {np.median(ep):.1f} | {np.percentile(ep, 95):.1f} | {ep.max():.1f} |",
              f"| Erreur d'angle mesuré (°) | {np.abs(ea).mean():.2f} | {np.median(np.abs(ea)):.2f} | {np.percentile(np.abs(ea), 95):.2f} | {np.abs(ea).max():.2f} |",
              f"| Erreur de décalage (µm) | {np.abs(ed).mean():.0f} | {np.median(np.abs(ed)):.0f} | {np.percentile(np.abs(ed), 95):.0f} | {np.abs(ed).max():.0f} |", "",
              f"Échelle : environ {1 / res_gt.px_par_mm * 1000:.0f} µm par pixel.", "",
              f"### Verdict par aiguille (seuil {seuil}°)", "",
              "| | prédit OK | prédit NOK |", "|---|---|---|",
              f"| vraie OK | {pin_m[0][0]} | {pin_m[0][1]} (fausse alarme) |",
              f"| vraie NOK | {pin_m[1][0]} (ratée) | {pin_m[1][1]} |", "",
              f"### Verdict par image : {juste}/{len(lignes_img)} justes", "",
              "| | prédit OK | prédit NOK |", "|---|---|---|",
              f"| vrai OK | {img_m[0][0]} | {img_m[0][1]} (faux rejet) |",
              f"| vrai NOK | {img_m[1][0]} (défaut raté) | {img_m[1][1]} |", "",
              "| Image | Vrai | Prédit | Angle max annoté (°) | Angle max prédit (°) | Aiguilles vues | Motif |",
              "|---|---|---|---|---|---|---|"]
        L += [f"| {a} | {b} | {c} | {d:.1f} | {e:.1f} | {n} | {m} |" for a, b, c, d, e, n, m in lignes_img]
        L += [""]

    # graphiques
    fig, axs = plt.subplots(2, 2, figsize=(10, 9))
    for k, (nom, v) in enumerate(resume.items()):
        matrice(axs[k][0], v["pin"], f"{nom} : par aiguille")
        matrice(axs[k][1], v["img"], f"{nom} : par image")
    fig.tight_layout()
    fig.savefig(SORTIE / "matrices_confusion.png", dpi=110)
    fig, axs = plt.subplots(1, 3, figsize=(14, 4))
    for nom, v in resume.items():
        axs[0].hist(v["eb"], bins=30, alpha=0.6, label=nom)
        axs[1].hist(v["ep"], bins=30, alpha=0.6, label=nom)
        axs[2].hist(v["ea"], bins=40, alpha=0.6, label=nom)
    for ax, t in zip(axs, ["Erreur base (px)", "Erreur pointe (px)", "Erreur d'angle (°), prédit - annoté"]):
        ax.set_title(t)
        ax.legend()
    fig.tight_layout()
    fig.savefig(SORTIE / "erreurs.png", dpi=110)
    L += ["## Graphiques", "", "![matrices](matrices_confusion.png)", "", "![erreurs](erreurs.png)", "",
          "Images annotées par le modèle : dossier `images/` (rouge = aiguille NOK, avec son angle).", ""]
    (SORTIE / "rapport.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()

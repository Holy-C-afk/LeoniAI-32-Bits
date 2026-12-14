"""Archivage de chaque contrôle : images + détail JSON + ligne dans journal.csv.

resultats/
  journal.csv                         <- une ligne par connecteur (ouvrable dans Excel)
  2026-12-04/
    OK/  REF_20261204_113501_brut.png   (image caméra, servira à l'entraînement)
         REF_20261204_113501_annote.jpg (image avec le verdict)
         REF_20261204_113501.json       (angle de chaque aiguille)
    NOK/ ...
Avec un matricule (interface), il est ajouté au nom : REF_M213_20261204_113501_...
"""
import csv, json, re
from datetime import datetime
from pathlib import Path
import cv2

COLONNES = ["horodatage", "poste", "reference", "verdict", "motif", "nb_aiguilles",
            "nb_nok", "nb_manquantes", "angle_max_deg", "seuil_deg", "image_annotee"]


class Archive:
    def __init__(self, dossier, journal_csv, poste="", garder_brut=True):
        self.dossier, self.journal = Path(dossier), Path(journal_csv)
        self.poste, self.garder_brut = poste, garder_brut

    def enregistrer(self, reference, image_brute, image_annotee, res, matricule=""):
        t = datetime.now()
        verdict = "OK" if res.ok else "NOK"
        d = self.dossier / t.strftime("%Y-%m-%d") / verdict
        d.mkdir(parents=True, exist_ok=True)
        mat = re.sub(r"[^A-Za-z0-9\-]", "", matricule or "")
        base = f"{reference or 'INCONNU'}_{'M' + mat + '_' if mat else ''}{t.strftime('%Y%m%d_%H%M%S_%f')[:-3]}"
        if self.garder_brut:
            cv2.imwrite(str(d / f"{base}_brut.png"), image_brute)
        f_annote = d / f"{base}_annote.jpg"
        cv2.imwrite(str(f_annote), image_annotee, [cv2.IMWRITE_JPEG_QUALITY, 90])
        detail = dict(horodatage=t.isoformat(timespec="seconds"), poste=self.poste, reference=reference,
                      matricule=matricule,
                      verdict=verdict, motif=res.motif, seuil_deg=res.seuil_deg, px_par_mm=res.px_par_mm,
                      aiguilles=[dict(num=i, angle_deg=round(a.angle_deg, 2), decalage_mm=round(a.decalage_mm, 3),
                                      nok=a.nok, base=[round(v, 1) for v in a.base],
                                      pointe=[round(v, 1) for v in a.pointe])
                                 for i, a in enumerate(res.aiguilles, 1)])
        (d / f"{base}.json").write_text(json.dumps(detail, indent=1, ensure_ascii=False), encoding="utf-8")
        nouveau = not self.journal.exists()
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with open(self.journal, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            if nouveau:
                w.writerow(COLONNES)
            w.writerow([detail["horodatage"], self.poste, reference, verdict, res.motif,
                        len(res.aiguilles), res.nb_nok, res.nb_manquantes,
                        f"{max((a.angle_deg for a in res.aiguilles), default=0):.2f}",
                        res.seuil_deg, str(f_annote)])
        return f_annote

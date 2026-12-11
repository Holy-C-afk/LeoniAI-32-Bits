"""Journal de l'interface et export Excel.

Chaque contrôle fait par l'interface ajoute une ligne dans
    resultats/interface/AAAA-MM-JJ.csv
(avec matricule, n° de série, remarque, prise...). Le bouton Excel transforme
le fichier du jour en  resultats/excel/controles_AAAA-MM-JJ.xlsx.
"""
import csv
from datetime import datetime
from pathlib import Path

COLONNES = ["id", "date", "heure", "poste", "matricule", "reference", "controle_n", "prise",
            "serie_lot", "remarque", "verdict", "motif", "nb_aiguilles", "nb_nok", "nb_manquantes",
            "angle_max_deg", "seuil_deg", "nettete", "image_annotee"]

TITRES = {"id": "Id", "date": "Date", "heure": "Heure", "poste": "Poste", "matricule": "Matricule",
          "reference": "Référence", "controle_n": "Contrôle n°", "prise": "Prise",
          "serie_lot": "N° série / lot", "remarque": "Remarque", "verdict": "Verdict", "motif": "Motif",
          "nb_aiguilles": "Aiguilles vues", "nb_nok": "Aiguilles NOK", "nb_manquantes": "Manquantes",
          "angle_max_deg": "Angle max (°)", "seuil_deg": "Seuil (°)", "nettete": "Netteté",
          "image_annotee": "Image"}


class Journal:
    def __init__(self, dossier_resultats):
        self.racine = Path(dossier_resultats)
        self.dossier = self.racine / "interface"

    def fichier(self, jour=None):
        jour = jour or datetime.now().strftime("%Y-%m-%d")
        return self.dossier / f"{jour}.csv"

    def lire(self, jour=None):
        f = self.fichier(jour)
        if not f.exists():
            return []
        with open(f, newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh, delimiter=";"))

    def _ecrire(self, lignes, jour=None):
        self.dossier.mkdir(parents=True, exist_ok=True)
        with open(self.fichier(jour), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, COLONNES, delimiter=";", extrasaction="ignore")
            w.writeheader()
            w.writerows(lignes)

    def ajouter(self, ligne):
        """Ajoute un contrôle ; renvoie son id."""
        t = datetime.now()
        ligne = dict(ligne, id=t.strftime("%Y%m%d%H%M%S%f"), date=t.strftime("%Y-%m-%d"),
                     heure=t.strftime("%H:%M:%S"))
        f = self.fichier()
        nouveau = not f.exists()
        self.dossier.mkdir(parents=True, exist_ok=True)
        with open(f, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, COLONNES, delimiter=";", extrasaction="ignore")
            if nouveau:
                w.writeheader()
            w.writerow(ligne)
        return ligne["id"]

    def modifier(self, id_ligne, **champs):
        """Complète un contrôle déjà enregistré (n° de série, remarque)."""
        jour = f"{id_ligne[:4]}-{id_ligne[4:6]}-{id_ligne[6:8]}"
        lignes = self.lire(jour)
        for l in lignes:
            if l["id"] == id_ligne:
                l.update(champs)
                self._ecrire(lignes, jour)
                return True
        return False

    def exporter_excel(self, jour=None):
        """Crée le fichier Excel du jour. Renvoie son chemin."""
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        jour = jour or datetime.now().strftime("%Y-%m-%d")
        lignes = self.lire(jour)
        cols = [c for c in COLONNES if c != "id"]
        wb = Workbook()
        ws = wb.active
        ws.title = f"Contrôles {jour}"
        ws.append([TITRES[c] for c in cols])
        entete = PatternFill("solid", fgColor="1E2A3D")
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = entete
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        vert, rouge = PatternFill("solid", fgColor="C6EFCE"), PatternFill("solid", fgColor="FFC7CE")
        nombres = {"controle_n", "prise", "nb_aiguilles", "nb_nok", "nb_manquantes",
                   "angle_max_deg", "seuil_deg", "nettete"}
        iv = cols.index("verdict") + 1
        for l in lignes:
            vals = []
            for c in cols:
                v = l.get(c, "")
                if c in nombres and v not in ("", None):
                    try:
                        v = float(v) if "." in str(v) else int(v)
                    except ValueError:
                        pass
                vals.append(v)
            ws.append(vals)
            cel = ws.cell(row=ws.max_row, column=iv)
            cel.fill = vert if l.get("verdict") == "OK" else rouge
            cel.font = Font(bold=True)
        largeurs = {"date": 11, "heure": 9, "poste": 16, "matricule": 11, "reference": 24,
                    "controle_n": 10, "prise": 7, "serie_lot": 16, "remarque": 30, "verdict": 9,
                    "motif": 34, "image_annotee": 60}
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(i)].width = largeurs.get(c, 12)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

        # Petit résumé du jour
        r = wb.create_sheet("Résumé")
        nb = len(lignes)
        nok = sum(1 for l in lignes if l.get("verdict") != "OK")
        r.append(["Date", jour])
        r.append(["Contrôles", nb])
        r.append(["OK", nb - nok])
        r.append(["NOK", nok])
        r.append(["Taux NOK", f"{100 * nok / nb:.1f} %" if nb else "-"])
        for row in r.iter_rows(min_col=1, max_col=1):
            row[0].font = Font(bold=True)
        r.column_dimensions["A"].width = 14
        r.column_dimensions["B"].width = 14

        d = self.racine / "excel"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"controles_{jour}.xlsx"
        try:
            wb.save(f)
        except PermissionError:  # fichier déjà ouvert dans Excel
            f = d / f"controles_{jour}_{datetime.now().strftime('%H%M%S')}.xlsx"
            wb.save(f)
        return f

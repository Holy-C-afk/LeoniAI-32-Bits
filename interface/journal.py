"""Journal de l'interface et export Excel.

Chaque contrôle fait par l'interface ajoute une ligne dans
    resultats/interface/AAAA-MM-JJ.csv
(avec matricule, n° de série, remarque, prise, chemins des images...). Après chaque
faisceau et à la fermeture, l'écran transforme le fichier du jour en  resultats/excel/controles_AAAA-MM-JJ.xlsx,
avec une miniature de l'image annotée sur chaque ligne et des liens vers les images.
"""
import io
import csv
from datetime import datetime
from pathlib import Path

COLONNES = ["id", "date", "heure", "poste", "matricule", "equipe", "reference", "compteur", "connecteur",
            "etiquette", "controle_n", "prise",
            "serie_lot", "remarque", "verdict", "verdict_camera", "correction", "superviseur", "motif", "nb_aiguilles", "nb_nok", "nb_manquantes",
            "angle_max_deg", "aiguilles_defaut", "seuil_deg", "nettete", "image_annotee", "image_brute"]

# Ordre des colonnes dans Excel ("apercu" = miniature de l'image annotée)
COLONNES_EXCEL = ["date", "heure", "matricule", "equipe", "reference", "compteur", "connecteur", "controle_n", "prise",
                  "serie_lot", "remarque",
                  "verdict", "verdict_camera", "correction", "superviseur", "apercu", "motif", "aiguilles_defaut", "angle_max_deg", "nb_aiguilles", "nb_nok",
                  "nb_manquantes", "seuil_deg", "nettete", "poste", "image_annotee", "image_brute"]
LARGEUR_APERCU = 200      # pixels

# Une ligne par faisceau dans  resultats/interface/faisceaux_AAAA-MM-JJ.csv
COLONNES_FAISCEAU = ["id", "date", "heure", "poste", "matricule", "equipe", "reference", "compteur", "etiquette", "nb_connecteurs",
                     "nb_ok", "nb_nok", "verdict", "connecteurs_nok", "corriges"]
TITRES_FAISCEAU = {"id": "Id", "date": "Date", "heure": "Heure", "poste": "Poste", "matricule": "Matricule",
                   "equipe": "Équipe", "reference": "Référence",
                   "compteur": "Compteur", "etiquette": "Étiquette lue", "nb_connecteurs": "Connecteurs", "nb_ok": "OK", "nb_nok": "NOK",
                   "verdict": "Verdict faisceau", "connecteurs_nok": "Connecteurs NOK",
                   "corriges": "Corrigés par opérateur"}

TITRES = {"id": "Id", "date": "Date", "heure": "Heure", "poste": "Poste", "matricule": "Matricule",
          "equipe": "Équipe", "reference": "Référence", "compteur": "Compteur faisceau", "connecteur": "Connecteur", "etiquette": "Étiquette lue",
          "controle_n": "Contrôle n°", "prise": "Prise",
          "serie_lot": "N° série / lot", "remarque": "Remarque", "verdict": "Verdict", "motif": "Motif",
          "verdict_camera": "Verdict caméra", "correction": "Correction opérateur",
          "superviseur": "Autorisé par",
          "nb_aiguilles": "Aiguilles vues", "nb_nok": "Aiguilles NOK", "nb_manquantes": "Manquantes",
          "angle_max_deg": "Angle max (°)", "seuil_deg": "Seuil (°)", "nettete": "Netteté",
          "aiguilles_defaut": "Aiguilles en défaut", "apercu": "Image",
          "image_annotee": "Image annotée", "image_brute": "Image brute"}


_miniatures = {}      # (image, date du fichier) -> JPEG réduit : une image n'est lue qu'une fois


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
        if not nouveau:                       # fichier d'une ancienne version : on ajoute les colonnes
            with open(f, newline="", encoding="utf-8-sig") as fh:
                entete = next(csv.reader(fh, delimiter=";"), [])
            if entete != COLONNES:
                self._ecrire(self.lire())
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

    # ---------------------------------------------------------------- faisceaux
    def fichier_faisceaux(self, jour=None):
        jour = jour or datetime.now().strftime("%Y-%m-%d")
        return self.dossier / f"faisceaux_{jour}.csv"

    def lire_faisceaux(self, jour=None):
        f = self.fichier_faisceaux(jour)
        if not f.exists():
            return []
        with open(f, newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh, delimiter=";"))

    def faisceau(self, ligne, id_ligne=None):
        """Enregistre (ou corrige, si id_ligne est donné) le verdict d'un faisceau ; renvoie son id."""
        t = datetime.now()
        lignes = self.lire_faisceaux()
        for l in lignes:
            if id_ligne and l["id"] == id_ligne:
                l.update(ligne)
                break
        else:
            id_ligne = t.strftime("%Y%m%d%H%M%S%f")
            lignes.append(dict(ligne, id=id_ligne, date=t.strftime("%Y-%m-%d"), heure=t.strftime("%H:%M:%S")))
        self.dossier.mkdir(parents=True, exist_ok=True)
        with open(self.fichier_faisceaux(), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, COLONNES_FAISCEAU, delimiter=";", extrasaction="ignore")
            w.writeheader()
            w.writerows(lignes)
        return id_ligne

    def exporter_excel(self, jour=None):
        """Crée le fichier Excel du jour (une ligne par contrôle, OK et NOK). Renvoie son chemin."""
        from openpyxl import Workbook
        from openpyxl.drawing.image import Image as ImageXl
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        jour = jour or datetime.now().strftime("%Y-%m-%d")
        lignes = self.lire(jour)
        cols = COLONNES_EXCEL
        wb = Workbook()
        ws = wb.active
        ws.title = f"Contrôles {jour}"
        ws.append([TITRES[c] for c in cols])
        entete = PatternFill("solid", fgColor="1E2A3D")
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = entete
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 30
        vert, rouge = PatternFill("solid", fgColor="C6EFCE"), PatternFill("solid", fgColor="FFC7CE")
        nombres = {"controle_n", "prise", "nb_aiguilles", "nb_nok", "nb_manquantes",
                   "angle_max_deg", "seuil_deg", "nettete"}
        idx = {c: i + 1 for i, c in enumerate(cols)}
        lien = Font(color="0563C1", underline="single")
        milieu = Alignment(vertical="center", wrap_text=True)
        manquantes = 0
        for l in lignes:
            vals = []
            for c in cols:
                v = l.get(c) or ""
                if c in nombres and v != "":
                    try:
                        v = float(v) if "." in str(v) else int(v)
                    except ValueError:
                        pass
                if c in ("apercu", "image_annotee", "image_brute"):
                    v = ""
                vals.append(v)
            ws.append(vals)
            n = ws.max_row
            for cel in ws[n]:
                cel.alignment = milieu
            cel = ws.cell(row=n, column=idx["verdict"])
            cel.fill = vert if l.get("verdict") == "OK" else rouge
            cel.font = Font(bold=True)
            cel.alignment = Alignment(horizontal="center", vertical="center")
            # liens cliquables vers les images enregistrées
            for c in ("image_annotee", "image_brute"):
                chemin_img = l.get(c) or ""
                if chemin_img and Path(chemin_img).exists():
                    cel = ws.cell(row=n, column=idx[c], value="Ouvrir")
                    cel.hyperlink = Path(chemin_img).resolve().as_uri()
                    cel.font = lien
            # miniature de l'image annotée
            img = self._miniature(l.get("image_annotee") or "")
            if img is not None:
                xl = ImageXl(img)
                ws.add_image(xl, f"{get_column_letter(idx['apercu'])}{n}")
                ws.row_dimensions[n].height = xl.height * 0.75 + 6     # pixels -> points
            elif l.get("image_annotee"):
                manquantes += 1
                ws.cell(row=n, column=idx["apercu"], value="image introuvable")

        largeurs = {"date": 11, "heure": 9, "poste": 16, "matricule": 11, "reference": 22,
                    "controle_n": 9, "prise": 7, "serie_lot": 14, "remarque": 24, "verdict": 9, "compteur": 14, "connecteur": 10,
                    "apercu": LARGEUR_APERCU / 7 + 2, "correction": 30, "verdict_camera": 14, "superviseur": 18, "motif": 30, "aiguilles_defaut": 24,
                    "image_annotee": 13, "image_brute": 13}
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(i)].width = largeurs.get(c, 11)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

        # Une ligne par faisceau
        fx = self.lire_faisceaux(jour)
        if fx:
            wf = wb.create_sheet("Faisceaux")
            cf = [c for c in COLONNES_FAISCEAU if c != "id"]
            wf.append([TITRES_FAISCEAU[c] for c in cf])
            for c in wf[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = entete
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            for l in fx:
                wf.append([l.get(c, "") for c in cf])
                cel = wf.cell(row=wf.max_row, column=cf.index("verdict") + 1)
                cel.fill = vert if l.get("verdict") == "OK" else rouge
                cel.font = Font(bold=True)
            for i, c in enumerate(cf, 1):
                wf.column_dimensions[get_column_letter(i)].width = {"reference": 22, "compteur": 16, "poste": 16,
                                                                    "verdict": 16, "connecteurs_nok": 22, "corriges": 30}.get(c, 11)
            wf.freeze_panes = "A2"

        # Petit résumé du jour
        r = wb.create_sheet("Résumé")
        nb = len(lignes)
        nok = sum(1 for l in lignes if l.get("verdict") != "OK")
        r.append(["Date", jour])
        r.append(["Contrôles", nb])
        r.append(["OK", nb - nok])
        r.append(["NOK", nok])
        r.append(["Taux NOK", f"{100 * nok / nb:.1f} %" if nb else "-"])
        if fx:
            r.append(["Faisceaux", len(fx)])
            r.append(["Faisceaux OK", sum(1 for l in fx if l.get("verdict") == "OK")])
            r.append(["Faisceaux NOK", sum(1 for l in fx if l.get("verdict") == "NOK")])
        r.append(["Images", str(self.racine.resolve() / jour)])
        if manquantes:
            r.append(["Images introuvables", manquantes])
        for row in r.iter_rows(min_col=1, max_col=1):
            row[0].font = Font(bold=True)
        r.column_dimensions["A"].width = 20
        r.column_dimensions["B"].width = 60

        d = self.racine / "excel"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"controles_{jour}.xlsx"
        try:
            wb.save(f)
        except PermissionError:  # fichier déjà ouvert dans Excel
            f = d / f"controles_{jour}_{datetime.now().strftime('%H%M%S')}.xlsx"
            wb.save(f)
        return f

    @staticmethod
    def _miniature(chemin_img):
        """Image annotée réduite (JPEG en mémoire) pour Excel, ou None si absente."""
        if not chemin_img or not Path(chemin_img).exists():
            return None
        try:
            cle = (chemin_img, Path(chemin_img).stat().st_mtime_ns)
            if cle not in _miniatures:
                from PIL import Image as ImagePil
                with ImagePil.open(chemin_img) as im:
                    im.draft("RGB", (LARGEUR_APERCU, LARGEUR_APERCU))   # décodage JPEG réduit, bien plus rapide
                    im = im.convert("RGB")
                    im.thumbnail((LARGEUR_APERCU, LARGEUR_APERCU))
                    tampon = io.BytesIO()
                    im.save(tampon, "JPEG", quality=80)
                _miniatures[cle] = tampon.getvalue()
            return io.BytesIO(_miniatures[cle])
        except Exception:
            return None

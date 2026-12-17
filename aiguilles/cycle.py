"""Règles du cycle d'un faisceau, sans écran ni caméra (testées dans tests/test_cycle.py).

Un faisceau = plusieurs connecteurs (6). L'écran (interface/) appelle ces fonctions ; ici il n'y a
ni Qt, ni OpenCV, ni fichier : seulement les règles.
Cycle manuel par connecteur : poser -> touche 7 (contrôle) -> retirer -> poser le suivant.
"""

EQUIPES = {"1": "A", "2": "B", "3": "C"}    # touche -> équipe imprimée sur l'étiquette


def nouveau_faisceau(reference, compteur, etiquette, n, dossier):
    return dict(reference=reference, compteur=compteur, etiquette=etiquette, n=max(1, int(n)), courant=1,
                verdicts={}, corriges={}, id_ligne=None, dossier=dossier)


def termine(fx):
    return bool(fx) and len(fx["verdicts"]) >= fx["n"]


def connecteurs_nok(fx):
    return [k for k in sorted(fx["verdicts"]) if not fx["verdicts"][k]]


def noter(fx, ok):
    """Verdict de la caméra pour le connecteur courant ; une nouvelle photo efface sa correction."""
    fx["verdicts"][fx["courant"]] = bool(ok)
    fx["corriges"].pop(fx["courant"], None)


def corriger(fx, numero, camera_ok, appliquer):
    """Touche 4 : appliquer=True inverse le verdict de la caméra, False annule la correction.
    Renvoie le verdict final du connecteur."""
    final = (not camera_ok) if appliquer else bool(camera_ok)
    fx["verdicts"][numero] = final
    if appliquer:
        fx["corriges"][numero] = bool(camera_ok)
    else:
        fx["corriges"].pop(numero, None)
    return final


def attente_operateur(etat, fx, pose_vu):
    """Cycle manuel : ce que l'opérateur doit faire avant que la touche 7 soit permise ("" = permise)."""
    if fx and etat == "resultat" and not termine(fx):
        return "Retirez le connecteur"
    if fx and etat == "pret" and not pose_vu:
        return "Posez le connecteur"
    return ""


class Presence:
    """Le connecteur est-il là ? D'après le nombre d'aiguilles que voit la caméra.
    Retiré : deux vérifications de suite avec moins du quart des aiguilles. Posé : au moins la moitié."""

    def __init__(self):
        self.vides = 0

    def oublier(self):
        self.vides = 0

    def _vide_confirme(self, nb, attendu):
        self.vides = self.vides + 1 if nb < max(1, attendu // 4) else 0
        return self.vides >= 2

    def retrait(self, nb, attendu):
        """Après le verdict : vrai une fois que le connecteur est retiré."""
        if not self._vide_confirme(nb, attendu):
            return False
        self.vides = 0
        return True

    def pose(self, nb, attendu, pose_vu):
        """Avant le contrôle : nouvel état « posé » à partir de l'ancien."""
        vide = self._vide_confirme(nb, attendu)
        if not pose_vu:
            return nb >= max(1, attendu // 2)
        return not vide

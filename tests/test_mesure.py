"""Tests du calcul d'angle :  python -m pytest tests  (ou python tests/test_mesure.py)"""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aiguilles.mesure import hors_limite, mesurer, mesurer_face


def grille(nx=8, ny=2, pas_px=110.0, perspective=0.03):
    """Connecteur simulé : aiguilles droites + parallaxe linéaire (caméra pas tout à fait dans l'axe)."""
    pins = []
    for j in range(ny):
        for i in range(nx):
            b = (300 + i * pas_px, 900 + j * 150)
            d = (perspective * (b[0] - 700), perspective * (b[1] - 950))
            pins.append([b, (b[0] + d[0], b[1] + d[1])])
    return pins


def test_droites_ok():
    res = mesurer_face(grille(), 4, 2.2, 5, nb_attendu=16)
    assert res.ok, res.motif
    assert max(a.angle_deg for a in res.aiguilles) < 0.5


def test_une_pliee_6deg_nok():
    pins = grille()
    px_mm = 110 / 2.2
    dec = 5 * math.sin(math.radians(6)) * px_mm
    b, p = pins[5]; pins[5] = [b, (p[0] + dec, p[1])]
    res = mesurer_face(pins, 4, 2.2, 5, nb_attendu=16)
    assert not res.ok and res.nb_nok == 1
    pliee = max(res.aiguilles, key=lambda a: a.angle_deg)
    assert 5.0 < pliee.angle_deg < 7.0, pliee.angle_deg


def test_pliee_3deg_ok():
    pins = grille()
    dec = 5 * math.sin(math.radians(3)) * 50
    b, p = pins[9]; pins[9] = [b, (p[0], p[1] + dec)]
    assert mesurer_face(pins, 4, 2.2, 5, nb_attendu=16).ok


def test_manquante_nok():
    pins = grille()[:-1]
    res = mesurer_face(pins, 4, 2.2, 5, nb_attendu=16)
    assert not res.ok and res.nb_manquantes == 1


def _pliee(num, deg, nb=16):
    pins = grille()[:nb]
    b, p = pins[num - 1]
    pins[num - 1] = [b, (p[0] + 5 * math.sin(math.radians(deg)) * 50, p[1])]
    return mesurer(pins, dict(seuil_deg=3, pas_mm=2.2, longueur_mm=5, nb_aiguilles=16,
                              seuils_aiguilles={8: {"droite": 7}, 16: {"droite": 7}}))


def test_seuil_par_aiguille():
    assert _pliee(8, 6).ok and _pliee(16, 6).ok      # seuil propre à ces aiguilles
    assert not _pliee(7, 6).ok                       # les autres gardent le seuil général
    assert not _pliee(8, 9).ok                       # au-delà de leur seuil : NOK
    assert not _pliee(8, -6).ok and not _pliee(16, -6).ok   # vers la gauche : seuil général
    assert _pliee(8, 6).seuils_texte.startswith("3 (n°8 : 7")


def test_seuil_par_aiguille_ignore_si_manquante():
    r = _pliee(8, 6, nb=15)                          # numéros peut-être décalés : seuil général
    assert r.nb_nok == 1 and r.nb_manquantes == 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)


def test_limite_incluse():
    assert hors_limite(2.2, 2.2) and hors_limite(2.16, 2.2) and hors_limite(-2.3, 2.2)
    assert not hors_limite(2.1, 2.2)

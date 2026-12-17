"""Règles du cycle : pures, sans écran ni caméra."""
from aiguilles import cycle


def faisceau(n=2):
    return cycle.nouveau_faisceau("REF", "1", "etiq", n, "d")


def test_verdicts_et_fin():
    fx = faisceau()
    cycle.noter(fx, True)
    assert not cycle.termine(fx)
    fx["courant"] = 2
    cycle.noter(fx, False)
    assert cycle.termine(fx) and cycle.connecteurs_nok(fx) == [2]


def test_correction_et_annulation():
    fx = faisceau()
    cycle.noter(fx, False)
    assert cycle.corriger(fx, 1, False, True) is True and fx["corriges"] == {1: False}
    assert cycle.corriger(fx, 1, False, False) is False and fx["corriges"] == {}
    cycle.corriger(fx, 1, False, True)
    cycle.noter(fx, False)                              # nouvelle photo
    assert fx["verdicts"][1] is False and fx["corriges"] == {}


def test_touche_7_permise_selon_l_etape():
    fx = faisceau()
    assert cycle.attente_operateur("pret", fx, False) == "Posez le connecteur"
    assert cycle.attente_operateur("pret", fx, True) == ""
    assert cycle.attente_operateur("resultat", fx, True) == "Retirez le connecteur"
    fx["verdicts"] = {1: True, 2: True}
    assert cycle.attente_operateur("resultat", fx, True) == ""      # 7 = valider


def test_presence():
    p = cycle.Presence()
    assert not p.retrait(0, 16) and not p.retrait(16, 16) and not p.retrait(0, 16) and p.retrait(3, 16)
    assert p.pose(7, 16, False) is False and p.pose(8, 16, False) is True
    assert p.pose(0, 16, True) is True and p.pose(0, 16, True) is False

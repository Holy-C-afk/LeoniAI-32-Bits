from aiguilles.reference import decouper_etiquette


def test_reference_connue_puis_compteur():
    assert decouper_etiquette("REF-16V-BLANC000123", ["defaut", "REF-16V-BLANC"]) == ("REF-16V-BLANC", "000123")
    assert decouper_etiquette("REF-16V-BLANC 42", ["REF-16V-BLANC"]) == ("REF-16V-BLANC", "42")


def test_separateur():
    assert decouper_etiquette("ABC123;0042") == ("ABC123", "0042")
    assert decouper_etiquette("ABC123 0042") == ("ABC123", "0042")


def test_sans_compteur():
    assert decouper_etiquette("ABC123") == ("ABC123", "")

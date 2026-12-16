from aiguilles.reference import decouper_etiquette


def test_reference_connue_puis_compteur():
    assert decouper_etiquette("REF-16V-BLANC000123", ["defaut", "REF-16V-BLANC"]) == ("REF-16V-BLANC", "000123")
    assert decouper_etiquette("REF-16V-BLANC 42", ["REF-16V-BLANC"]) == ("REF-16V-BLANC", "42")


def test_separateur():
    assert decouper_etiquette("ABC123;0042") == ("ABC123", "0042")
    assert decouper_etiquette("ABC123 0042") == ("ABC123", "0042")


def test_sans_compteur():
    assert decouper_etiquette("ABC123") == ("ABC123", "")


def test_etiquette_leoni():
    # DataMatrix du faisceau : REF 293891156R, compteur = date/heure 14.12.26 12:34:23
    assert decouper_etiquette("293891156RT261214123423") == ("293891156R", "261214123423")
    assert decouper_etiquette(" 293891156RT261214123423\r\n", ["293891156R"]) == ("293891156R", "261214123423")


def test_etiquette_avec_lettre_c():
    assert decouper_etiquette("293891156RT261215204111C") == ("293891156R", "261215204111")

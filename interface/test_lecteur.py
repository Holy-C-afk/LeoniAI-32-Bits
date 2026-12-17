"""Test de la douchette : on scanne l'étiquette (démo), puis le contrôle des 6 connecteurs
se lance avec l'impression coupée et le faisceau forcé NOK (rien n'est imprimé).
Archive à part dans resultats_essai\\. Lancer avec autres_lanceurs\\TEST_LECTEUR.bat.

    python -m interface.test_lecteur              scan puis contrôle
    python -m interface.test_lecteur --scan-seul  scan seulement
"""
import re
import sys

from aiguilles.config import References
from aiguilles.reference import decouper_etiquette


def lire_etiquette():
    """Demande un scan et dit ce qui a été compris. Renvoie le texte si c'est bon, sinon None."""
    print("\n=== TEST DU LECTEUR ===")
    print("Scannez l'etiquette (demo ou faisceau), puis attendez...")
    texte = input("> ").strip()
    ref, compteur = decouper_etiquette(texte, [k for k in References().data if k != "defaut"])
    print(f"\nTexte recu      : {texte!r}")
    print(f"Reference lue   : {ref or '-'}")
    print(f"Compteur lu     : {compteur or '-'}")
    if re.fullmatch(r"\d{9}[A-Z]", ref or "") and re.fullmatch(r"\d{12}", compteur or ""):
        print("RESULTAT : OK, le lecteur lit bien l'etiquette.")
        return texte
    print("RESULTAT : PAS RECONNU.")
    if any(c in texte for c in "&é\"'(è_çà"):
        print("Des symboles a la place des chiffres : le lecteur est regle en clavier QWERTY")
        print("alors que Windows est en AZERTY (ou l'inverse). Changez le reglage du lecteur.")
    elif not texte:
        print("Rien recu : le lecteur est-il branche ? Envoie-t-il Entree apres le code ?")
    return None


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    texte = lire_etiquette()
    if texte is None or "--scan-seul" in argv:
        input("\nAppuyez sur Entree pour fermer.")
        return 0 if texte else 1
    input("\nAppuyez sur Entree pour lancer le controle des 6 connecteurs (rien ne sera imprime).")
    from interface.fenetre import main as interface
    return interface(["--essai", "--matricule", "TEST", "--equipe", "T", "--test-lecteur", "--etiquette", texte])


if __name__ == "__main__":
    sys.exit(main())

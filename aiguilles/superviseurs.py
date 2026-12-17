"""QR des superviseurs : seuls eux autorisent de changer un verdict (touche 4).

config/superviseurs.yaml : { code: nom }. Le code commence par « SUP » : il ne peut pas être tapé
au pavé numérique de l'opérateur, il faut le scanner. Pour retirer un superviseur : effacer sa ligne.
"""
import secrets
from pathlib import Path

import yaml

PREFIXE = "SUP"


def est_code(texte):
    return str(texte).strip().upper().startswith(PREFIXE)


def charger(fichier):
    try:
        donnees = yaml.safe_load(Path(fichier).read_text(encoding="utf-8-sig")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return {str(c).strip().upper(): str(n) for c, n in donnees.items() if est_code(c)}


def reconnaitre(texte, fichier):
    """Nom du superviseur dont c'est le code, sinon None (le fichier est relu à chaque scan)."""
    return charger(fichier).get(str(texte).strip().upper())


def ajouter(nom, fichier):
    """Crée un code pour ce superviseur (l'ancien QR du même nom ne marche plus) et le renvoie."""
    tous = {c: n for c, n in charger(fichier).items() if n.lower() != nom.lower()}
    code = PREFIXE + f"{secrets.randbelow(10 ** 12):012d}"
    tous[code] = nom
    Path(fichier).parent.mkdir(parents=True, exist_ok=True)
    Path(fichier).write_text("# Superviseurs autorisés à changer un verdict (code : nom)\n"
                             + yaml.safe_dump(tous, allow_unicode=True), encoding="utf-8")
    return code

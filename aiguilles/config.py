"""Lecture des fichiers de configuration (config/*.yaml)."""
from pathlib import Path
import yaml

RACINE = Path(__file__).resolve().parent.parent


def charger_yaml(nom):
    with open(RACINE / "config" / nom, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def chemin(p):
    """Chemin relatif à la racine du projet -> chemin absolu."""
    if p is None:
        return None
    p = Path(p)
    return p if p.is_absolute() else RACINE / p


class References:
    """Paramètres par référence ; une référence inconnue prend 'defaut'."""

    def __init__(self, data=None):
        self.data = data if data is not None else charger_yaml("references.yaml")

    def params(self, reference):
        p = dict(self.data.get("defaut", {}))
        connue = reference in self.data
        p.update(self.data.get(reference, {}) or {})
        p["connue"] = connue
        return p

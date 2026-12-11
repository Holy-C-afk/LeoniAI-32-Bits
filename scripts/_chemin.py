# Permet de lancer les scripts depuis n'importe où : ajoute la racine du projet au chemin Python.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

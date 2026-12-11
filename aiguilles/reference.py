"""Lecture de la référence du connecteur (étiquette de la machine précédente).

  douchette : lecteur de code-barres USB. Il se comporte comme un clavier :
              il "tape" le code puis Entrée. Le plus fiable et le moins cher.
  camera    : code-barres / QR / DataMatrix décodé dans une image caméra (zxing-cpp).
  manuel    : l'opérateur tape la référence.
Une étiquette en texte seul (sans code) demanderait de l'OCR : à éviter si possible,
demandez plutôt que la machine précédente imprime un code-barres ou un DataMatrix.
"""
import re


def nettoyer(texte):
    return re.sub(r"[^A-Za-z0-9._\-]", "", (texte or "").strip())


def lire_clavier(invite="Scannez l'étiquette (ou tapez la référence) puis Entrée : "):
    """Douchette ou saisie manuelle : même chose côté programme."""
    return nettoyer(input(invite))


def decoder_image(image):
    """Renvoie le premier code-barres/DataMatrix trouvé dans l'image, ou None."""
    import zxingcpp
    codes = zxingcpp.read_barcodes(image)
    return nettoyer(codes[0].text) if codes else None

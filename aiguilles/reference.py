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


def decouper_etiquette(texte, references_connues=()):
    """Étiquette du faisceau -> (référence, compteur).

    0. étiquette Leoni « référence + T + 12 chiffres » (293891156RT261214123423 -> 293891156R, 261214123423) ;
    1. si l'étiquette commence par une référence connue (references.yaml), le reste est le compteur ;
    2. sinon on coupe au premier séparateur (espace, ; | / ou tabulation) ;
    3. sinon toute l'étiquette est la référence, sans compteur.
    """
    texte = re.sub(r"^CA(?:-|(?=\d))", "", (texte or "").strip(), flags=re.I)  # « CA- » : préfixe, pas la référence
    # Étiquette Leoni : référence + "T" + compteur AAMMJJhhmmss, ex. 293891156RT261214123423
    # (le C final des étiquettes imprimées auparavant reste accepté)
    m = re.match(r"^([A-Za-z0-9]+?)T(\d{12})C?$", nettoyer(texte))
    if m:
        return m.group(1), m.group(2)
    for ref in sorted((str(r) for r in references_connues), key=len, reverse=True):
        if ref and texte.upper().startswith(ref.upper()):
            return ref, nettoyer(texte[len(ref):].strip(" -_;|/\t:"))
    m = re.match(r"^(\S+?)\s*[ ;|/\t]\s*(.+)$", texte)
    if m:
        return nettoyer(m.group(1)), nettoyer(m.group(2))
    return nettoyer(texte), ""


def lire_clavier(invite="Scannez l'étiquette (ou tapez la référence) puis Entrée : "):
    """Douchette ou saisie manuelle : même chose côté programme."""
    return nettoyer(input(invite))


def decoder_image(image):
    """Renvoie le premier code-barres/DataMatrix trouvé dans l'image, ou None."""
    import zxingcpp
    codes = zxingcpp.read_barcodes(image)
    return nettoyer(codes[0].text) if codes else None

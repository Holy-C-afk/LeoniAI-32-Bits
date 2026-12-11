"""Dessin du résultat sur l'image (vert = OK, rouge = NOK)."""
import cv2

VERT, ROUGE, BLANC = (0, 190, 0), (0, 0, 230), (255, 255, 255)


def annoter(image, res, reference=""):
    out = image.copy()
    e = max(1.0, image.shape[1] / 1500)  # échelle des traits selon la résolution
    for i, a in enumerate(res.aiguilles, 1):
        col = ROUGE if a.nok else VERT
        b = tuple(int(v) for v in a.base); p = tuple(int(v) for v in a.pointe)
        cv2.line(out, b, p, col, int(3 * e))
        cv2.circle(out, p, int(28 * e), col, int(2 * e))
        cv2.putText(out, f"{i}:{a.angle_deg:.1f}", (p[0] - int(30 * e), p[1] - int(34 * e)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7 * e, col, int(2 * e))
    h = int(70 * e)
    cv2.rectangle(out, (0, 0), (out.shape[1], h), VERT if res.ok else ROUGE, -1)
    txt = f"{'OK' if res.ok else 'NOK'}  {reference}  -  {res.motif}"
    cv2.putText(out, txt, (int(15 * e), int(48 * e)), cv2.FONT_HERSHEY_SIMPLEX, 1.3 * e, BLANC, int(3 * e))
    return out


def montrer(titre, image, largeur=1280):
    f = largeur / image.shape[1]
    cv2.imshow(titre, cv2.resize(image, None, fx=f, fy=f) if f < 1 else image)

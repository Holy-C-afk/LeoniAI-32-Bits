"""Couleurs et style de l'écran.

Deux thèmes : « clair » (par défaut, blanc cassé) et « sombre » (noir, accent turquoise).
Le bouton ☀ / ☾ en haut à droite de l'écran passe de l'un à l'autre ; le choix est retenu.
Les verdicts gardent toujours les mêmes couleurs : vert = OK, rouge = NOK, ambre = attention.
"""
import re

SOMBRE = {
    "fond": "#000000",
    "surface": "#0b0b0b",
    "surface2": "#151515",
    "surface3": "#202020",
    "bord": "#2c2c2c",
    "bord_doux": "#1a1a1a",
    "texte": "#f2f2f2",
    "texte_doux": "#a3a3a3",
    "texte_pale": "#6b6b6b",
    "accent": "#14b8a6",
    "accent_survol": "#2dd4bf",
    "accent_texte": "#042f2e",
    "vert": "#16a34a",
    "vert_vif": "#22c55e",
    "vert_texte": "#4ade80",
    "rouge": "#dc2626",
    "rouge_vif": "#ef4444",
    "rouge_texte": "#f87171",
    "orange": "#d97706",
    "orange_texte": "#fbbf24",
    "image": "#000000",
    "message_image": "#a3a3a3",
}

CLAIR = {
    "fond": "#eef1f4",
    "surface": "#ffffff",
    "surface2": "#f4f6f8",
    "surface3": "#e6eaee",
    "bord": "#d3d9df",
    "bord_doux": "#e2e7eb",
    "texte": "#1b2228",
    "texte_doux": "#5b6670",
    "texte_pale": "#8a949d",
    "accent": "#0d9488",
    "accent_survol": "#14b8a6",
    "accent_texte": "#ffffff",
    "vert": "#16a34a",
    "vert_vif": "#16a34a",
    "vert_texte": "#15803d",
    "rouge": "#dc2626",
    "rouge_vif": "#dc2626",
    "rouge_texte": "#dc2626",
    "orange": "#d97706",
    "orange_texte": "#b45309",
    "image": "#1a1a1a",
    "message_image": "#cfd6dc",
}

# Teintes de chaque état : (fond de la grande carte, couleur du texte de la barre d'état)
ETATS_SOMBRE = {
    "attente": ("#333333", "#d4d4d4"),
    "pret": ("#0f766e", "#5eead4"),
    "controle": ("#0d9488", "#5eead4"),
    "ok": ("#16a34a", "#4ade80"),
    "nok": ("#dc2626", "#f87171"),
    "alerte": ("#d97706", "#fbbf24"),
    "erreur": ("#b91c1c", "#f87171"),
}
ETATS_CLAIR = {
    "attente": ("#64748b", "#475569"),
    "pret": ("#0f766e", "#0f766e"),
    "controle": ("#0d9488", "#0f766e"),
    "ok": ("#16a34a", "#15803d"),
    "nok": ("#dc2626", "#dc2626"),
    "alerte": ("#d97706", "#b45309"),
    "erreur": ("#b91c1c", "#b91c1c"),
}

THEMES = {"sombre": (SOMBRE, ETATS_SOMBRE), "clair": (CLAIR, ETATS_CLAIR)}

# Dictionnaires partagés par tout l'écran : modifiés sur place quand on change de thème
COULEURS = dict(CLAIR)
ETATS = dict(ETATS_CLAIR)
C = COULEURS
theme_actuel = "clair"
echelle = 1.0          # agrandissement des textes sur les grands écrans (1.0 à 1.6)


def appliquer(nom):
    """Change les couleurs de tout l'écran (il faut ensuite recharger la feuille de style)."""
    global theme_actuel
    if nom not in THEMES:
        nom = "clair"
    couleurs, etats = THEMES[nom]
    COULEURS.clear(); COULEURS.update(couleurs)
    ETATS.clear(); ETATS.update(etats)
    theme_actuel = nom


def feuille_style():
    css = f"""
QWidget {{ color: {C['texte']}; font-family: 'Segoe UI'; font-size: 13px; }}
QWidget#fond {{ background: {C['fond']}; }}
QWidget#panneau, QScrollArea#defilement, QScrollArea#defilement > QWidget > QWidget {{ background: transparent; }}
QScrollArea#defilement {{ border: none; }}

/* Barre du haut */
QFrame#entete {{ background: {C['surface']}; border-bottom: 1px solid {C['bord_doux']}; }}
QLabel#titre {{ font-size: 17px; font-weight: 700; letter-spacing: 0.5px; }}
QLabel#sous_titre {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#horloge {{ font-size: 17px; font-weight: 300; color: {C['texte']}; }}
QLabel#date {{ font-size: 11px; color: {C['texte_doux']}; }}
QLabel#etiquette_champ {{ font-size: 9px; font-weight: 700; letter-spacing: 1px; color: {C['texte_doux']}; }}

QFrame#boite_champ {{ background: {C['surface2']}; border: 1px solid {C['bord']}; border-radius: 10px; }}
QFrame#boite_champ[actif="true"] {{ border: 2px solid {C['accent']}; }}
QFrame#boite_champ QLabel {{ background: transparent; }}
QFrame#boite_champ:disabled {{ background: transparent; border: 1px dashed {C['bord']}; }}
QLineEdit:disabled {{ color: {C['texte']}; }}
QLineEdit {{ background: transparent; color: {C['texte']}; border: none; padding: 0;
             selection-background-color: {C['accent']}; selection-color: white; }}
QLineEdit#champ_ref {{ font-size: 17px; font-weight: 700; }}
QLineEdit#champ_mat {{ font-size: 16px; font-weight: 600; }}
QLineEdit#champ_petit {{ background: {C['surface2']}; border: 1px solid {C['bord']}; border-radius: 8px;
                         font-size: 13px; padding: 6px 9px; }}
QLineEdit#champ_petit:focus {{ border: 1px solid {C['accent']}; }}

/* Barre d'état */
QFrame#barre_etat {{ background: {C['surface']}; border-bottom: 1px solid {C['bord_doux']}; }}
QLabel#texte_etat {{ font-size: 13px; font-weight: 600; }}

/* Image */
QFrame#cadre_image {{ background: {C['image']}; border: 1px solid {C['bord_doux']}; border-radius: 14px; }}

/* Cartes du panneau */
QFrame#carte {{ background: {C['surface']}; border: 1px solid {C['bord_doux']}; border-radius: 14px; }}
QFrame#carte QLabel, QFrame#carte QCheckBox {{ background: transparent; }}
QLabel#titre_carte {{ font-size: 10px; font-weight: 700; letter-spacing: 1.4px; color: {C['texte_pale']}; }}
QLabel#info_carte {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#petit_titre {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#aide {{ font-size: 11px; color: {C['texte_pale']}; }}

/* Boutons */
QPushButton {{ font-size: 14px; font-weight: 600; color: {C['texte']}; background: {C['surface2']};
               border: 1px solid {C['bord']}; border-radius: 10px; padding: 10px 12px; text-align: left; }}
QPushButton:hover {{ background: {C['surface3']}; }}
QPushButton:pressed {{ background: {C['bord']}; }}
QPushButton:disabled {{ background: {C['surface']}; border-color: {C['bord_doux']}; }}
QPushButton QLabel {{ background: transparent; border: none; }}
QLabel#libelle_bouton {{ font-size: 14px; font-weight: 600; color: {C['texte']}; }}
QLabel#touche {{ background: {C['surface3']}; border: 1px solid {C['bord']}; border-radius: 5px;
                 padding: 1px 6px; font-size: 11px; font-weight: 700; color: {C['texte_doux']}; }}
QLabel#libelle_bouton:disabled, QLabel#touche:disabled {{ color: {C['texte_pale']}; }}
QPushButton#principal {{ background: {C['accent']}; border-color: {C['accent']}; }}
QPushButton#principal:hover {{ background: {C['accent_survol']}; }}
QPushButton#principal QLabel#libelle_bouton {{ color: {C['accent_texte']}; font-weight: 700; }}
QPushButton#principal QLabel#touche {{ background: rgba(0,0,0,0.12); border-color: rgba(0,0,0,0.18);
                                       color: {C['accent_texte']}; }}
QPushButton#principal:disabled {{ background: {C['surface']}; border-color: {C['bord_doux']}; }}
QPushButton#principal QLabel#libelle_bouton:disabled, QPushButton#principal QLabel#touche:disabled {{
    color: {C['texte_pale']}; background: transparent; }}
QPushButton#lien {{ background: transparent; border: none; color: {C['texte_doux']}; font-size: 12px;
                    font-weight: 600; padding: 2px 4px; }}
QPushButton#lien:hover {{ color: {C['accent']}; }}
QPushButton#theme {{ background: {C['surface2']}; border: 1px solid {C['bord']}; border-radius: 15px;
                     font-size: 17px; padding: 0; text-align: center; }}
QPushButton#theme:hover {{ background: {C['surface3']}; }}

QLabel#zoom_barre {{ font-size: 13px; font-weight: 600; color: #cbd5e1; background: transparent; }}
QToolButton {{ background: transparent; border: none; color: #e5e7eb; font-size: 15px; font-weight: 700;
               border-radius: 8px; padding: 4px 10px; }}
QToolButton:hover {{ background: rgba(255,255,255,0.12); }}
QToolButton:pressed {{ background: rgba(255,255,255,0.2); }}
QToolButton:disabled {{ color: #4b5563; }}

QScrollBar:vertical {{ background: transparent; width: 6px; }}
QScrollBar::handle:vertical {{ background: {C['bord']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QToolTip {{ color: {C['texte']}; background: {C['surface2']}; border: 1px solid {C['bord']}; padding: 4px; }}
QMessageBox {{ background: {C['surface']}; }}
"""
    # textes plus grands sur les grands écrans
    return re.sub(r"font-size: (\d+)px", lambda m: f"font-size: {round(int(m.group(1)) * echelle)}px", css)

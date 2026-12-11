"""Couleurs et style (thème bleu marine)."""

COULEURS = {
    "fond": "#141b26",
    "entete": "#1b2535",
    "carte": "#1f2a3c",
    "bord": "#2c3a50",
    "bleu": "#2f6fe4",
    "gris_bleu": "#33425a",
    "gris": "#3a4659",
    "vert": "#1f9d55",
    "vert_fonce": "#2e7d32",
    "vert_texte": "#4cd17f",
    "rouge": "#d32f2f",
    "rouge_texte": "#ff6b6b",
    "orange": "#c77700",
    "texte": "#e8eef7",
    "texte_doux": "#9fb0c8",
}

C = COULEURS

FEUILLE_STYLE = f"""
QWidget {{ color: {C['texte']}; font-family: 'Segoe UI'; font-size: 13px; }}
QWidget#fond, QWidget#panneau, QScrollArea#defilement, QScrollArea#defilement > QWidget > QWidget {{
    background: {C['fond']}; }}

/* En-tête */
QFrame#entete {{ background: {C['entete']}; border-bottom: 1px solid {C['bord']}; }}
QLabel#titre {{ font-size: 19px; font-weight: 700; letter-spacing: 1px; }}
QLabel#sous_titre {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#etiquette {{ font-size: 13px; color: {C['texte_doux']}; }}

/* Champs */
QLineEdit {{ background: #f7f9fc; color: #10203a; border: 1px solid #b8c4d6; border-radius: 6px;
             padding: 5px 8px; selection-background-color: {C['bleu']}; selection-color: white; }}
QLineEdit:focus {{ border: 2px solid {C['bleu']}; padding: 4px 7px; }}
QLineEdit#champ, QLineEdit#champ_ref {{ font-size: 16px; min-height: 26px; }}
QLineEdit#champ_ref {{ font-weight: 600; }}
QLineEdit#champ_petit {{ font-size: 13px; min-height: 22px; }}

/* Bandeau d'état */
QLabel#bandeau {{ font-size: 16px; font-weight: 600; color: white; padding: 9px 16px;
                  qproperty-alignment: AlignCenter; }}

/* Image */
QFrame#cadre_image {{ background: #0e141f; border: 1px solid {C['bord']}; border-radius: 8px; }}
QLabel#zoom {{ font-size: 14px; font-weight: 600; min-width: 44px; qproperty-alignment: AlignCenter; }}
QLabel#aiguille {{ font-size: 14px; font-weight: 600; color: {C['texte_doux']}; }}

/* Panneau de droite */
QFrame#carte_verdict {{ border-radius: 10px; }}
QLabel#verdict {{ font-weight: 800; color: white; }}
QLabel#verdict_detail {{ font-size: 14px; font-weight: 600; color: white; }}
QFrame#carte {{ background: {C['carte']}; border: 1px solid {C['bord']}; border-radius: 10px; }}
QFrame#carte QLabel {{ background: transparent; }}
QLabel#titre_carte {{ font-size: 11px; font-weight: 700; letter-spacing: 1px; color: {C['texte_doux']}; }}
QLabel#petit_titre {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#nb_ok {{ font-size: 22px; font-weight: 800; color: {C['vert_texte']}; }}
QLabel#nb_nok {{ font-size: 22px; font-weight: 800; color: {C['rouge_texte']}; }}
QLabel#legende {{ font-size: 12px; color: {C['texte_doux']}; }}
QLabel#etapes {{ font-size: 13px; color: {C['texte']}; padding: 2px 4px; }}
QLabel#aide {{ font-size: 12px; color: {C['texte_doux']}; }}
QCheckBox {{ font-size: 13px; color: {C['texte_doux']}; spacing: 8px; padding: 2px 0; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}

/* Boutons */
QPushButton {{ font-size: 15px; font-weight: 600; color: white; border: none; border-radius: 8px;
               padding: 9px 16px; }}
QPushButton[style="bleu"] {{ background: {C['bleu']}; }}
QPushButton[style="bleu"]:hover {{ background: #4a84ee; }}
QPushButton[style="vert"] {{ background: {C['vert']}; }}
QPushButton[style="vert"]:hover {{ background: #27b765; }}
QPushButton[style="vert_fonce"] {{ background: {C['vert_fonce']}; }}
QPushButton[style="vert_fonce"]:hover {{ background: #388e3c; }}
QPushButton[style="gris"] {{ background: {C['gris']}; }}
QPushButton[style="gris"]:hover {{ background: #4a5870; }}
QPushButton[style="outil"] {{ background: {C['carte']}; border: 1px solid {C['bord']}; font-size: 14px;
                               padding: 6px 14px; min-width: 18px; }}
QPushButton[style="outil"]:hover {{ background: {C['gris']}; }}
QPushButton:disabled {{ background: #1d2533; color: #56637a; border-color: #1d2533; }}
QPushButton:pressed {{ padding-top: 10px; padding-bottom: 8px; }}
QPushButton[style="outil"]:pressed {{ padding-top: 7px; padding-bottom: 5px; }}

QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {C['gris']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QToolTip {{ color: #10203a; background: #f4f7fb; border: 1px solid #8aa0c0; }}
"""

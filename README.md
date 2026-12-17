# Contrôle des aiguilles obliques par caméra

Poste de contrôle : le connecteur arrive de la machine précédente, on **lit la référence** sur son étiquette, la **caméra IDS** prend la photo, l'**IA** repère chaque aiguille, le programme **calcule l'angle**, affiche **OK / NOK** et **archive** l'image et le résultat.

## 1. Organisation du projet

```
inspection_aiguilles/
├── README.md               ce guide
├── requirements.txt        bibliothèques Python
├── POSTE_CONTROLE.bat      LANCEUR OFFICIEL : interface du poste avec la caméra
├── TEST_SANS_CAMERA.bat    essai de l'interface sans caméra (photos de essai_photos\, vrai modèle)
├── Contrôle aiguilles.lnk  raccourci vers POSTE_CONTROLE.bat (avec l'icône), à copier sur le bureau
├── autres_lanceurs\        installer.bat (installation, une fois), lancer_poste.bat (ancien poste
│                           en fenêtre simple), demo.bat et demo_interface.bat (démos sans modèle),
│                           preparer_cle_usb.bat + installer_hors_ligne.bat (installation du poste sans internet)
├── config/
│   ├── station.yaml        réglages du poste : caméra, lecture de référence, dossiers
│   └── references.yaml     paramètres par référence : nb d'aiguilles, pas, longueur, seuil
├── aiguilles/              le programme (ne pas modifier pour l'usage courant)
│   ├── station.py          boucle du poste : référence -> photo -> détection -> verdict -> archive
│   ├── camera.py           caméra IDS uEye / IDS peak / webcam / simulation
│   ├── reference.py        lecture de l'étiquette (douchette, code-barres caméra, clavier)
│   ├── detecteur.py        modèle IA YOLOv8-pose (2 points par aiguille)
│   ├── mesure.py           calcul des angles et verdict (sans IA)
│   ├── affichage.py        image annotée vert / rouge
│   ├── stockage.py         archivage images + journal.csv
│   └── config.py           lecture des fichiers config/
├── interface/              l'écran du poste (PyQt5), séparé du programme de mesure
│   ├── fenetre.py          fenêtre : matricule, référence, verdict, image, zoom, aiguille par aiguille
│   ├── acquisition.py      caméra + contrôle dans un fil séparé, détection du connecteur posé
│   ├── vue_image.py        image avec zoom et déplacement
│   ├── journal.py          journal du jour + export Excel
│   └── theme.py            couleurs
├── scripts/
│   ├── entrainer.py        entraînement du modèle sur l'export Roboflow
│   └── evaluer.py          mesure la fiabilité sur des images OK / NOK connues
├── models/                 best.pt = modèle utilisé par le poste (entraîné sur le PC perso)
├── dataset/                export Roboflow (data.yaml, images, labels)
├── resultats/              archive des contrôles (créé automatiquement)
├── demo/                   photo + points de démonstration
└── tests/                  tests automatiques du calcul d'angle
```

## 2. Installation (une seule fois, sur le poste et sur le PC perso)

### Poste usine sans internet (clé USB)
Le poste usine est en **Windows 32 bits** : PyTorch n'y existe pas. Le modèle y tourne au format **ONNX** (`models\best.onnx`), lu par OpenCV seul, avec exactement les mêmes résultats (vérifié sur 71 photos). Le programme choisit tout seul : sans ultralytics, il prend `best.onnx` posé à côté de `best.pt`.
1. **Sur le PC perso** (avec internet) : double-cliquer `autres_lanceurs\preparer_cle_usb.bat`. Il exporte `best.pt` en `best.onnx` (`scripts\exporter_onnx.py`) et crée `cle_usb\LeoniMl_32bits\` : le programme, le modèle ONNX, Python 3.12 32 bits et les bibliothèques 32 bits de `requirements_poste32.txt` (environ 140 Mo, dans `paquets\`). À refaire après chaque nouvel entraînement.
2. Copier le dossier `cle_usb\LeoniMl_32bits` sur la clé USB, puis au poste le coller dans `C:\`.
3. **Au poste** : double-cliquer `C:\LeoniMl\autres_lanceurs\installer_hors_ligne.bat`. Il installe Python si besoin, les bibliothèques sans réseau, et crée le raccourci « Controle aiguilles » sur le bureau.
4. Régler la caméra dans `config\station.yaml` (`type: webcam` si la caméra marche avec MicroCapture Plus), fermer MicroCapture Plus, lancer le raccourci.

### PC avec internet
1. Installer **Python 3.14** (python.org, cocher « Add to PATH »).
2. Le logiciel IDS (uEye Cockpit) est déjà installé : rien d'autre côté caméra.
3. Double-cliquer **`autres_lanceurs\installer.bat`**.
4. Double-cliquer **`autres_lanceurs\demo.bat`** (ou `TEST_SANS_CAMERA.bat` pour l'interface complète) : une image avec le verdict OK doit s'afficher, et un dossier `resultats\` apparaît.

## 3. Comment on travaille, étape par étape

Deux PC :
- **Poste usine** (sans réseau) : caméra, prise des photos avec **MicroCapture**, contrôle en production (`POSTE_CONTROLE.bat`).
- **PC perso** : annotation sur Roboflow et entraînement du modèle.
Les fichiers passent de l'un à l'autre par **clé USB**.

### Étape A — Régler le poste (une fois)
- Fixer le support caméra au-dessus de l'emplacement où arrive le connecteur, toujours au même endroit (butée / gabarit).
- Éclairage fixe (anneau LED ou lumière diffuse).
- Régler la mise au point dans MicroCapture (image la plus nette possible), puis serrer la vis.
- Remplir **`config/references.yaml`** avec les vraies références : nombre d'aiguilles, pas (mm), longueur libre (mm), seuil (4°).
- `seuils_aiguilles` (facultatif) : seuil propre à certaines aiguilles, `{numéro: {sens: degrés}}`, sens = `droite`, `gauche`, `haut` ou `bas` (côté où part la pointe sur l'image : le cercle est la pointe). Ignoré si une aiguille manque (numéros décalés). Le journal garde les seuils réellement appliqués.

### Étape B — Prendre les photos au poste (MicroCapture)
- Prendre les photos avec **MicroCapture**, avec le même réglage et le même éclairage que la production.
- Nommer ou ranger les photos par connecteur (ex. `conn01_ok`, `conn02_plie4deg`).
- Viser **200 à 300 photos**, 5 à 10 connecteurs par référence, **avec des aiguilles pliées exprès** (2°, 4°, 6°, 10°).
- Copier les photos sur la **clé USB** et les ramener sur le PC perso.

### Étape C — Annoter dans Roboflow (PC perso)
- Envoyer les photos dans Roboflow.
- Projet de type **Keypoint Detection**, classe `aiguille`, 2 points **dans cet ordre** : `base` (bas de la barre, sortie du plastique) puis `pointe`.
- Position vide (pas d'aiguille) : ne rien annoter.
- Export **YOLOv8** → décompresser dans `dataset\` (on doit avoir `dataset\data.yaml`).

### Étape D — Entraîner (PC perso)
```
.venv\Scripts\activate
python scripts\entrainer.py
```
Repart de `models\best.pt` s'il existe. Le nouveau modèle remplace `models\best.pt` (l'ancien est gardé avec la date). Sans carte graphique NVIDIA, l'entraînement peut prendre plusieurs heures : Google Colab (GPU gratuit) est une alternative.

### Étape E — Vérifier la fiabilité
Ranger des images connues dans `validation\OK\` et `validation\NOK\`, puis :
```
python scripts\evaluer.py validation --reference VOTRE_REF
```
Objectif : **0 défaut raté**, et peu de faux rejets.

### Étape F — Déployer sur le poste
- Copier sur la clé USB le nouveau `models\best.pt` (et le code si `aiguilles\`, `config\` ou les `.bat` ont changé), puis le coller dans le dossier du projet sur le poste usine.

### Étape G — Production
- Fermer uEye Cockpit, double-cliquer **`POSTE_CONTROLE.bat`** (ou le raccourci « Contrôle aiguilles »).
- La fenêtre montre la caméra en direct avec « Scannez l'étiquette ». Pour chaque connecteur : scanner l'étiquette (ou taper la référence + Entrée) → la photo est prise → verdict affiché → une touche pour passer au suivant (`q` pour quitter).
- Une référence absente de `references.yaml` est contrôlée avec les paramètres `defaut` (un avertissement s'affiche).
- Tout est archivé :
```
resultats\journal.csv                    une ligne par connecteur (ouvrir avec Excel)
resultats\2026-12-04\OK\REF_..._brut.png    image caméra
resultats\2026-12-04\OK\REF_..._annote.jpg  image avec le verdict
resultats\2026-12-04\OK\REF_....json        angle de chaque aiguille
resultats\2026-12-04\NOK\...
```

#### Avec l'interface graphique (`POSTE_CONTROLE.bat`)
- Saisir son **matricule** (une fois), puis **scanner la référence** : la douchette remplit le champ Référence et valide.
- **Faisceau** : on scanne l'étiquette du faisceau (référence + compteur, ex. `REF123 0042`), puis on pose ses connecteurs un par un (6 par défaut : `nb_connecteurs` dans la section `interface` de `config\station.yaml`, ou par référence dans `references.yaml`). Chaque connecteur a son OK/NOK ; après le dernier, l'écran affiche **FAISCEAU OK** ou **FAISCEAU NOK** (NOK dès qu'un connecteur est NOK). F5 = connecteur suivant, F2 = reprendre le même. Journal des faisceaux : `resultats\interface\faisceaux_AAAA-MM-JJ.csv` et onglet « Faisceaux » de l'export Excel. Un faisceau abandonné avant la fin est noté INCOMPLET.
- **Images d'un faisceau** : nom = `REF_COMPTEUR_C3_AAAAMMJJ_hhmmss_OK_brut.png` (photo simple) et `..._annote.jpg` (photo annotée), rangées comme avant dans `resultats\AAAA-MM-JJ\OK` ou `NOK`. Une copie va aussi dans `resultats\faisceaux\REF_COMPTEUR\` : les 12 images des 6 connecteurs, plus `FAISCEAU_OK.txt` ou `FAISCEAU_NOK.txt` (verdict de chaque connecteur). Une photo reprise (F2) remplace l'ancienne, rangée dans `reprises\`.
- **Étiquette du faisceau** : DataMatrix (« CA » + code du faisceau), son texte, date, site, REF (précédée de « CA »), OP (matricule), EQ (équipe), logo et module. Imprimée automatiquement quand le faisceau est OK ; bouton « Imprimer l'étiquette » (F9) pour réimprimer. Réglages : section `etiquette` de `config\station.yaml` ; logo officiel facultatif : `config\logo_etiquette.png` ; marge du haut : `marge_haut_mm`. Étiquette de démonstration sans scan (marquée « DEMO ») : `autres_lanceurs\IMPRIMER_ETIQUETTE_DEMO.bat`.
- **Test de la douchette** : `autres_lanceurs\TEST_LECTEUR.bat`. Scanner une étiquette ; le texte lu s'affiche, puis Entrée lance le contrôle des 6 connecteurs avec l'impression coupée et le faisceau forcé NOK (archive dans `resultats_essai\`).
- **Pilote de l'imprimante** : `installer_hors_ligne.bat` l'installe depuis `pilotes\tsc` (droits administrateur demandés). Seul : `autres_lanceurs\installer_imprimante.bat`.
- **Opérateur** : matricule et équipe à saisir en haut de l'écran avant de contrôler ; ils sont gardés d'un faisceau à l'autre et notés dans les journaux et l'export Excel.
- **Étiquette obligatoire** (réglage actuel, `reference_auto: ""`) : matricule, équipe et scan du faisceau sont nécessaires pour contrôler. Le scan va toujours dans le champ faisceau, même si le curseur est ailleurs. Sans douchette, mettre `reference_auto: defaut` (section `interface` de `config\station.yaml`).
- **Poste sans souris** (pavé numérique) : scan de l'étiquette, puis matricule (validé au 4e chiffre, réglage `matricule_chiffres`), puis équipe 1 = A, 2 = B, 3 = C. Touches : 7 contrôler, 8 autre prise, 9 imprimer, 4 signaler une erreur, 1 et 3 aiguille précédente et suivante, 2 vue entière, 0 photo automatique, Échap recommencer. L'impression n'est possible que si les 6 connecteurs sont OK.
- **Cycle** : après le 6e connecteur, rien n'est imprimé ni effacé tant que l'on n'appuie pas sur 7. Avec l'autorisation d'un superviseur (la touche 4 demande son QR ; créé par `autres_lanceurs\AJOUTER_SUPERVISEUR.bat`), on inverse le verdict de la caméra sur le dernier connecteur (NOK sans pliage → OK, donc étiquette possible ; OK avec pliage → NOK, pas d'étiquette) ; un second appui annule. Verdict caméra et correction sont notés au journal et dans l'Excel. En manuel : posez le connecteur, 7 lance le contrôle, retirez-le, posez le suivant ; 7 est refusé tant que le retrait puis la pose ne sont pas vus. En automatique, la photo part toute seule ; 8 reprend le précédent tant que le suivant n'est pas contrôlé. Journal : `resultats\interface\evenements_AAAA-MM-JJ.log`.
- **QR superviseur sur l'imprimante d'étiquettes** : `autres_lanceurs\IMPRIMER_QR_SUPERVISEUR.bat` (ou le dossier `SuperviseurCodeQr` de la clé USB) : un double-clic, rien à taper ; le même QR est réimprimé à chaque fois.
- **Organisation du code** : règles du cycle dans `aiguilles/cycle.py` (sans écran ni caméra), mesure dans `aiguilles/mesure.py`, caméra, impression et Excel à part, écran dans `interface/`. Tests : `python -m pytest tests` (cycle complet touche par touche, sans caméra ni imprimante).
- **Excel** : créé et mis à jour tout seul après chaque faisceau et à la fermeture, dans `resultats\excel\controles_AAAA-MM-JJ.xlsx` (plus de bouton).
- **Poser le connecteur** : tout est automatique. Dès que l'image est immobile, la photo est prise et contrôlée.
  - Connecteur **mal placé** (décentré, aiguilles coupées au bord, ou moins de la moitié des aiguilles visibles) : rien n'est enregistré, le message **« PLACEZ LE CONNECTEUR CORRECTEMENT »** s'affiche sur l'image, et le contrôle repart tout seul dès qu'il est bien placé.
  - **Retirer le connecteur** et poser le suivant : il est contrôlé automatiquement avec la même référence. Ne scanner que quand la référence change.
  - Les boutons (Contrôler F5, Autre prise F2, Nouveau Échap) sont des **commandes de secours**.
- Le verdict **OK** (vert) / **NOK** (rouge) s'affiche en grand avec l'image annotée (vert = aiguille droite, rouge = inclinée au-delà du seuil de `references.yaml`).
- Carte **Aiguilles** à droite : une pastille par aiguille avec son angle (vert = droite, rouge = inclinée). **Cliquer une pastille** (ou ◀ / ▶ sur la barre en bas de l'image, ou Page préc. / Page suiv.) zoome sur cette aiguille et l'entoure. Molette = zoom, glisser = déplacer, double-clic = vue entière.
- Bouton **☀ / ☾** en haut à droite : thème clair (par défaut) ou sombre noir (le choix est retenu). Option `--theme clair` ou `--theme sombre` au lancement.
- **Signaler une erreur du verdict** (F8) : si le verdict est faux, la photo (brute, annotée et détail) est copiée dans `resultats\a_verifier\AAAA-MM-JJ\` et le journal du jour porte « VERDICT SIGNALÉ FAUX ». Ces photos sont à annoter puis à ajouter au dataset pour réentraîner.
- **Autre prise** (F2) : même connecteur reposé, nouvelle photo. **Nouveau** (Échap) : tout effacer.
- N° de série / lot et remarque : facultatifs, Entrée pour les enregistrer sur le dernier contrôle.
- **Chaque contrôle OK ou NOK est archivé** : image brute (`_brut.png`), image annotée (`_annote.jpg`) et détail (`.json`) dans `resultats\AAAA-MM-JJ\OK` ou `NOK`, nommés `REFERENCE_Mmatricule_date_heure`. Un connecteur mal placé n'est pas archivé (pas de contrôle).
- **Excel** : crée `resultats\excel\controles_AAAA-MM-JJ.xlsx` et l'ouvre : une ligne par contrôle avec la miniature de l'image annotée, les aiguilles en défaut et leur angle, des liens « Ouvrir » vers l'image annotée et l'image brute, et une feuille Résumé. Le journal de l'interface est dans `resultats\interface\AAAA-MM-JJ.csv`.
- Réglages facultatifs (section `interface:` de `station.yaml`, valeurs par défaut sinon) : `seuil_changement` (4.0, image changée = autre connecteur), `seuil_nette` (15, en dessous « image floue »), `mouvement_max` (2.5), `stable_s` (0.6 s d'immobilité avant la photo), `delai_controle_s` (60 s : au-delà, le contrôle est abandonné et l'écran redevient utilisable), `ratio_aiguilles_min` (0.5 : moins de la moitié des aiguilles vues = mal placé), `marge_bord` (0.02 : aiguille à moins de 2 % du bord = coupée), `reessai_mal_place_s` (2 s entre deux essais quand le connecteur est mal placé).

- Les images archivées (surtout les NOK) servent à **améliorer le modèle** : les les copier sur la clé USB, les annoter et réentraîner sur le PC perso (retour à l'étape C), puis redéployer (étape F).

## 4. Lecture de la référence (étiquette)
Réglage `reference.mode` dans `config/station.yaml` :
| Mode | Matériel | Remarque |
|---|---|---|
| `douchette` (défaut) | lecteur code-barres USB (~30 €) | le plus fiable ; il « tape » le code + Entrée |
| `camera` | caméra (même ou 2e webcam) | lit code-barres / QR / DataMatrix dans l'image |
| `manuel` | clavier | pour les essais |

Si l'étiquette n'a que du texte (pas de code-barres), il faudrait de l'OCR, moins fiable : mieux vaut demander que la machine précédente imprime un code-barres ou un DataMatrix.

## 5. Mesure de l'angle (vue de face)
Pour chaque aiguille, le modèle donne la base et la pointe. Aiguille droite : la pointe est au-dessus de la base. Inclinée de a°, elle s'écarte de L × sin(a) (L = longueur libre). Le décalage commun à tout le connecteur (caméra pas parfaitement dans l'axe) est retiré, puis l'angle est comparé au seuil. Moins d'aiguilles que prévu = aiguille manquante = NOK.
Ordre de grandeur : à 4° et L = 5 mm, la pointe bouge de 0,35 mm, soit ~17 pixels à 50 px/mm.

## 6. Tests
```
python -m pytest tests
```

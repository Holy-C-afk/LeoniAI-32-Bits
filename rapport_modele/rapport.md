# Rapport du modèle de détection des aiguilles

Modèle : `models/best.pt` (entraîné sur Colab, Bon + tordu = 168 images). Seuil d'inclinaison : 2.5° (config/references.yaml, référence « defaut »).

## Test (36 images, 576 aiguilles annotées)

### Détection (métriques YOLO)

| | Précision | Rappel | mAP50 | mAP50-95 |
|---|---|---|---|---|
| Boîtes | 0.998 | 0.995 | 0.999 | 0.941 |
| Points (pose) | 0.999 | 0.997 | 1.000 | 0.992 |

Aiguilles détectées : 575 pour 576 annotées ; appariées : 574 (99.7 %).

### Précision des points (prédit comparé à l'annotation)

| | Moyenne | Médiane | 95 % des cas sous | Max |
|---|---|---|---|---|
| Erreur base (px) | 1.5 | 0.9 | 2.0 | 33.4 |
| Erreur pointe (px) | 1.2 | 0.9 | 2.2 | 23.0 |
| Erreur d'angle mesuré (°) | 0.26 | 0.11 | 0.70 | 7.88 |
| Erreur de décalage (µm) | 27 | 12 | 74 | 822 |

Échelle : environ 18 µm par pixel.

### Verdict par aiguille (seuil 2.5°)

| | prédit OK | prédit NOK |
|---|---|---|
| vraie OK | 544 | 0 (fausse alarme) |
| vraie NOK | 2 (ratée) | 28 |

### Verdict par image : 36/36 justes

| | prédit OK | prédit NOK |
|---|---|---|
| vrai OK | 22 | 0 (faux rejet) |
| vrai NOK | 0 (défaut raté) | 14 |

| Image | Vrai | Prédit | Angle max annoté (°) | Angle max prédit (°) | Aiguilles vues | Motif |
|---|---|---|---|---|---|---|
| Test__NOK__test_NOK_001 | NOK | NOK | 13.8 | 0.2 | 15 | 1 aiguille(s) manquante(s) |
| Test__NOK__test_NOK_002 | NOK | NOK | 12.4 | 9.1 | 16 | 1 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_003 | NOK | NOK | 8.9 | 10.6 | 16 | 1 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_004 | NOK | NOK | 8.2 | 10.3 | 16 | 1 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_005 | NOK | NOK | 8.9 | 6.9 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_006 | NOK | NOK | 9.7 | 10.2 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_007 | NOK | NOK | 5.9 | 4.0 | 16 | 2 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_008 | NOK | NOK | 6.2 | 4.2 | 16 | 2 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_009 | NOK | NOK | 4.8 | 3.6 | 16 | 2 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_010 | NOK | NOK | 5.3 | 4.0 | 16 | 2 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_011 | NOK | NOK | 9.1 | 8.8 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_012 | NOK | NOK | 8.1 | 9.6 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_013 | NOK | NOK | 7.8 | 8.2 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__NOK__test_NOK_014 | NOK | NOK | 7.9 | 8.2 | 16 | 3 aiguille(s) > 2.5 deg |
| Test__OK__test_OK_001 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_002 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_003 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_004 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_005 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_006 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_007 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_008 | OK | OK | 0.0 | 0.4 | 16 | conforme |
| Test__OK__test_OK_009 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_010 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_011 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_012 | OK | OK | 0.0 | 0.2 | 16 | conforme |
| Test__OK__test_OK_013 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_014 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_015 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_016 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_017 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_018 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_019 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_020 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_021 | OK | OK | 0.0 | 0.3 | 16 | conforme |
| Test__OK__test_OK_022 | OK | OK | 0.0 | 0.3 | 16 | conforme |

## Limite (8 images, 128 aiguilles annotées)

### Détection (métriques YOLO)

| | Précision | Rappel | mAP50 | mAP50-95 |
|---|---|---|---|---|
| Boîtes | 0.977 | 0.975 | 0.994 | 0.924 |
| Points (pose) | 1.000 | 0.999 | 1.000 | 0.997 |

Aiguilles détectées : 128 pour 128 annotées ; appariées : 128 (100.0 %).

### Précision des points (prédit comparé à l'annotation)

| | Moyenne | Médiane | 95 % des cas sous | Max |
|---|---|---|---|---|
| Erreur base (px) | 1.9 | 0.7 | 11.5 | 21.2 |
| Erreur pointe (px) | 1.0 | 0.7 | 3.0 | 8.6 |
| Erreur d'angle mesuré (°) | 0.36 | 0.15 | 2.16 | 3.67 |
| Erreur de décalage (µm) | 38 | 16 | 226 | 384 |

Échelle : environ 18 µm par pixel.

### Verdict par aiguille (seuil 2.5°)

| | prédit OK | prédit NOK |
|---|---|---|
| vraie OK | 110 | 3 (fausse alarme) |
| vraie NOK | 3 (ratée) | 12 |

### Verdict par image : 7/8 justes

| | prédit OK | prédit NOK |
|---|---|---|
| vrai OK | 1 | 0 (faux rejet) |
| vrai NOK | 1 (défaut raté) | 6 |

| Image | Vrai | Prédit | Angle max annoté (°) | Angle max prédit (°) | Aiguilles vues | Motif |
|---|---|---|---|---|---|---|
| Limite__limite_001 | NOK | NOK | 4.0 | 4.0 | 16 | 4 aiguille(s) > 2.5 deg |
| Limite__limite_002 | NOK | NOK | 4.2 | 4.0 | 16 | 4 aiguille(s) > 2.5 deg |
| Limite__limite_003 | NOK | NOK | 6.0 | 7.8 | 16 | 2 aiguille(s) > 2.5 deg |
| Limite__limite_004 | NOK | NOK | 5.9 | 8.2 | 16 | 3 aiguille(s) > 2.5 deg |
| Limite__limite_005 | OK | OK | 2.2 | 0.2 | 16 | conforme |
| Limite__limite_006 | NOK | OK | 3.7 | 0.3 | 16 | conforme |
| Limite__limite_007 | NOK | NOK | 3.4 | 3.1 | 16 | 1 aiguille(s) > 2.5 deg |
| Limite__limite_008 | NOK | NOK | 3.4 | 3.3 | 16 | 1 aiguille(s) > 2.5 deg |

## Graphiques

![matrices](matrices_confusion.png)

![erreurs](erreurs.png)

Images annotées par le modèle : dossier `images/` (rouge = aiguille NOK, avec son angle).

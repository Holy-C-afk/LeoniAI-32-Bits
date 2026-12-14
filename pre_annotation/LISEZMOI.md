# Pré-annotation automatique (CVAT)

`pre_annoter.py` place automatiquement les 16 aiguilles (point `base` + point `pointe`)
sur chaque photo de `dataset\Photos_300`, sans IA (vision classique OpenCV) :

- les 16 logements sombres sont trouvés par comparaison avec un logement modèle (pris sur `bon_001.jpg`) ;
- `pointe` = centre de la face dorée, recalé par comparaison avec une face modèle (bon_001) ;
- `base` = 16 px au-dessus du logement, à la verticale de la pointe d'une aiguille droite.
  Les aiguilles des bords paraissent penchées vers l'extérieur (prise de vue un peu en biais) :
  pour chaque position (0 à 15), le décalage habituel est mesuré sur toutes les photos et
  retiré. Une aiguille droite a donc un trait vertical, une aiguille tordue garde son
  inclinaison (convention demandée par l'utilisateur le 2026-12-12).

Résultats : `points.json` + images de contrôle dans `apercus\`. Les photos ne sont pas modifiées.

Le 2026-12-12, ces points ont été envoyés dans le projet CVAT « aiguilles » (tâches Bon, tordu,
Limite, Test : 212 images, 3392 squelettes) par l'API de CVAT depuis la page ouverte dans Chrome
(`serveur_cors.py` sert `points.json` à la page sur le port 8765).

Fiabilité : sur les aiguilles droites, les points sont presque toujours bons. Les erreurs se
concentrent sur les aiguilles très tordues (pointe sur l'aiguille voisine, ou base trop basse) :
il faut surtout vérifier les images de la tâche « tordu ».

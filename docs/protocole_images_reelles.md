# Apprentissage sur images satellite réelles : protocole

Écrit et publié avant tout entraînement. Les critères ne changent plus ensuite.

## Images et droits

- Source : flux IGN `ORTHO-SAT Pléiades` (0,5 m) et `ORTHO-SAT SPOT` (1,5 m), Géoplateforme `data.geopf.fr`.
- Licence indiquée par les métadonnées officielles (fiches `IGNF_ORTHO-SAT_PLEIADES` et `IGNF_ORTHO-SAT_SPOT`) :
  Licence Ouverte. Les conditions générales de la Géoplateforme renvoient à la licence des métadonnées, et appliquent
  la Licence Ouverte à défaut.
- Les mêmes fiches lient des licences Airbus restrictives (SPOT 6-7, Pléiades ISIS et DSP) sous l'intitulé
  « Licence de téléchargement ». Elles visent les fichiers bruts du catalogue Dinamis, que ce projet n'utilise pas.
- Mention à conserver : « IGN – ORTHO-SAT Pléiades et SPOT ». Aucune image n'est déposée dans le dépôt.
- Positions des machines : Overture Maps, d'après OpenStreetMap (ODbL).

## Séparation

Par mailles géographiques de 0,5°, un parc entier suivant une seule maille (`scripts/27_fetch_ign.py`, fonction `split`) :
75 % apprentissage, 10 % réglage, 15 % test. Les mailles de SMARTEOLE et de La Haute Borne ne servent ni à
l'apprentissage ni au réglage.

## Étiquettes d'apprentissage

Automatiques (`scripts/28_label_ign.py`) : retenues seulement si la machine et son ombre concordent, ou si le parc désigne
un sens net. Elles ne servent jamais à l'évaluation finale.

## Jeu de test

`data/ign_test_annotations.csv` : annoté à l'œil, sur l'image seule, sans voir aucune prédiction, avant tout entraînement.
Une machine tirée au sort par parc et par année, plus jusqu'à trois autres dans les scènes Pléiades où une machine était visible.

| statut | signification | 0,5 m | 1,5 m |
|---|---|---|---|
| `ok` | orientation et sens lisibles | 74 | 45 |
| `sens_incertain` | axe lisible, sens douteux : non noté | 2 | 3 |
| `visible` | machine présente, orientation illisible à l'œil : compte pour la détection | 2 | 16 |
| `absent` | pas de machine | 46 | 42 |
| `exclu` | très petite machine, doute, image inexploitable | 22 | 14 |

L'annotation à l'œil vaut environ ±5° : elle juge le sens et les erreurs grossières, pas la précision fine.
Les 74 lectures à 0,5 m viennent de 22 scènes seulement : elles ne sont pas indépendantes.

## Décision

Le choix entre variantes se fait sur le jeu de réglage et sur les images Maxar « dev ». Le jeu de test IGN et les 99 images
Maxar de test ne sont ouverts qu'une fois, avec la version 1.1.0 et la version candidate côte à côte.

La version candidate remplace la 1.1.0 si, à seuils de production inchangés :

1. la part de machines détectées **et** lues à moins de 30° augmente sur le test IGN ;
2. la part d'erreurs de plus de 30° parmi les lectures acceptées n'augmente pas sur le test IGN ;
3. sur les 99 images Maxar de test, ni les inversions ni la part à moins de 10° ne se dégradent de plus de 2 points ;
4. les fausses détections sur emplacements vides n'augmentent pas de plus de 2 points.

Sinon, elle n'est pas livrée et le résultat est publié tel quel.

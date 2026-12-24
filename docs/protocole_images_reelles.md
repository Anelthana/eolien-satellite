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

## Complément du 24 décembre 2026, avant ouverture du test

Aucune prédiction n'a encore été faite sur les jeux de test. Les critères ci-dessus ne changent pas ; une mesure s'y ajoute.

Les emplacements `absent` du test sont surtout des champs nus, trop faciles. Sur 3 947 lieux tirés au hasard dans les mailles
d'apprentissage et de réglage (`scripts/31_empty_spots.py` : carrefours, villages, haies), la 1.1.0 voit une machine à tort dans
15,8 % des cas à 0,5 m et 6,9 % à 1,5 m. Un premier candidat, qui détecte et lit mieux les
machines des parcs de réglage, montait à 18,6 % et 21,9 % (et il inversait plus souvent les images Maxar « dev » dégradées à 1,5 m). Ces lieux servent maintenant à l'apprentissage.

Le critère 4 s'applique donc aussi, source par source, à des lieux vides tirés de la même façon dans les mailles de test,
ouverts en même temps que le reste.

## Candidat figé avant ouverture du test

Deux tours d'étiquetage et d'apprentissage. Le second tour est retenu, sur les parcs de réglage et les images Maxar « dev »
seulement ; trois moyennes de poids entre versions n'ont rien apporté. Empreintes SHA-256 (16 premiers caractères) :
`hub.onnx` 5f38101cadb08354, `yaw.onnx` da647980dd6e538e. Les deux réseaux d'ombre restent ceux de la 1.1.0.

| réglage | 1.1.0 | candidat |
|---|---|---|
| vues et lues à moins de 30° de leur ombre, 0,5 m (247) | 96,8 % | 99,2 % |
| idem, 1,5 m (380) | 74,5 % | 92,4 % |
| machine vue à tort, lieux vides, 0,5 m (246) | 14,2 % | 0,0 % |
| idem, 1,5 m (204) | 5,4 % | 1,0 % |
| Maxar « dev », moins de 30° (19) | 94,7 % | 100 % |
| Maxar « dev » dégradé à 1,5 m, moins de 30° (19) | 89,5 % | 84,2 % |

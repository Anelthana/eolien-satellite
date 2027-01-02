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

## Résultat du test : candidat non livré

Test ouvert une fois, les deux versions côte à côte (`results/images_reelles_test1.json`).

| critère | 1.1.0 | candidat | tenu |
|---|---|---|---|
| 1. détectées et lues à moins de 30° (119) | 105 (88 %) | 116 (97 %) | oui |
| 2. erreurs de plus de 30° parmi les lectures acceptées | 0 sur 93 | **1 sur 113** | **non** |
| 3. Maxar, 99 images : moins de 10° / inversions | 94 / 1 | 95 / 1 | oui |
| 4. machine vue à tort, emplacements `absent` (88) | 20 | 7 | oui |
| 4 bis. lieux vides tirés au hasard, 0,5 m (327) | 13,8 % | 2,1 % | oui |
| 4 bis. idem, 1,5 m (718) | 6,0 % | 1,1 % | oui |

Le critère 2 n'est pas tenu : **la 1.1.0 reste la version livrée**. L'erreur est une inversion à 1,5 m (image 121), que la 1.1.0
lisait mal aussi (74° d'écart) mais renvoyait en vérification. Ni l'annotation ni le critère n'ont été retouchés.

À savoir aussi : l'inversion Maxar du candidat est sur une vue oblique, où la 1.1.0 n'en a aucune (1 sur 45 contre 0). Et si l'on
oublie de fournir l'angle de visée d'une vue oblique, le candidat accepte plus d'erreurs que la 1.1.0.

Les réseaux du candidat ont alors été archivés à part, sans être utilisés par le paquet (voir la décision, à la fin).

## Second test, publié avant toute lecture de ses images

Pourquoi : avec 0 erreur pour la 1.1.0, une seule erreur suffisait à échouer. Sur une centaine de lectures, le critère 2 ne
distingue pas un candidat plus risqué d'un candidat qui accepte simplement plus de lectures. Ce second test mesure ce seul point,
à plus grande échelle. Le candidat est le même, sans aucun réapprentissage.

**Il n'annule pas le premier résultat.** Même réussi, il ne livre rien : il sert à éclairer la décision du responsable du projet.

- Images : SPOT 1,5 m, mailles de test et mailles réservées (jamais apprises), hors de toute scène du premier test :
  378 scènes, 203 parcs, 3 machines au plus par scène tirées au sort, soit 1 004 images. À 0,5 m il ne reste que 16 scènes neuves :
  trop peu pour conclure, elles ne sont pas utilisées.
- Référence : l'ombre, lue par les réseaux d'ombre de la 1.1.0, que le candidat ne partage pas. Une lecture acceptée à moins de
  30° de son ombre est comptée juste. Toute autre lecture acceptée, par l'une ou l'autre version, est annotée à l'œil sur l'image
  seule, sans voir ni la prédiction, ni la version, ni l'ombre calculée. Les images illisibles à l'œil sont comptées à part.
- Contrôle : 60 lectures confirmées par l'ombre sont glissées au hasard parmi les images à annoter, sans être signalées. Elles
  mesurent les erreurs que l'ombre et le candidat feraient ensemble.
- Question posée : la part d'erreurs de plus de 30° parmi les lectures acceptées. Le candidat est jugé équivalent si elle ne
  dépasse pas celle de la 1.1.0 de plus d'un point. Est aussi donnée la même part à nombre égal de lectures acceptées, en ne
  gardant que les plus sûres du candidat.

## Résultat du second test : le candidat fait moins d'erreurs

Les 296 annotations ont été publiées (`data/ign_test2_annotations.csv`, commit `9626e34`) avant l'ouverture des lectures
(`results/images_reelles_test2_lectures.csv`). Chiffres complets : `results/images_reelles_test2.json`.

| 1 004 images à 1,5 m | 1.1.0 | candidat |
|---|---|---|
| lectures acceptées | 337 (34 %) | **588 (59 %)** |
| dont jugées, par l'ombre ou à l'œil | 311 | 499 |
| erreurs de plus de 30° parmi les jugées | 5 (1,6 %, intervalle 0,3 à 3,1) | **1 (0,2 %, intervalle 0 à 0,7)** |
| dont inversions | 2 | 1 |
| idem, à nombre égal de lectures (311 plus sûres) | 5 | 0 |
| contrôles cachés : erreurs parmi les lectures confirmées par l'ombre | 0 sur 34 | 0 sur 53 |
| acceptées, illisibles à l'œil | 25 | 86 |
| acceptées, sans machine à cet endroit | 1 | 3 |

**Réponse à la question posée : équivalent, et même meilleur.** L'écart est de −1,4 point (intervalle à 95 % : −2,9 à −0,1) pour
une limite fixée à +1.

Ce qui fragilise ce résultat, et ce qui a été vérifié en plus (décidé après coup, donc moins probant) :

- **Les images illisibles à l'œil cachent plus d'erreurs que les autres**, et le candidat en accepte davantage. Comparées aux
  autres machines de la même scène, 21 lectures du candidat sur 68 s'en écartent de plus de 30°, et 13 sur 21 pour la 1.1.0. Une
  partie de ces écarts est normale : les annotations elles-mêmes s'en écartent dans 12 à 15 % des cas.
- **En comptant tous ces écarts et toutes les lectures sans machine comme des erreurs**, le candidat reste devant : 4,4 % contre
  5,7 %. L'écart n'est alors plus significatif (−4,0 à +1,5 points).
- L'ombre est indépendante de la lecture directe, mais le candidat a appris sur des étiquettes confirmées par ces mêmes réseaux
  d'ombre. Les 60 contrôles cachés répondent à ce doute : aucune erreur commune. Ombre utilisée : confiance d'au moins 0,7 et
  position confirmée par au moins deux machines.
- Les annotations sont faites par Claude, pas par un expert, et ne portent que sur la France et un seul type de capteur.

## Contrôle sur capteurs

Fait après les deux tests, sans critère fixé d'avance. Aucune machine d'apprentissage à moins de 20 km de SMARTEOLE.

| SMARTEOLE, SPOT 7 à 1,5 m, 7 machines, chaîne complète | 1.1.0 | candidat |
|---|---|---|
| acceptées automatiquement | 3 | **7** |
| à moins de 10° de la nacelle mesurée | 6 | **7** (8,2° au pire) |
| fausses | 1 (135°, envoyée en vérification) | **0** |

À La Haute Borne (12 lectures), les deux versions donnent les mêmes angles à quelques degrés près ; les capteurs y sont trop
décalés pour les départager. Détail SMARTEOLE : `results/scada_smarteole_candidat.csv`.

## Où en est la décision

La règle publiée avant le premier test tient : **la 1.1.0 reste la version livrée** tant que le responsable du projet n'en décide
pas autrement. Pour le candidat : beaucoup plus de lectures acceptées à 1,5 m, moins d'erreurs, bien moins de machines vues à tort.
Contre lui : le critère 2 du premier test, et plus d'erreurs acceptées si l'angle de visée d'une vue très oblique n'est pas fourni
(14 % d'inversions contre 8 %).

**Décision du responsable du projet, le 24 décembre 2026 : le candidat remplace la 1.1.0**, au vu de ces résultats. Il est livré
sans aucun réapprentissage, avec les empreintes ci-dessus et les mêmes seuils, sous le numéro 1.2.0. Seules les marges d'erreur ont
été recalculées (`scripts/20_fit_intervals.py`, 432 images). La 1.1.0 reste disponible dans l'historique (commit `2f0ecab`).

Relevé pendant la mise en place : sur les 99 images Maxar, la 1.2.0 accepte une erreur de 65° (vue très oblique, confiance de 0,62) ;
la 1.1.0 n'en acceptait aucune à cette résolution (`results/v1_2_ombre.json`, `results/ombre_test.json`).

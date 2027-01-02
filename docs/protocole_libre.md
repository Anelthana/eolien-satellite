# Réseaux appris sur des images libres : protocole

Écrit et publié avant l'apprentissage et avant toute lecture des examens par les réseaux candidats.

## Pourquoi

Les réseaux « monde » acceptent 9 points de machines en plus, mais une partie de leurs images d'apprentissage ne peut être copiée que pour un usage non commercial. On cherche le même gain avec
des images libres, et moins d'erreurs sur les petites machines.

## Apprentissage

Mêmes réseaux, même taille, mêmes règles de décision que la 1.4.0. On repart de ses poids et on ajoute :

- **NAIP**, photos aériennes des États-Unis (0,6 à 1 m, domaine public), autour de machines de la base publique USWTDB, qui donne leur taille. La moitié au moins des vues : des pales de moins de 20 m.
  L'heure n'est pas publiée : elle se déduit de l'ombre des mâts, commune à toute une photo ;
- **Satellogic EarthView** (satellite, 1 m, CC BY 4.0).

Étiquettes sans annotation, comme pour « monde » : la machine et son ombre concordent, ou l'une des deux concorde avec les voisines. Aucune image fMoW ni Maxar.

**Jamais utilisés pour apprendre ni pour régler :**
- toute machine à moins de 15 km d'une machine des essais laser américains (Tehachapi compris) ;
- toute machine à moins de 10 km d'un lieu fMoW des examens ;
- Satellogic : 40 % des mailles de 1°, tirées par empreinte de leur nom ; SpaceEye-T en entier.

Une seule candidate passe l'examen. Durée d'apprentissage et seuils ne se règlent que sur les parts de réglage (France, et 603 photos du monde).

## Examen, contre la 1.4.0 sur les mêmes fichiers

1. **Justesse**, monde : les 2 344 photos de l'examen du gros plan, avec l'heure. Cas jugés à l'aveugle comme dans `protocole_dinov3.md` (une IA, Claude, pas un expert). Au plus autant d'erreurs franches
   que la 1.4.0, en taux.
2. **Un vrai gain**, l'un des deux suffit :
   a. au moins 3 points de machines acceptées en plus sur ces photos ;
   b. Tehachapi sans l'heure, pales de moins de 18 m : part des lectures acceptées à plus de 90° du laser au moins divisée par deux (1.4.0 : 16 sur 88), avec au moins 70 acceptées.
3. **Pas de recul contre le laser**, Estonie, jeu principal, avec l'heure : au moins 180 acceptées (185), écart médian d'au plus 3,0° (2,7°), au plus 2 écarts de plus de 30° (1).
4. **Satellite jamais vu**, mailles Satellogic réservées, avec l'heure : au moins autant de machines acceptées, et pas plus de lectures où la machine et son ombre diffèrent de plus de 30°, en taux.
5. **France** : au moins 880 lectures acceptées (892).
6. **Capteurs** : écart médian d'au plus 1° de plus que la 1.4.0 dans chacun des deux parcs.

Tous tenus : la candidate est proposée comme prochaine version. Un seul manque : elle n'est pas livrée, et le résultat est publié tel quel. SpaceEye-T est lu à part, sans critère.

**Limites connues d'avance.** Tehachapi, l'Estonie et les photos du monde ont déjà servi à examiner d'autres versions : leurs défauts ont inspiré cet essai, même si aucune de leurs images ne sert à apprendre.

## Candidate figée

Écrit le 27 décembre 2026, après le réglage et avant l'examen. Empreintes SHA-256 (début) des réseaux ONNX : `hub` 7c2b5977bb8ef5da, `yaw` 5df1c4334e65dab3, `shadow_hub` ab433e61cdd9347b,
`shadow_yaw` d940eb596864440f. Règles et intervalles : ceux de la 1.4.0, inchangés.

- **Images apprises** : 1 882 vues Satellogic, 3 007 vues NAIP de grandes et moyennes machines, 2 781 de petites (montrées à deux échelles), plus les images de la 1.4.0 (France, Nouvelle-Zélande,
  simulation). Étiquettes automatiques ; une centaine de vignettes regardées. **Écart au protocole** : les petites machines font 48 % des vues NAIP étiquetées, pas « la moitié au moins » ; elles sont
  tirées deux fois plus souvent.
- **Deux tours.** Le premier voyait aussi des éoliennes dans des fondations, des toits et des arbres. Au second, ces erreurs deviennent des contre-exemples.
- **Réglage.** Trois versions comparées sur les seules parts de réglage : premier tour, second tour, moyenne des deux. Le second est retenu : un peu moins de gain que la moyenne, mais moins de lectures
  gagnées qui contredisent le vent (6 sur 52, contre 10 sur 63).

| Part de réglage | 1.4.0 | Candidate |
|---|---|---|
| Monde, 962 positions : acceptées | 662 | 711 |
| France, 3 120 positions : acceptées | 1 465 | 1 481 |
| France : lieux « sans éolienne » | 1 525 | 1 451 |

## Résultat de la première candidate : les six critères sont tenus

Examen du 27 décembre 2026. **Cette candidate n'a pas été livrée** : un septième contrôle, sur les lieux vides, lui a trouvé un défaut. La version corrigée, devenue la 1.5.0, a ses propres résultats à la fin de cette page.

| Critère | Demandé | 1.4.0 | Candidate | |
|---|---|---|---|---|
| 1. Monde : erreurs franches parmi les lectures acceptées | pas plus que la 1.4.0 | 2,3 % (0,6 à 7,1) | 2,2 % (0,5 à 6,9) | tenu, à égalité |
| 2a. Monde : machines acceptées sur 2 344 photos | 3 points de plus | 1 929 | 2 021, soit **3,9 points de plus** | tenu |
| 2b. Tehachapi sans l'heure, pales de moins de 18 m : à plus de 90° du laser | part divisée par deux | 16 sur 88 (18,2 %) | 13 sur 138 (9,4 %) | **manqué de peu** ; 2a suffisait |
| 3. Estonie, laser, avec l'heure : acceptées ; écart médian ; à plus de 30° | 180 ; 3,0° ; 2 | 185 ; 2,7° ; 1 | 190 ; 2,75° ; 2 | tenu, à la limite |
| 4. Satellogic, mailles réservées : acceptées ; machine et ombre à plus de 30° | autant ; pas plus | 1 210 ; 5,0 % | 1 270 ; 4,2 % | tenu |
| 5. France : lectures acceptées | 880 | 891 | 901 | tenu |
| 6. Capteurs, écart médian : La Haute Borne ; SMARTEOLE | 1° de plus au maximum | 3,3° ; 3,5° | 2,6° ; 3,5° | tenu |

**Ce que la candidate apporte : des machines lues en plus, surtout les petites, pas une meilleure justesse.**

- **Tehachapi avec l'heure** : 502 machines acceptées sur 586 au lieu de 303, écart médian au laser de 6,3° au lieu de 10,1°. Pour les pales de moins de 18 m : 214 au lieu de 53, et 3,5° au
  lieu de 9,7°. L'apprentissage a vu des machines californiennes du même genre, jamais celles-ci (15 km au moins les séparent) : ce gain ne se transpose pas forcément ailleurs.
- **Monde** : 122 lectures gagnées, 30 perdues. Des gagnées, 74 sont justes, 2 fausses et 46 illisibles à l'œil.

**Ce qui ne va pas mieux, ou moins bien :**

- Les 2 erreurs tirées au sort dans le monde sont les mêmes pour les deux versions. Avec 120 cas tirés, un écart de 0,1 point ne veut rien dire.
- **Près de 4 cas sur 10 ne se jugent pas à l'œil** (134 sur 348). Si toutes ces lectures étaient fausses, le taux monterait à 27 % pour les deux versions.
- **L'intervalle « à 90 % » contient l'annotation dans 79 % des cas** tirés au sort (1.4.0 : 71 %, voir la correction en fin de page). L'œil se trompe lui-même de quelques degrés, mais cela n'explique peut-être pas tout.
- Tehachapi : les écarts de plus de 90° avec l'heure passent de 7 sur 303 à 11 sur 502, la même part. Entre 18 et 30 m de pale, l'écart médian reste de 9°.
- Estonie sans l'heure : 198 acceptées au lieu de 192, mais 4 écarts de plus de 30° au lieu de 3.
- France : sur toutes les scènes, vent faible compris, la machine et son ombre diffèrent de plus de 30° dans 5,9 % des lectures acceptées au lieu de 5,3 %. Des 23 lectures à plus de 45° du vent,
  22 avaient déjà été annotées et sont justes ; la dernière (scène 1120_2016) est illisible, regardée en connaissant la réponse.

**SpaceEye-T, à part, sans critère** : le parc d'Enriquillo, 75 machines, 5 dates, images de 25 cm ramenées à 0,5 m, visées de 15 à 50°. 374 positions dans l'image, 324 lectures acceptées
par la 1.4.0 et 323 par la candidate. **Aucune ne s'écarte de plus de 45° de la direction commune du parc**, et les deux versions ne s'opposent jamais. Trois réserves : ce n'est pas une mesure
indépendante, le parc regarde toujours vers l'est-nord-est (67 à 74°), et les positions ont dû être recalées à la main à chaque date, de 9 à 105 m. Sans ce recalage, la lecture n'a pas été essayée.

**Annotation** : trois regards à l'aveugle par une IA (Claude), mélangés et renumérotés ; la réponse retenue est celle donnée deux fois. Les deux premiers regards diffèrent de 4° en médiane
sur 157 cas, et une fois de plus de 30°.

**Écart au protocole : trois erreurs de saisie.** En enregistrant les angles, l'IA a écrit des valeurs différentes de celles notées devant les images : 21 au premier regard, puis 13 et 16 au second.
Les notes d'origine ont été remises chaque fois, avant toute comparaison avec les lectures. Les 16 dernières différaient de 12° au plus ; avec les valeurs fautives, la liste des cas à revoir et les deux
taux sont identiques. Le troisième regard a été écrit une seule fois, sans recopie. C'est une raison de plus de faire annoter un échantillon par des personnes.

```bash
python scripts/50_dinov3_exam.py bilan --work examen --avant sorties/v140 --apres sorties/candidate --jugements r1.csv r2.csv r3.csv --out examen_libre
python scripts/38_wind_bench.py comparer --lectures results/vent_lectures.csv --sorties v140=france/v140 candidate=france/candidate --out banc
python scripts/55_sensor_parks.py --work capteurs --models src/eolien/weights candidate --out results/libre_capteurs.csv
python scripts/56_spaceeye.py images --positions eoliennes.csv --out spaceeye
```

Cas et annotations : `data/libre_jugements.csv` (`avant` : 1.4.0 ; `apres` : candidate). Chiffres : `results/libre_bilan.json`, `libre_laser_estonie.csv`, `libre_laser_us.csv`,
`libre_capteurs.csv`, `libre_spaceeye.csv`. Les images fMoW ne sont pas redistribuées.

Réseaux de la version corrigée, livrés dans `src/eolien/weights/` (empreintes SHA-256). Seul `hub.onnx` diffère de la première candidate (7c2b5977bb8ef5da, commit `b5594d5`) :

| Fichier | Empreinte |
|---|---|
| `hub.onnx` | `48f5e63b227ca145bfe62b34b2882d53296dd8b254d3eae80efb854b703a5684` |
| `yaw.onnx` | `5df1c4334e65dab366fa904e8069af999c995b53a00ef6663893311bf3ed0260` |
| `shadow_hub.onnx` | `ab433e61cdd9347bd3617280ac000c1c43bb43f74f35f434e97a3de28e884fab` |
| `shadow_yaw.onnx` | `d940eb596864440fdf5ee4f44f758972621ad25fd79da52a86af1b26a32e3d90` |

## Correction après l'examen : un défaut que les critères ne voyaient pas

Écrit le 27 décembre 2026, avant de relire l'examen avec la version corrigée.

**Le défaut.** Un contrôle ajouté juste avant la livraison, sur 877 lieux vides des photos de l'examen (`45_close_up_exam.py vides`) : le premier réseau de la candidate croit voir une machine dans 165 cas,
contre 24 pour la 1.4.0. Ces lieux partent « à vérifier » (318 au lieu de 96) ; 5 sont acceptés au lieu de 2. Vues à l'œil, 4 de ces 5 lectures tombent près de vraies machines absentes de la liste ;
la dernière est inventée. **Aucun des six critères ne portait sur les lieux vides : c'était un oubli.** La candidate ci-dessus n'est donc pas livrée.

**La correction.** Un seul réseau change, `hub.onnx` : moyenne, à parts égales, des poids de celui de la 1.4.0 et de celui de la candidate. Choisie sur les seules parts de réglage (701 lieux vides,
2 237 machines), parmi sept réseaux :

| Premier réseau, réglage, photos du monde | Lieux vides vus à plus de 0,5 | Machines vues à plus de 0,5 | Aire sous la courbe |
|---|---|---|---|
| 1.4.0 | 1,6 % | 85,4 % | 0,962 |
| candidate | 30,2 % | 93,2 % | 0,947 |
| **moyenne des poids** | **3,6 %** | **89,3 %** | **0,963** |

Chaîne complète, 962 positions de réglage : 704 acceptées (candidate 711, 1.4.0 662). Empreinte de `hub.onnx` corrigé : 48f5e63b227ca145.

**La règle.** Les six critères sont remesurés sur les mêmes fichiers, sans changement, et un septième s'ajoute :

7. **Lieux vides**, les 877 mêmes : au plus 5 points de plus que la 1.4.0 qui ne soient pas déclarés « aucune éolienne » (1.4.0 : 98, soit 11,2 %), et au plus une lecture acceptée là où l'œil ne voit
   aucune machine à moins de 110 m.

Tous tenus : la version corrigée devient la 1.5.0. Un seul manque : elle n'est pas livrée. **Réserve** : le protocole prévoyait une seule candidate ; celle-ci est la deuxième à passer cet examen.
Le défaut a été trouvé sur ses photos, mais la correction n'a été ni choisie ni réglée sur elles.

## Résultat de la version corrigée : les sept critères sont tenus

Examen du 27 décembre 2026. Elle devient la **1.5.0**.

| Critère | Demandé | 1.4.0 | Première candidate | **1.5.0** |
|---|---|---|---|---|
| 1. Monde : erreurs franches parmi les lectures acceptées | pas plus que la 1.4.0 | 2,3 % (0,6 à 7,1) | 2,2 % | **2,3 %** (0,6 à 7,0), à égalité |
| 2a. Monde : acceptées sur 2 344 photos | 3 points de plus | 1 929 | 2 021 | **2 003**, soit 3,2 points de plus |
| 2b. Tehachapi sans l'heure, pales de moins de 18 m : à plus de 90° | part divisée par deux | 16 sur 88 | 13 sur 138 | 18 sur 119, **manqué** ; 2a suffit |
| 3. Estonie, avec l'heure : acceptées ; écart médian ; à plus de 30° | 180 ; 3,0° ; 2 | 185 ; 2,7° ; 1 | 190 ; 2,75° ; 2 | **189 ; 2,7° ; 2**, à la limite |
| 4. Satellogic : acceptées ; machine et ombre à plus de 30° | autant ; pas plus | 1 210 ; 5,0 % | 1 270 ; 4,2 % | **1 279 ; 4,5 %** |
| 5. France : acceptées | 880 | 891 | 901 | **898** |
| 6. Capteurs, écart médian : La Haute Borne ; SMARTEOLE | 1° de plus au maximum | 3,3° ; 3,5° | 2,6° ; 3,5° | **2,6° ; 3,5°** |
| 7. Lieux vides (877) : pas déclarés vides ; machines inventées acceptées | 5 points de plus au maximum ; 1 | 98 (11,2 %) ; 0 | 323 (36,8 %) ; 1 | **136 (15,5 %) ; 0** |

- **Ce que la correction coûte** : à Tehachapi avec l'heure, 454 machines acceptées sur 586 (première candidate 502, 1.4.0 303), écart médian de 7,3° (6,3° ; 10,1°), 14 écarts de plus de 90° (11 ; 7).
  Pales de moins de 18 m : 169 acceptées (214 ; 53), 4,8° (3,5° ; 9,7°), 10 écarts de plus de 90° (4 sur 53 pour la 1.4.0). Le premier réseau, plus prudent, laisse de côté des petites machines.
- **Ce qu'elle rapporte en France** : 248 positions « à vérifier » au lieu de 334 (1.4.0 : 228). Les 22 lectures acceptées à plus de 45° du vent sont toutes justes d'après les annotations de `data/vent_jugements.csv`.
  Machine et ombre à plus de 30° : 5,8 % des lectures acceptées (1.4.0 : 5,3 %).
- **Machines simulées de 18 m de rotor** (270, à 40 cm par pixel, avec l'heure), regardées après l'examen : 140 acceptées dont 3 à l'envers, contre 77 dont 15 pour la 1.4.0.
- **Estonie sans l'heure** : 198 acceptées, 2,05°, 4 écarts de plus de 30° dont 3 de sens, comme la première candidate.
- **SpaceEye-T** : 322 lectures acceptées sur 374, aucune à plus de 45° de la direction du parc.
- **Monde** : 99 lectures gagnées sur la 1.4.0 (57 justes, 3 fausses, 39 illisibles), 25 perdues. Si toutes les lectures illisibles étaient fausses, le taux monterait à 28 %. L'intervalle « à 90 % » contient
  l'annotation dans 78 % des cas tirés au sort (1.4.0 : 71 %, voir la correction en fin de page).

**Annotation.** Sur 1 989 photos acceptées par les deux candidates, les lectures diffèrent de 4° au plus : les annotations déjà faites servent donc telles quelles, dont 119 des 120 cas tirés au sort. Restaient 14 cas nouveaux, dont 11
acceptés par la 1.5.0. Ils ont été regardés une seule fois, mélangés à 13 cas déjà annotés : sur les 11 jugés lisibles, l'écart à la première annotation est de 8° au plus. **Réserve** : l'IA avait vu la liste des 14 lectures avant de regarder les planches,
mélangées et sans nom. 10 de ces 14 cas sont illisibles.

```bash
python scripts/57_open_exam.py --out bilan.json      # refait les chiffres du monde, sans image
```

Lectures et annotations : `results/libre_lectures.csv`, `libre_vides.csv` ; dans les autres fichiers `results/libre_*`, la 1.5.0 est notée `v150` et la première candidate `candidate`.

**Correction du 27 décembre 2026.** Les 71 % attribués à la 1.4.0 étaient calculés avec les marges de la 1.3.1, restées dans la colonne `avant_marge` de `results/libre_lectures.csv`. Avec celles que la 1.4.0 livrait vraiment : 77 %.
Ces marges ont été reprises depuis, et la part de l'œil mesurée : [protocole_marges.md](protocole_marges.md).

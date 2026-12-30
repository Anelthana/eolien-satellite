# Examen mondial à haute résolution : protocole

Écrit et publié avant toute lecture des images de test, par un modèle ou à l'œil. Les règles et les critères ne changent plus ensuite.

## Pourquoi

Les jeux précédents ne disent presque rien du reste du monde : la France à 1,5 m, et 99 images Maxar prises après des catastrophes. Une
version destinée à des parcs de tous pays doit être jugée sur des machines, des sols et des soleils de tous pays, à la résolution que
les exploitants achètent.

## Matériel

- **Images** : archive publique « Functional Map of the World » (fMoW), classe « wind_farm ». WorldView-2 et 3, GeoEye-1, QuickBird ;
  0,3 à 0,6 m ; 2002 à 2017 ; heure à la seconde, soleil et angle de visée fournis. Chaque lieu est une éolienne, photographiée à
  plusieurs dates. Certaines images précèdent la construction : c'est voulu, une machine absente doit être déclarée absente.
- **Positions** : OpenStreetMap (diffusion Overture 2026-12-16.0), sans tri.
- **Vent** : ERA5 à 100 m, au lieu et à l'heure de la prise.
- **Usage** : la [licence](https://github.com/fMoW/dataset/blob/master/LICENSE) n'autorise la copie et le partage des images que pour un
  usage non commercial (article 2a). Elle précise que les algorithmes appris dessus ne sont pas des « matériaux dérivés » (article 1a).
  Aucune image n'est redistribuée ici. *(Précision ajoutée après le gel, licence relue mot à mot ; rien d'autre ne change.)*

## Séparation

Mailles de 1° tirées au sort par une empreinte du nom de la maille (`scripts/40_world_archive.py`, fonction `split`), avant toute lecture :

| Part | Images | Lieux | Pays |
|---|---|---|---|
| apprentissage | 2 543 | 1 174 | 50 |
| réglage | 626 | 339 | 30 |
| **test** | **2 752** | **1 273** | **41** |

La France ne figure pas dans le test, puisque ses parcs ont servi à l'apprentissage. Un lieu de test à moins de 10 km d'un lieu
d'apprentissage a été versé dans le réglage.

## Versions comparées

La 1.2.0 livrée (commit `67a2dce`) et la candidate 1.3.0rc2, figée ci-dessous, chacune par sa ligne de commande, sur les mêmes fichiers :
angle de visée et heure fournis, aucune donnée de vent transmise. Seule compte, dans chaque image, la machine photographiée (la plus proche
du lieu annoncé, à moins de 70 m).

## Mesure

1. **Cas suspects, tous jugés.** Lecture acceptée par l'une ou l'autre version, vent d'au moins 5,5 m/s et stable (moins de 25° de rotation
   en une heure), et écart au vent de plus de 45°.
2. **Tirage au sort.** 240 autres prises, tirées parmi toutes celles qu'au moins une version accepte, par tous les vents. Elles montrent ce
   que le vent ne peut pas voir : erreurs par vent faible, erreurs voisines de la direction du vent, machines imaginaires.
3. **Jugement à l'aveugle.** Tout est mêlé et mis en planches dans le désordre, sans azimut lu, sans vent, sans nom de version. L'azimut est
   annoté à l'œil sur la machine et sur son ombre, ou bien la prise est notée « pas de machine » ou « illisible ». Une case peut être
   agrandie avant d'être annotée.
   **Second regard**, lui aussi à l'aveugle : les annotations illisibles, ou contredites par l'une des versions, sont mêlées à autant d'autres
   cas (vingt au moins), renumérotées, agrandies et annotées de nouveau. Celles qui changent alors passent à un troisième regard, mêlées de
   la même façon. On retient la réponse donnée deux fois ; si aucune ne se répète, le cas est illisible.
4. **Erreur franche** : plus de 30° d'écart à l'annotation, ou pas de machine. Une machine arrêtée qui tourne le dos au vent n'est pas une
   erreur. Les cas illisibles sont comptés à part, puis comme erreurs dans un second taux, pessimiste.
5. Taux d'une version = (erreurs parmi ses cas suspects + taux d'erreur de son tirage × nombre de ses autres lectures acceptées) / nombre de
   ses lectures acceptées. Intervalle à 95 % par simulation des deux comptages (lois bêta de Jeffreys) : il n'est jamais nul, même sans
   erreur vue. Plusieurs dates d'un même lieu ne sont pas indépendantes : le nombre de lieux distincts en erreur est donné aussi.

## Critères de livraison

La candidate remplace la 1.2.0 si, sur la part de test :

1. son taux d'erreurs franches est au plus de 1 %, et n'est pas supérieur à celui de la 1.2.0 ;
2. elle accepte **au moins 10 points de plus** de machines photographiées ;
3. sur les machines que les deux versions acceptent, l'écart médian au vent ne se dégrade pas de plus de 0,5° ;

et si les critères 1 à 5 de [protocole_vent.md](protocole_vent.md) sont tenus, sans en changer un mot. Ces jeux-là ont déjà été lus par la première
candidate (1.3.0rc1), qui a échoué au critère 3 : c'est donc un **second regard**, annoncé comme tel. Aucun réglage de la nouvelle candidate n'est
choisi dessus.

Sinon, elle n'est pas livrée et le résultat est publié tel quel.

## Recherche sans liste de positions

Mesurée à part, une seule fois elle aussi : elle n'entre pas dans la décision ci-dessus. `eolien find` parcourt 150 images de test tirées au
sort, à raison d'une par lieu, sans aucune position. Deux nombres :

- **trouvées** : part des machines lues et acceptées avec leur position que la recherche trouve **et confirme**, à moins de 30 m du pied.
  Attendu : au moins 90 % ;
- **fausses** : lieux confirmés à plus de 60 m de toute machine connue, jugés à l'œil un par un. Fausse, s'il n'y a pas de mât à moins de
  30 m du point annoncé : une vraie machine mal placée compte donc comme fausse. Attendu : au plus une pour 10 km².

Si l'un des deux n'est pas tenu, la commande est livrée avec la mention « à l'essai » et ses chiffres.

## Répétition

La mesure entière a d'abord été faite sur la part de réglage (603 prises, 141 cas annotés deux fois), pour essayer les outils. Elle a servi à
fixer la règle du second regard : une pale en mouvement, prise pour la nacelle, avait donné une annotation fausse de 180°.

## Candidate figée (25 décembre 2026, version 1.3.0rc2)

| Fichier | sha256 |
|---|---|
| `hub.onnx` | `99c18689a774a6cbb5cd5625088b49fa7d8b0e22ab53e9f69dd8cfc07575ed47` |
| `yaw.onnx` | `9e18e5069844b3bf137e473f19d170e59ec609f93824faed6cc679802a109216` |
| `shadow_hub.onnx` | `1a8a5b3ed778b054303b76b6483645766928eef9278719f20c9d84b66290f493` |
| `shadow_yaw.onnx` | `ffc50034bda6b8a9e8b88c8ded5fb0d478a4e4358ab88763a636b065bc0fa4ad` |
| `calibration.json` | `5b91e72f6502fdc672d4cc21cc378972153d2af04491433912d3579d2ad146bb` |

Le code est celui du commit qui contient ce tableau. Les règles d'acceptation sont celles de la 1.3.0rc1. Chaque réseau est la moyenne des
poids de deux apprentissages successifs, le second avec les fausses machines du premier.

Sur la part de **réglage**, qui a servi à choisir la candidate : ces chiffres sont donc flatteurs.

| 603 machines photographiées, 326 lieux | 1.2.0 | 1.3.0rc2 |
|---|---|---|
| acceptées | 398 (66 %) | 527 (87 %) |
| à plus de 45° d'un vent établi | 31 | 38 |
| écart médian au vent, sur les machines que les deux acceptent | 10,5° | 10,6° |
| recherche sans positions : trouvées et confirmées | | 165 sur 176 (94 %) |
| recherche : fausses | | 1 sur 25 km² |

## Résultat : examen mondial réussi, candidate non livrée

Lue une seule fois, le 25 décembre 2026 : 2 664 machines photographiées, 1 237 lieux. 313 cas jugés à l'aveugle.

| Critère | 1.2.0 | 1.3.0rc2 | |
|---|---|---|---|
| 1. erreurs franches parmi les lectures acceptées | 4,0 % (intervalle 2,0 à 7,4) : 13 sur 246 jugées | 0 % (moins de 1,1) : 0 sur 287 jugées | tenu |
| 2. machines photographiées acceptées | 1 634 (61,3 %) | 2 049 (76,9 %) | tenu : 15,6 points de plus |
| 3. écart médian au vent, 670 machines acceptées par les deux | 11,7° | 11,3° | tenu |

Elle échoue pourtant à deux des cinq critères de [protocole_vent.md](protocole_vent.md) : **elle n'est donc pas livrée**.

- Les 13 erreurs de la 1.2.0 : douze azimuts faux, dont huit en Inde, sur de petites machines à mât en treillis, et une machine imaginaire.
- Annotations : 33 cas revus une deuxième fois, 21 une troisième, 21 une quatrième. Deux seulement ont changé. Le cas 154 était illisible au premier
  regard, puis lu 176° deux fois. Le cas 87, pris très en biais, a été lu 175°, 278°, puis 182° : le deuxième regard avait pris une pale pour la nacelle.
  Le taux de la candidate ne dépend pas de lui : s'il était illisible, son taux pessimiste serait de 0,4 %.
- Correction d'outil faite après le gel : « relire » comparait les annotations aux mauvaises lectures quand le fichier n'était pas trié. Vu et
  corrigé avant le deuxième regard. Ni les lectures ni les taux n'en dépendent.
- Les annotations sont dans `data/monde_jugements.csv`, les chiffres dans `results/monde_1.3.0rc2.json`.

**Recherche sans liste de positions**, sur 150 images et 29,8 km² :

| | attendu | mesuré | |
|---|---|---|---|
| machines acceptées avec leur position que la recherche trouve et confirme | au moins 90 % | 153 sur 197 (77,7 %) | **non tenu** |
| fausses, par 10 km² | au plus 1 | 0,3 (une seule) | tenu |

Sept machines confirmées étaient loin de toute position connue. Six existent bien et manquaient à la liste ; la septième est fausse. La commande
est donc livrée « à l'essai ».

## Contrôle de précision : les duels

Ajouté le 25 décembre 2026, après la décision et avant d'ouvrir la moindre photo ci-dessous. Il ne change pas la décision : il répond à la
question que laissent les deux critères manqués (99 images Maxar, 7 machines de SMARTEOLE). **La candidate est-elle moins précise que la 1.2.0 ?**

- **Photos** : celles de la part de test que personne n'a encore regardées, où les deux versions acceptent la machine et la lisent à 8 à 30°
  l'une de l'autre. Toutes sont prises, une par lieu : il y en a 64. En dessous de 8°, l'œil ne départage plus ; au-delà de 30°, c'est une
  erreur franche, déjà comptée.
- **Annotation à l'aveugle** : axe du rotor mesuré sur les bouts de pales, la nacelle et l'ombre, sans voir aucune des deux lectures. Une photo
  qui ne se lit pas à 5° près est mise à part, et comptée.
- **Mesure** : quelle version est la plus proche de l'annotation, et de combien.
- **Lecture** : si la candidate gagne au moins la moitié des duels, la perte ne se retrouve pas sur des images neuves. Sinon, elle est réelle.

### Résultat des duels : la perte ne se retrouve pas

57 photos sur 64 ont pu être mesurées à 5° près. Les 7 autres (petites machines à treillis, floues ou prises dans des buissons) sont mises à part.

| | 1.2.0 | 1.3.0rc2 |
|---|---|---|
| plus proche de l'annotation | 7 duels | **50 duels** sur 57 (88 %, intervalle 77 à 94) |
| écart médian à l'annotation | 13,3° | **4,7°** |
| à 10° près ou mieux | 18 | **49** |

**Sur des images neuves, la candidate est la plus précise des deux** quand elles se contredisent. Les deux critères manqués portent sur 99 images
et sur 7 machines d'un seul parc.

Ce que ces chiffres ne disent pas : les duels ne regardent que les machines où les versions diffèrent de 8 à 30°, soit 78 sur 1 503 acceptées
par les deux. Dans 94 % des cas elles sont à moins de 8° l'une de l'autre, et rien ne permet de les départager à l'œil.

Contrôle ajouté après coup, sans annotation : par vent établi, 151 machines sont lues à 4 à 30° d'écart. La candidate est la plus proche du vent
94 fois, la 1.2.0 57 fois (une chance sur 300 d'obtenir un tel partage par hasard).

Annotations : `data/monde_duels.csv` ; chiffres : `results/monde_duels.json`.

## Précision et intervalles sur les cas jugés

Calculé après la décision, sur les annotations de l'examen (étape `bilan` de `scripts/42_world_exam.py`, chiffres dans
`results/monde_bilan.json`).

| | 1.2.0 | 1.3.0rc2 |
|---|---|---|
| lectures acceptées et annotées | 245 | 287 |
| à moins de 10° de l'annotation | 87 % | **95 %** |
| idem, sur les 220 que les deux acceptent | 91 % | **97 %** |
| idem, parmi celles-ci, visée de plus de 25° (77) | 84 % | **99 %** |
| écart médian à l'annotation | 3,6° | 3,7° |
| intervalle à 90 % : contient l'annotation (cas tirés au sort) | 185 lectures, **89,7 %** | 225 lectures, 87,1 % |
| demi-largeur médiane de cet intervalle | 11,4° | **7,1°** |

- L'écart médian ne départage rien : il est du même ordre que l'erreur d'annotation. La différence est dans les écarts de plus de 10°.
- L'intervalle de la candidate est plus étroit, et un peu trop : il manque 3 points de couverture. Une partie vient de l'annotation elle-même.

## Troisième voie : sans les images fMoW

Annoncé le 25 décembre 2026, avant d'ouvrir les lectures. **Pour information : ce n'est pas une nouvelle chance de réussir l'examen.**

- **Pourquoi** : les réseaux de la 1.3.0rc2 ont en partie appris sur des images à usage non commercial. Ceux de la 1.3.0rc1 n'en ont vu aucune. Si un
  juriste écarte les premiers, que perd-on avec les seconds ?
- **Quoi** : le code de la 1.3.0rc2, inchangé, avec les réseaux et la calibration de la 1.3.0rc1 (commit `ba01736`, option `--models`).
- **Mêmes jeux, mêmes règles** : examen mondial, banc France, 99 images Maxar, deux parcs à capteurs. Les cas déjà annotés gardent leur annotation ;
  un cas que personne n'a jugé l'est à l'aveugle avant d'ouvrir la lecture.
- **Déjà connu** : avec son propre code, la 1.3.0rc1 a échoué à deux critères du banc France, les mêmes que la 1.3.0rc2. Sur l'examen mondial, elle accepte
  67 % des machines, sans erreur franche sur 248 lectures jugées.

### Résultat : la candidate la plus simple à employer, mais elle ne passerait pas l'examen non plus

Lue une seule fois, le 25 décembre 2026. Cinq cas que personne n'avait jugés l'ont été à l'aveugle (numéros 313 à 317 de
`data/monde_jugements.csv`). Cette association est devenue la **1.3.0rc3** : ses réseaux sont ceux du paquet, ceux de la 1.3.0rc2 sont dans
`models/monde/`.

| Critère | 1.2.0 | 1.3.0rc3, sans fMoW | 1.3.0rc2 | la 1.3.0rc3 le tiendrait-elle ? |
|---|---|---|---|---|
| Monde 1. erreurs franches parmi les lectures acceptées | 4,0 % (2,0 à 7,4) | 0 % (moins de 1,3) : 0 sur 256 jugées | 0 % (moins de 1,1) | oui |
| Monde 2. machines photographiées acceptées | 1 634 (61,3 %) | 1 803 (67,7 %) | 2 049 (76,9 %) | **non** : 6,4 points de plus, pas 10 |
| Monde 3. écart médian au vent, 645 machines acceptées par les deux | 11,7° | 11,2° | | oui |
| France 1. erreurs franches | 14 sur 887 | 0 sur 892 | 1 sur 894 | oui |
| France 2. lectures acceptées | 887 | 892 | 894 | oui |
| France 3. Maxar, angle fourni : à moins de 10° | 95 sur 99 | 91 sur 99 | 89 sur 99 | **non** |
| France 4. Maxar sans angle : erreurs acceptées de plus de 30° | 2 sur 72 | 0 sur 77 | 0 sur 79 | oui |
| France 5. nacelles de La Haute Borne ; de SMARTEOLE | 2,7° ; 1,9° | 1,7° ; 3,6° | 1,9° ; 3,7° | **non** pour SMARTEOLE |

**Ce que l'on perd sans fMoW : des machines lues, pas de la justesse.**

- 9 points de machines acceptées en moins que la 1.3.0rc2, surtout en Inde (48 % au lieu de 64 %) : ailleurs, 81 % au lieu de 87 %.
- Les deux candidates acceptent 1 791 machines en commun. Leurs lectures y diffèrent de 0,7° en médiane, et jamais de plus de 30°.
- Lectures jugées à moins de 10° de l'annotation : 96 %, comme la 1.3.0rc2 (95 %), contre 87 % pour la 1.2.0.
- Sur les photos des duels, elle est plus proche de l'annotation que la 1.2.0 dans 47 cas sur 51 (écart médian 5,0° contre 13,3°).
- **Son intervalle à 90 % tient mieux** : il contient l'annotation dans 93 % des 197 cas tirés au sort. Il est plus large, 11,4° de demi-largeur médiane.
- Recherche sans positions : 108 machines retrouvées et confirmées sur 140 (77 %, attendu 90 %). Quatre étaient loin de toute position connue : trois
  existent bien ; la quatrième est une vraie machine placée à environ 75 m de son pied, donc comptée comme fausse.

Les 240 cas tirés au sort l'avaient été parmi les lectures des deux autres versions. Cela ne change rien ici : quatre photos seulement ne sont acceptées
que par la 1.3.0rc3, et toutes les quatre ont été jugées.

## Refaire les comptes

Les lectures des trois versions sont dans `results/monde_lectures.csv` et `results/vent_lectures.csv`, les annotations dans `data/`. Les taux ci-dessus
s'en déduisent sans image ni réseau, et `tests/test_published.py` le vérifie à chaque modification du dépôt :

```bash
python scripts/42_world_exam.py bilan --lectures results/monde_lectures.csv --sorties v120 rc2 rc3 --jugements data/monde_jugements.csv --out bilan
```

Maxar, capteurs, recherche et lieux vides, pour les trois versions : `results/trois_versions.json`.

## Décision

Le 25 décembre 2026, le responsable du projet a choisi de livrer la 1.3.0rc3 sous le nom de **1.3.0**, en connaissant les trois critères manqués. Ni le code
de lecture, ni les réseaux, ni la calibration n'ont changé entre-temps. Les règles ci-dessus, elles, disaient « non livrée » : c'est une décision, pas un examen
réussi.

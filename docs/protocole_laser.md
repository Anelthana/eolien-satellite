# Essai contre un relevé laser : règle fixée avant de comparer

Écrit le 26 décembre 2026, avant d'avoir fait lire une seule de ces photos à l'outil.

## Pourquoi

Presque tous nos examens comparent l'outil à des lectures faites à l'œil sur la même image. Ici, la référence est une mesure physique : un relevé laser par avion, qui touche les pales et la nacelle. Il est gratuit, comme les photos.

## Données

Environment Agency (Angleterre), Open Government Licence, dalle `TA3520`, parc d'Out Newton : 5 éoliennes d'environ 47 m de rotor. On garde les dates où photos et points laser portent **exactement le même jour**.

## Mesure laser (`scripts/46_laser_truth.py`)

- Points à plus de 30 m du sol, à moins de 40 m de la machine, séparés par passage de l'avion.
- Un gabarit en T (disque du rotor vu de dessus, et nacelle derrière lui) est ajusté à ces points. Il donne l'azimut de la nacelle vers le rotor.
- Passage gardé : au moins 25 points et 65 % des points expliqués. Avant et arrière ne sont jugés que si le gabarit retourné explique au moins 20 points de pourcentage de moins, et si les passages du jour sont d'accord entre eux.
- Plusieurs passages le même jour : moyenne. L'écart entre eux est publié, car la machine a pu tourner.

La méthode a été mise au point sur les points laser et sur un coup d'œil aux photos du 6 novembre 2014 (le rotor est bien du côté annoncé), sans aucune lecture de l'outil. Elle ne change plus.

## Lecture par l'outil

- Version 1.4.0, réseaux du paquet, aucun réglage adapté à ces photos.
- **Mesure principale** : photos ramenées à 50 cm par pixel, comme un satellite très fin. Machine seule : ni ombre (heure des photos inconnue), ni parc, ni vent (`--image-only --no-shadow`).
- À titre d'information : 20 cm et 80 cm par pixel, `models/monde`, et l'option `--close-up 1.7`.
- Chaque machine est une scène à part, car sur une photo d'avion les mâts ne penchent pas tous du même côté.

## Ce qui sera publié, quel que soit le résultat

Machines lisibles, machines acceptées, écart médian et à 90 % entre l'outil et le laser (axe, modulo 180°), inversions avant/arrière, chaque ligne dans un fichier.

## Limites connues d'avance

Un seul parc, un seul modèle d'éolienne, petite. Photos d'avion et non de satellite. L'heure des photos n'est pas donnée : photo et laser peuvent être séparés de quelques minutes ou plus, pendant lesquelles la machine tourne. Cet écart s'ajoute à l'erreur de l'outil. Les machines d'une même date ne sont pas indépendantes.

# Second essai : d'autres parcs, règle fixée avant de comparer

Écrit le 26 décembre 2026, avant d'avoir fait lire à l'outil une seule photo de ces parcs.

## Quels parcs

- **France** : les 9 570 éoliennes couvertes par le LiDAR HD de l'IGN ont été croisées avec les dates de vol de la BD ORTHO. Dix machines du Puy-de-Dôme ont des points laser et une photo du même jour, le 9 juillet 2022.
- **Angleterre** : les 9 216 éoliennes connues d'OpenStreetMap ont été croisées avec le catalogue de l'Environment Agency. On garde **toutes** les machines, hors Out Newton, qui ont des points laser et une photo du même jour, sans trier sur l'aspect des photos. Machine à moins de 35 m du sol, ou moins de 25 points au-dessus de cette hauteur : écartée.

## Mesure laser

Même principe que le premier essai, avec deux changements, réglés sur les seuls points laser des dix machines françaises, sans lecture de l'outil :

- trois tailles de gabarit, de la petite machine à la grande ;
- l'inclinaison du rotor vers l'arrière (1 à 9°) est ajustée avec les hauteurs. Sans elle, une pale de grande machine paraît tournée quand on la voit de dessus.

Contrôle : deux passages à moins d'une minute l'un de l'autre s'accordent à 1,0° en médiane (12 couples), contre 2,9° sans l'inclinaison. Passage gardé et sens jugé : mêmes seuils que le premier essai (65 % des points expliqués ; 20 points d'écart avec le gabarit retourné ; passages du jour d'accord).

## Lecture

Version 1.4.0, réseaux du paquet. **Mesure principale** : 50 cm par pixel, machine seule, comme au premier essai. En France, l'heure des photos se déduit des ombres (vers 15 h 00 UTC pour le parc ouest, 15 h 40 pour le parc est) : la lecture avec l'ombre est donnée en plus.

## Référence quand la photo et le laser ne sont pas simultanés

- **Angleterre** : moyenne des passages du jour, comme au premier essai.
- **France, parc ouest** : interpolation entre les passages de 13 h 47 et 17 h 43 UTC, entre lesquels les machines ont tourné de 10 à 40°. **Parc est** : seul passage, 17 h 44, deux heures après la photo. Ces dix machines servent donc à juger **le sens** ; leur écart d'angle est publié, mais n'entre pas dans la précision.

## Ce qui sera publié

Comme au premier essai, parc par parc puis tous parcs réunis (Out Newton compris et à part). Les machines d'un même parc et d'une même date ne sont pas indépendantes : l'écart médian est aussi donné avec un poids égal par parc et par date.

# Troisième essai : États-Unis, règle fixée avant de comparer

Écrit le 26 décembre 2026. À cet instant, l'outil n'a lu aucune photo de ces parcs. Il a lu les dix photos françaises du deuxième essai.

## Quels parcs

Les 82 705 éoliennes américaines d'OpenStreetMap ont été croisées avec les jours de vol des relevés laser publics (USGS 3DEP, d'après l'heure GPS des points) et avec le jour de chaque photo aérienne NAIP. Deux parcs ont les deux le même jour :

- **Tehachapi, Californie**, 2 juillet 2022 : 1 745 machines au plus, de toutes tailles ;
- **Virginie-Occidentale**, 11 novembre 2018 : 22 machines d'environ 80 m de moyeu.

Un troisième secteur, en Arizona, est écarté : aucun point laser haut sur ses 12 machines ce jour-là.

**Toutes** les machines sont gardées, sans trier sur l'aspect des photos, sauf : axe vertical ; pas de point laser du jour ; aucun passage laser valable.
Les photos ont 60 cm par pixel : c'est leur finesse d'origine, proche du satellite fin.

## Mesure laser

Les tailles vont de 10 à 70 m de rayon : le gabarit de taille fixe ne convient plus. Nouvelle mesure, réglée sur les seuls points laser :

1. on garde les points reliés au moyeu, au-dessus de la mi-hauteur (les arbres et les voisines tombent) ;
2. on ajuste le plan des pales, inclinaison comprise ;
3. l'arrière est le côté où la nacelle dépasse le plus de ce plan.

Un passage est gardé si 60 % au moins du poids des pales est expliqué. Il juge le sens si la nacelle dépasse plus d'un côté que de l'autre d'au moins 10 % du rayon.
Contrôle, sur les 110 premières machines : 140 couples de passages à moins d'une minute s'accordent à 0,6° en médiane ; 2 s'écartent de plus de 10°.

## Heure de la photo

Des machines ont pivoté dans la matinée : le même jour ne suffit pas. L'heure de chaque photo est déduite de la direction et de la longueur des ombres des mâts, dont le laser donne la hauteur, en réunissant les machines voisines.

- **Mesure principale** : passages à moins de 10 minutes de la photo. S'ils diffèrent entre eux de plus de 10°, la machine tournait : écartée de la précision.
- Les autres sont publiés à part, par écart de temps.

## Lecture

Version 1.4.0, réseaux du paquet, position d'OpenStreetMap, photo à sa finesse d'origine. **Mesure principale** : machine seule (ni ombre, ni parc, ni vent). À titre d'information : lecture complète avec l'heure ; réseaux `models/monde`.

## Ce qui sera publié

Lectures acceptées, écart médian, 90 % des écarts, erreurs de plus de 30°, inversions, part des écarts sous la marge annoncée ; par parc et par taille de rotor (rayon de moins de 15 m, 15 à 30 m, plus de 30 m).
Les machines d'un même parc le même jour ne sont pas indépendantes : l'incertitude est calculée en retirant au hasard des groupes de machines voisines (carrés de 2 km), pas des machines.
Les désaccords de plus de 30° seront regardés à l'œil, laser et photo côte à côte ; le compte publié restera celui d'avant ce contrôle, et les erreurs éventuelles de la référence seront dites à côté.

# Quatrième essai : Estonie, règle fixée avant de comparer

Écrit le 26 décembre 2026. À cet instant, l'outil n'a lu aucune photo d'Estonie, et aucun de ses réseaux n'y a appris.

## Pourquoi

Aux États-Unis, la photo et le laser étaient du même jour, mais séparés de plus d'une heure : l'essai jugeait le sens, pas la précision. En Estonie, l'État fait voler l'appareil photo et le laser
**dans le même avion**. L'écart de temps devrait presque disparaître, et les machines sont grandes.

## Quels parcs

Les 233 éoliennes estoniennes d'OpenStreetMap, croisées avec les relevés laser et les photos de la Maa- ja Ruumiamet (données ouvertes, source à citer). **Toutes** les machines et toutes les dates sont gardées,
sans trier sur l'aspect des photos, si :

- le jour du laser est connu (relevés dont les points portent une heure GPS complète, à partir de 2017 environ) ;
- une photo de la même campagne a été prise ce jour-là, d'après le nom de son fichier ;
- un passage laser au moins est valable.

Une même machine peut compter à plusieurs dates, plusieurs années de suite.

## Mesure laser et heure de la photo

Celles du troisième essai, **sans aucun réglage** : même code, mêmes seuils. Deux adaptations de forme : points gardés jusqu'à 100 m de la machine au lieu de 70, car des pales atteignent 82 m ;
heures de photo essayées de 5 h à 16 h UTC. L'heure vient toujours de l'ombre des mâts. Elle vérifie que la photo et le laser sont bien simultanés, au lieu de le supposer.

## Lecture

Version 1.4.0, réseaux du paquet, position d'OpenStreetMap, photo ramenée à **50 cm par pixel** (son origine est de 10 à 40 cm). Mesure principale : machine seule (ni ombre, ni parc, ni vent).
À titre d'information : lecture complète avec l'heure ; réseaux `models/monde`.

## Ce qui sera publié

- **Précision** : passages à moins de 10 minutes de la photo, photo datée d'un seul jour, passages d'accord à 10° près. Lectures acceptées, écart médian, 90 % des écarts, part des écarts sous la marge annoncée.
- **Fiabilité** : erreurs de plus de 30° et inversions parmi les lectures acceptées, sur le même ensemble ; les autres couples sont donnés à part.
- Par taille de rotor, comme au troisième essai. Incertitude calculée en retirant au hasard des carrés de 2 km, toutes dates ensemble.
- Désaccords de plus de 30° regardés à l'œil ; le compte publié reste celui d'avant ce contrôle.

## Ce qui a été vu avant d'écrire

Une seule machine (dalle 580677), pour vérifier l'accès aux photos et le nombre de points laser. Aucune lecture.

## Limites connues d'avance

Photos d'avion et non de satellite. Peu de parcs, donc peu de sites indépendants. Un paysage plat et du nord.

## Résultat

Publié dans [etude.md](etude.md#la-précision-en-degrés-enfin--lestonie) : 226 couples dans l'ensemble principal, 192 lectures acceptées, écart médian de 2,1°, 3 écarts de plus de 30°, dont 2 vraies inversions et 1 erreur du laser.
Écart au protocole : la mesure laser a été corrigée avant toute lecture pour accepter des points tous à la même hauteur (elle s'arrêtait sur une erreur). Aucun seuil n'a changé, et les mesures américaines sont identiques.

# Cinquième essai : la photo et la vérité dans le même fichier, règle fixée avant de comparer

Écrit le 27 décembre 2026. À cet instant, l'outil n'a lu aucune des photos ci-dessous, et aucun de ses réseaux n'a appris sur des photos aériennes de ces pays.

## Pourquoi

Jusqu'ici, une seule mesure en degrés se fait contre une vérité physique du même instant que la photo : l'Estonie, 226 couples, qui ont déjà servi à examiner plusieurs versions.
C'est trop peu pour juger une marge d'erreur, et c'est un seul pays.

Plusieurs relevés laser publics portent, pour chaque point, l'heure GPS à la seconde **et la couleur d'une photo prise pendant le vol**. En remettant ces couleurs à plat, on retrouve la photo aérienne.
Le même fichier donne donc l'image et la vraie orientation. Ils sont en accès libre dans le [miroir de Flai](https://github.com/flai-ai/open-lidar-data).

## Quelles machines

| Source | Années | Points par m² | Licence |
|---|---|---|---|
| Espagne : Aragon et Estrémadure, troisième couverture nationale | 2023 | 5 à 13 | CC BY 4.0, IGN-CNIG |
| Canaries, même programme | 2023-2024 | 5 à 18 | CC BY 4.0, IGN-CNIG |
| Flandre, DHMV II | 2013-2015 | 26 à 50 | données ouvertes gratuites de Flandre, source à citer |
| Luxembourg | 2019 | 19 à 33 | CC0 |
| Japon : préfecture de Shizuoka, photos livrées à part | 2019-2020 | 20 à 60 | CC BY 4.0 |

Les 4 852 éoliennes couvertes en Europe sont réparties **avant toute lecture** par cases de 0,1° (environ 10 km), selon l'empreinte SHA-256 du nom de la case (`data/laser_points_machines.csv`) :

- **examen**, un quart des cases, 1 251 machines : cet essai. 1 094 ont une photo et un laser daté, soit 1 195 couples. Trois machines d'Aragon sont perdues : leurs fichiers sont dans un autre système de coordonnées que les autres ;
- **réserve**, un quart, 1 447 machines : jamais ouvertes, pour juger une seule fois une version future ;
- **apprentissage**, la moitié, 2 154 machines : libres pour les réglages. Ceux de cet essai ont été faits là.

**Toutes** les machines d'examen sont gardées, sans trier sur l'aspect des photos, si un passage laser au moins est valable. Au Japon : les 53 machines qui ont une photo et un laser daté, soit 75 couples.

## La photo

Couleur moyenne des points de chaque case de 50 cm ; une case vide prend la couleur de la case remplie la plus proche. **Les points de la machine sont retirés avant** : au Luxembourg, ceux des pales portent
la couleur de la pale à sa vraie place, et l'image aurait contenu la réponse. En Espagne et en Flandre, points hauts et points au sol d'une même case ont la même couleur, et deux passages de l'avion aussi :
c'est bien une seule photo, posée à plat.

## Mesure laser et heure de la photo

Celles des troisième et quatrième essais, avec le même code et les mêmes seuils (`scripts/49_laser_us_exam.py`). L'heure de la photo se lit sur l'ombre des mâts, jamais supposée égale à celle du laser. Deux ajouts,
réglés sur la part apprentissage :

- **Mesures instables écartées.** Chaque azimut est refait 8 fois sur des points retirés au sort ; s'il bouge de plus de 4°, le passage est rejeté. Sur 559 passages, il bouge de 0,1° en médiane, et 6 sont rejetés.
- **Heure donnée à l'outil.** L'ombre donne l'heure à quelques minutes près, soit parfois plusieurs degrés de soleil en été. Quand elle tombe à 10 minutes au plus d'un passage de l'avion, c'est l'heure exacte de ce
  passage qui est donnée à l'outil, comme un utilisateur aurait l'heure officielle. La lecture avec l'heure de l'ombre, celle des essais précédents, est publiée aussi.

Ce que vaut cette vérité, sur la part apprentissage : dans 469 cas où les voisines sont d'accord entre elles au même moment, 2 passages sont à l'envers du parc et 28 à plus de 30°, sans qu'on sache si c'est le laser ou
la machine. Et les machines bougent : entre deux passages séparés de 30 minutes au plus, 5° en médiane.

**Ensemble principal** :
- passage laser à 10 minutes au plus de la photo ;
- un seul jour de vol possible : si la machine a été survolée plusieurs jours à la même heure, on ne sait pas de quel jour est la photo, et elle est mise à part ;
- passages d'accord à 10° près, sinon la machine tournait.

## Lecture

Version 1.5.0 avec les **nouvelles marges** ([protocole_marges.md](protocole_marges.md)). Position d'OpenStreetMap, photo à 50 cm par pixel, chaque machine lue seule : ni parc, ni vent.
Deux mesures principales : **avec l'heure** (l'usage conseillé) et **sans l'heure**.

À côté, deux comparaisons annoncées d'avance :

- **Anciennes marges**, sur les mêmes lectures : lesquelles sont les plus proches de 90 % ?
- **Réseaux `models/monde`**, avec et sans l'heure. Le responsable a levé la réserve sur les images à usage non commercial, puisqu'il ne vend rien. S'ils tiennent les critères 1, 2 et 5 et acceptent au moins 3 points de
  couples de plus que les réseaux livrés, avec l'heure, ils lui seront proposés comme choix par défaut. Leurs marges n'ont pas été refaites : elles sont publiées, pas jugées.

## Les critères

Tous pays réunis, sur l'ensemble principal. Un demi-tour compte comme un raté.

| | Demandé |
|---|---|
| 1. Écart médian au laser | 3° au plus, avec et sans l'heure |
| 2. Écarts de plus de 30° parmi les lectures acceptées | 3 % au plus avec l'heure, 4 % sans |
| 3. Écarts sous la nouvelle marge | au moins 87 %, avec et sans l'heure |
| 4. Idem, lectures nettes, puis les autres | au moins 83 % chacune, avec l'heure |
| 5. Lectures acceptées | au moins 75 % des couples, avec l'heure |

**Critères 1, 2 et 5 manqués** : l'outil est moins bon hors des pays déjà vus, et c'est publié en tête. **Critères 3 et 4 manqués** : les nouvelles marges sont fausses hors des photos qui les ont réglées. Elles
seront refaites sur la part apprentissage, et jugées sur une autre part.

## Ce qui sera publié, quel que soit le résultat

- Les mêmes chiffres par source et par taille de rotor, et hors de l'ensemble principal. Incertitude calculée en retirant au hasard des carrés de 2 km. L'accord entre deux passages laser à moins de 10 minutes.
- **Désaccords de plus de 30° regardés à l'œil, à l'aveugle** : l'image est montrée avec les deux directions, sans dire laquelle vient de l'outil. Le compte publié reste celui d'avant ce contrôle ; les erreurs du laser sont
  données à côté.
- Une ligne par couple dans `results/laser_points.csv` et `results/laser_japon.csv`, pour que tout le bilan se refasse sans image.

## Ce qui a été vu avant d'écrire

Des images de 13 machines d'Espagne et des Canaries, 6 de Flandre, 6 du Luxembourg et 3 du Japon, avec la direction du soleil à l'heure du laser, pour vérifier que photo et laser sont du même moment. Certaines sont dans la
part examen. Les azimuts laser et les heures de photo de l'ensemble ont été calculés aussi. Aucune lecture par l'outil.

## Limites connues d'avance

- Photos d'avion ramenées à 50 cm, un peu plus granuleuses qu'une vraie photo : pas du satellite.
- L'Espagne pèse près de neuf couples sur dix de l'ensemble principal.
- Les machines d'un même parc, le même jour, ne sont pas indépendantes. Les cases d'examen touchent parfois des cases d'apprentissage, sans partager de machine.

## Résultat : les cinq critères sont tenus

Lu le 27 décembre 2026, après la publication de ce qui précède (commit `7de46f2`). 716 couples lus, 458 dans l'ensemble principal (458 machines) : 390 en Espagne, 26 aux Canaries, 21 au Japon, 13 en Flandre, 8 au Luxembourg. Entre parenthèses, l'intervalle à 95 %.

| Critère | Demandé | Avec l'heure | Sans l'heure | |
|---|---|---|---|---|
| 1. Écart médian au laser | 3° au plus | **2,5°** (2,1 à 3,0) | **2,7°** (2,3 à 3,2) | tenu |
| 2. Écarts de plus de 30° | 3 % au plus ; 4 % sans l'heure | **0,7 %** (0,0 à 1,7), 3 cas | **2,5 %** (1,1 à 4,0), 10 cas | tenu |
| 3. Écarts sous la nouvelle marge | au moins 87 % | **94 %** (92 à 96) | **93 %** (90 à 95) | tenu |
| 4. Idem, lectures nettes ; les autres | au moins 83 % | 95 % ; 92 % | 94 % ; 92 % | tenu |
| 5. Lectures acceptées | au moins 75 % | **88 %** (85 à 92), 405 | 86 % (81 à 91), 396 | tenu |

**Lectures à l'envers** (plus de 90°) : 0 avec l'heure, 7 sans. Neuf écarts sur dix sont sous 7,5° avec l'heure, 8,3° sans.

**Les gros désaccords, regardés à l'aveugle** (`data/laser_points_jugements.csv`) :

- avec l'heure, 3 cas : la photo donne raison à l'outil les trois fois, c'est le laser qui se trompe ;
- sans l'heure, 10 cas : l'outil a raison 5 fois, le laser 4 fois, et une photo ne permet pas de trancher (deux prises de vue s'y rejoignent). Les quatre vraies erreurs de l'outil disparaissent avec l'heure : il
  demande alors une vérification.

Le tableau garde les chiffres d'avant ce contrôle, fait par une IA (Claude). Il n'a porté que sur les désaccords : une erreur commune au laser et à l'outil ne se verrait pas.

### Anciennes ou nouvelles marges

| Écarts sous la marge à 90 % | Anciennes marges | Nouvelles marges |
|---|---|---|
| avec l'heure, toutes les lectures | 93 % | 94 % |
| avec l'heure, nettes ; les autres | 93 % ; 92 % | 95 % ; 92 % |
| sans l'heure, toutes les lectures | **87 %** (84 à 90) | 93 % |
| sans l'heure, nettes ; les autres | 85 % ; 92 % | 94 % ; 92 % |

Avec l'heure, les anciennes marges suffisaient, et sont même un peu plus près de 90 %. Sans l'heure, elles étaient trop étroites pour les lectures nettes. Les nouvelles tiennent partout, en étant un peu plus larges
que nécessaire : 10,1° en moyenne au lieu de 8,8°. Le doute laissé par l'[examen des marges](protocole_marges.md) sur les lectures moins nettes (86 %, sur 41 photos) n'est pas confirmé ici : 92 %, sur 142 lectures.

### Autres réseaux, autre heure

| Ensemble principal, 458 couples | Acceptées | Écart médian | Plus de 30° | À l'envers |
|---|---|---|---|---|
| réseaux livrés, heure exacte du vol | 405 | 2,5° | 3 | 0 |
| réseaux livrés, heure tirée de l'ombre | 400 | 2,4° | 3 | 0 |
| réseaux livrés, sans l'heure | 396 | 2,7° | 10 | 7 |
| `models/monde`, heure exacte | 406 | 2,8° | 4 | 0 |
| `models/monde`, sans l'heure | 377 | 2,5° | 9 | 5 |
| réseaux de la 1.4.0, heure exacte (ajouté après coup) | 395 | 2,7° | 3 | 0 |

- **`models/monde` n'est pas proposé comme choix par défaut** : il devait accepter au moins 3 points de plus avec l'heure, il en accepte 0,2 de plus.
- **Une heure juste à quelques minutes près suffit** : celle de l'ombre donne le même résultat que celle du vol.
- **La 1.5.0 fait un peu mieux que la 1.4.0, sans plus** : 10 machines acceptées de plus sur 458, à la limite de ce que le hasard donne. Pour les pales de moins de 18 m, 41 au lieu de 39 sur 48. Le grand gain vu en Californie (169 machines au lieu de 53) ne se retrouve donc pas : la 1.4.0 lisait déjà bien ces petites machines-là.

### Par source et par taille

| | Couples | Acceptées | Écart médian | Plus de 30° | Sous la marge | Sans l'heure : acceptées | médian | plus de 30° |
|---|---|---|---|---|---|---|---|---|
| Espagne | 390 | 360 | 2,5° | 2 | 95 % | 344 | 2,7° | 8 |
| Canaries | 26 | 17 | 2,8° | 0 | 100 % | 18 | 3,9° | 1 |
| Japon | 21 | 13 | 3,6° | 0 | 77 % | 20 | 4,2° | 0 |
| Flandre | 13 | 11 | 2,9° | 1 | 82 % | 9 | 1,8° | 1 |
| Luxembourg | 8 | 4 | 1,9° | 0 | 75 % | 5 | 2,6° | 0 |
| pales de moins de 15 m | 24 | 17 | 2,0° | 0 | 100 % | 17 | 4,4° | 1 |
| 15 à 30 m | 207 | 191 | 2,5° | 0 | 96 % | 176 | 2,7° | 4 |
| 30 m et plus | 227 | 197 | 2,8° | 3 | 92 % | 203 | 2,5° | 5 |

Hors de l'Espagne, les nombres sont trop petits pour comparer les pays entre eux. **Les petites machines et les versants restent difficiles** : aux Canaries, au Japon et au Luxembourg, un tiers à la moitié des machines partent
« à vérifier ».

### Le reste

- **Ce que l'outil avait déjà vu.** Aucune photo aérienne de ces pays, mais au plus 135 machines d'Espagne, de Belgique et du Japon sur les images satellite Satellogic à 1 m qui ont servi à l'apprentissage. Aucune n'est dans l'essai : la plus
  proche est à 15 km. Neuf machines de l'essai figuraient sur d'autres photos dans les examens mondiaux précédents : huit au Japon, une en Flandre. Celle de Flandre était dans la moitié qui a réglé les marges ; sa lecture est refusée
  ici, elle ne compte donc pas dans le contrôle des marges.
- **Hors de l'ensemble principal**, 258 couples dont la photo et le laser ne sont pas du même moment : 213 lectures acceptées avec l'heure, 3,1° en médiane, 27 à plus de 30°. Les machines ont pu
  tourner entre-temps : ces cas ne se jugent pas.
- **Les refus sont utiles** : sur les 53 lectures refusées avec l'heure dans l'ensemble principal, 14 étaient fausses de plus de 30°, contre 3 sur les 405 acceptées. Mais 30 étaient justes à 10° près : c'est la marge de
  progrès.
- **Le laser contre lui-même** : deux passages à moins de 10 minutes diffèrent de 3° en médiane, et de plus de 10° dans 14 cas sur 46. L'outil n'est donc pas plus loin du laser que le laser ne l'est de
  lui-même : une bonne part des 2,5° vient des machines qui bougent et de la mesure.
- **Écart au protocole** : la comparaison avec les réseaux de la 1.4.0 a été ajoutée après avoir vu les résultats. Elle ne sert à aucun critère.

Chiffres : `results/laser_points_bilan.json`, une ligne par couple dans `results/laser_points.csv` et `results/laser_japon.csv`. `tests/test_published.py` les recalcule. Pour tout refaire :

```bash
python scripts/59_laser_points.py bilan
```

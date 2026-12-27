# Solutions aux points 1 et 2 : protocole

Écrit et publié le 27 décembre 2026, avant de lire les parcs ci-dessous. Étude de faisabilité : l'outil livré ne change pas.

## L'idée à vérifier

[`blocages.md`](blocages.md) dit qu'il faut des dizaines de dates par machine pour trouver un défaut d'alignement, et que les images fines gratuites n'en donnent que 1 à 4.

**Des satellites moins fins repassent bien plus souvent, et gratuitement** : Sentinel-2 (10 m, monde entier), VENµS (5 m, 39 zones, 2017 à 2024), CBERS-4A (2 m, surtout l'Amérique du Sud). Une seule de leurs images dit
peu de chose. Des dizaines, sur la même machine, peuvent suffire.

- **Sentinel-2 et VENµS** : l'outil livré ne lit pas ces images. Un autre lecteur calcule l'ombre que ferait la machine pour chaque orientation, et garde celle qui explique le mieux l'image, une fois le fond du terrain retiré.
- **CBERS-4A** : l'outil livré (1.5.1), sans rien changer d'autre que sa limite de finesse, portée de 1,6 à 2,5 m.

On compare ensuite chaque machine à son propre parc, sur toutes les dates : c'est son **écart persistant**.

## Déjà regardé, donc hors jugement

| Parc | Satellite | Rôle |
|---|---|---|
| Klim (Danemark) | Sentinel-2 | réglage |
| Oklahoma (site ARM), 22 machines | VENµS, puis Sentinel-2 | réglage de VENµS |
| La Haute Borne (France), contre les capteurs de nacelle | Sentinel-2 | **échec** : pas mieux que le hasard |
| Penmanshiel (Écosse) | Sentinel-2 | **échec** : direction du parc souvent fausse |
| Un parc du désert d'Atacama (−68,96 ; −22,89), 11 machines | CBERS-4A, Sentinel-2 | mise au point de la chaîne |

Ces échecs seront publiés avec le reste.

## Essai 1 : sept parcs VENµS jamais lus

Règle : au moins 8 machines dans un carré de 4 km et au moins 40 dates à 2 % de nuages au plus. Sept zones y répondent, hors Oklahoma : ES-IC3XG (Portugal), DUOLUN3 et ANJI (Chine), OSTERILD (Danemark), FR-LQ1 et FR-LUS (France), ANANTAP (Inde).
Les 20 premières machines du carré le plus peuplé, d'ouest en est.

Réglages figés : ceux d'Oklahoma. Hauteur, rayon et position du mât sont retrouvés par l'image, sans intervention.

Critères :

1. Axe du parc à 20° ou moins du vent d'ERA5 en médiane (vent d'au moins 5 m/s), et bon sens au moins 8 fois sur 10, dans au moins 5 parcs sur 7.
2. Écart persistant retrouvé à 3° près en médiane des parcs, entre les dates paires et les dates impaires.

## Essai 2 : les mêmes parcs, vus par Sentinel-2

Autres images, autres dates, réglages de Klim. Hauteur, rayon et position viennent de l'essai 1.

3. Les écarts persistants des deux satellites concordent : corrélation positive, avec moins d'une chance sur 100 d'être due au hasard (permutations à l'intérieur de chaque parc).

## Essai 3 : douze parcs CBERS-4A

Règle : au moins 8 machines dans une case de 4 km et 20 jours de prise ; un seul parc par degré carré. Douze cases y répondent (longitude, latitude) :
−38,38 −3,87 ; −50,79 −30,27 ; −68,59 −22,10 ; −69,09 −22,50 ; −37,90 −4,35 ; −38,08 −4,19 ; −69,89 −24,95 ; −69,85 −25,09 ; −42,59 −11,43 ; −57,56 −34,34 ; −42,53 −10,99 ; −51,71 −26,60.
Positions tirées de Global Renewables Watch : certaines cases peuvent ne contenir aucune éolienne. L'outil doit alors les refuser.

4. Sur les parcs qui ont au moins 10 dates lisibles, 8 lectures acceptées sur 10 à moins de 20° de la direction du parc.
5. Écart persistant retrouvé à 3° près en médiane des parcs, entre dates paires et impaires.

## Essai 4 : des défauts cachés dans de vraies images

Aucun défaut connu n'existe sur nos images. On en fabrique : l'ombre d'une éolienne simulée est ajoutée dans de vraies images, là où il n'y a pas de machine, avec une orientation qui suit le parc, un écart naturel de 9° d'une date à l'autre et un défaut connu
de 0, 5, 10 ou 15°. Le simulateur du dépôt fait l'ombre ; le lecteur ne le connaît pas.

6. Un défaut de 10° est retrouvé au moins 8 fois sur 10, avec 5 % de fausses alertes au plus, en utilisant toutes les dates disponibles.

## Essai 5 : prouver la précision sans capteur ni laser

Trois mesures de la même machine au même instant : son rotor vu directement, son ombre, et la direction de ses voisines. Si leurs erreurs sont indépendantes, comparer les trois deux à deux donne l'erreur de chacune, sans connaître la vérité
(« triple comparaison »).

On vérifie d'abord la méthode là où la vérité est connue : les photos du cinquième essai laser, déjà jugées.

7. L'erreur annoncée par la triple comparaison est à 1° près celle que mesure le laser, pour le rotor et pour l'ombre.

Si ce critère tient, la méthode est appliquée aux 1 179 vues satellite fines de `data/satellite_vues.csv`. Sinon, elle ne prouve rien et on le dit.

## Essai 6 : se passer d'un exploitant

Ajouté le 27 décembre 2026 au soir, après les résultats des essais 1 à 5. **Le responsable ne peut compter sur aucun exploitant** : il faut séparer soi-même un défaut d'alignement de ce qui lui ressemble.
Déjà connus : les écarts des machines, et ceux des deux suspectes par vent d'est et par vent d'ouest. **Pas encore regardés : le relief, les sillages, l'évolution dans le temps.**

Données : les lectures de l'essai 3, et le relief gratuit Copernicus à 30 m.

- **Relief.** Un calcul classique (écoulement linéaire sur un relief doux, à hauteur de moyeu) donne de combien le terrain dévie le vent à chaque machine, pour chaque direction. On en tire l'écart persistant que le relief seul produirait.
- **Sillage.** Une machine est « dans un sillage » à une date si une autre se trouve en amont, à moins de 1 500 m et à 20° près.
- **Changement.** Pour chaque machine, on cherche la date qui sépare le mieux un avant et un après, avec au moins 4 dates de chaque côté. Le relief ne bouge pas : un saut ne peut venir que du réglage de la machine.

8. L'écart calculé d'après le relief et l'écart lu vont ensemble : corrélation positive sur les machines à 10 dates, avec moins d'une chance sur 100 d'être due au hasard (permutations à l'intérieur de chaque parc).
9. Pour chaque machine suspecte, le relief explique moins du quart de l'écart, et l'écart reste d'au moins 10° aux dates sans sillage.
10. Au moins une machine change d'écart de 10° ou plus, avec 5 % de fausses découvertes au plus sur toutes les machines testées. Le changement se voit au rotor et à l'ombre lus séparément (7° au moins, même sens), et pas chez ses deux plus proches voisines.

Seul le critère 10 prouverait un défaut sans l'aide de personne. S'il est manqué, on mesure quel saut la méthode aurait vu, en ajoutant des sauts de 10, 15 et 20°.

## Essai 7 : tous les autres parcs vus au moins 20 jours

La règle de l'essai 3, sans la limite d'un parc par degré carré : toutes les cases de 4 km avec au moins 8 machines et 20 jours de prise, d'après le contour exact de chaque scène. Les machines déjà lues sont retirées.
Même lecture, mêmes règles. Les critères 8 et 10 sont jugés une seconde fois, sur ces seules machines.

**Recherche du changement, figée sur l'essai 6 avant d'avoir regardé l'essai 7** (27 décembre 2026, 20 h 33 UTC) : test de Pettitt, sur les rangs des écarts divisés par la dispersion du parc ce jour-là. Un jour sans vent, où chaque machine regarde ailleurs, compte donc moins.
Choisi parmi huit variantes, sur des sauts ajoutés aux 157 machines de l'essai 6 : c'est elle qui en voit le plus.

## Ce que ces essais ne prouveront pas

- Qu'un écart persistant est un défaut : le relief et le sillage des voisines dévient aussi le vent.
- La justesse absolue : si tout un parc est décalé du même angle, le comparer à lui-même ne le montre pas.

# Résultats

Mesurés le 27 décembre 2026, après l'envoi du protocole. **Trois critères tenus sur sept, dont un sans valeur.** Ce qu'on en tire : [`solutions.md`](solutions.md).

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 1. VENµS : direction du parc | 5 parcs sur 7 | 1 sur 7 | **manqué** |
| 2. VENµS : écart persistant répété | 3° | 1,3° | tenu, mais **ne prouve rien** : des points sans éolienne se répètent aussi |
| 3. VENµS et Sentinel-2 concordent | hasard sous 1 % | corrélation 0,09 sur 127 machines ; hasard 31 % | **manqué** |
| 4. CBERS-4A : lectures à moins de 20° du parc | 8 sur 10 | 81 % de 2 745 lectures, 9 parcs | tenu, de justesse |
| 5. CBERS-4A : écart persistant répété | 3° | 3,4°, 8 parcs | **manqué** |
| 6. Défaut caché de 10° | 8 sur 10, 5 % de fausses alertes | 8 sur 8, avec un seuil qui ne signale aucune des 16 machines sans défaut | tenu, sur un seul site |
| 7. Triple comparaison, face au laser | 1° | rotor 4,3° au lieu de 3,0° ; ombre 5,9° au lieu de 7,2° | **manqué** : méthode abandonnée |

Fichiers : `results/grossier_*.csv` et `grossier_bilan.json` (`scripts/64_coarse_shadow.py`), `results/cbers_*` (`scripts/63_cbers.py`), `results/triple_lectures.csv` et `moment_bilan.json` (`scripts/62_same_moment.py`).

## Essais 1 et 2 : VENµS et Sentinel-2

Écart entre la direction du parc et le vent d'ERA5, les jours à 5 m/s ou plus. Au hasard : 45° et un bon sens sur deux.

| Parc | VENµS : dates ventées, axe, bon sens | Sentinel-2 : dates ventées, axe, bon sens |
|---|---|---|
| Oklahoma (réglage) | 69 ; 7° ; 94 % | 167 ; 8° ; 87 % |
| **FR-LQ1** (France) | 18 ; **12° ; 83 %** | 20 ; 44° ; 85 % |
| ANANTAP (Inde) | 7 ; 21° ; 71 % | 6 ; **14° ; 83 %** |
| FR-LUS (France) | 30 ; 24° ; 77 % | 34 ; 41° ; 74 % |
| DUOLUN3 (Chine) | 56 ; 31° ; 61 % | 23 ; 21° ; 74 % |
| ES-IC3XG (Portugal) | 6 ; 45° ; 100 % | 8 ; 50° ; 75 % |
| OSTERILD (Danemark) | 31 ; 46° ; 61 % | 30 ; 49° ; 43 % |
| ANJI (Chine) | 7 ; 74° ; 86 % | 7 ; 34° ; 57 % |

En Oklahoma, les écarts persistants des deux satellites concordent (corrélation 0,57 sur 22 machines, 3 chances sur 1 000 d'être due au hasard). Pas ailleurs.

**Contrôles ajoutés après coup, en Oklahoma** : le lecteur se sert du vent d'ERA5 pour nettoyer les autres dates. Suffit-il à fabriquer la réponse ? Non, mais ces contrôles montrent autre chose.

| Axe au vent ; bon sens | Sentinel-2, avec le vent | sans le vent | VENµS, avec le vent | sans le vent |
|---|---|---|---|---|
| Vraies machines | 12° ; 84 % | 15° ; 75 % | 16° ; 83 % | 14° ; 70 % |
| Points sans éolienne | 45° ; 58 % | 73° ; 44 % | 58° ; 63 % | 62° ; 40 % |

Douze endroits et 55 dates ventées pour Sentinel-2, onze et 30 pour VENµS. Sans machine, la réponse est fausse, mais **les points vides sont d'accord entre eux, et leurs écarts se répètent à 1 à 3° près**. L'accord d'un parc avec lui-même, et la répétition des écarts, ne prouvent donc rien pour ce lecteur. D'où le critère 2 écarté.

## Essai 3 : CBERS-4A

| Parc | Machines | Dates | Lectures acceptées | Dates lisibles | À moins de 20° | À l'envers | Écart répété à |
|---|---|---|---|---|---|---|---|
| c00, Ceará | 20 | 28 | 48 sur 560 | 5 | | | |
| c01, Rio Grande do Sul | 15 | 21 | 285 sur 315 | 21 | 84 % | 6,0 % | 2,2° |
| c02, Chili | 15 | 53 | 202 sur 795 | 21 | 76 % | 3,5 % | 3,8° |
| c03, Chili | 19 | 59 | 832 sur 1 121 | 49 | 80 % | 8,3 % | 1,7° |
| c04, Ceará | 18 | 23 | 277 sur 414 | 21 | 90 % | 0,4 % | 3,1° |
| c05, Ceará | 32 | 24 | 107 sur 768 | 12 | 93 % | 2,2 % | aucune machine à 10 dates |
| c06, Chili | 30 | 14 | 410 sur 420 | 14 | 78 % | 4,9 % | 3,6° |
| c07, Chili | 18 | 13 | 218 sur 234 | 13 | 57 % | 7,3 % | 9,2° |
| c08, Bahia | 18 | 15 | 248 sur 270 | 15 | 89 % | 0,8 % | 1,9° |
| c09, Uruguay ou Argentine | 19 | 7 | 121 sur 133 | 7 | | | |
| c10, Bahia | 18 | 16 | 212 sur 288 | 16 | 92 % | 0,5 % | 3,9° |
| c11, sud du Brésil | 23 | 7 | 89 sur 161 | 7 | | | |

« À l'envers » : à plus de 90° du parc. Une partie est vraie : une machine arrêtée regarde ailleurs. « Écart répété à » : incertitude de l'écart persistant, soit la moitié de l'écart-type entre les deux moitiés des dates.

## Essai 4 : défauts cachés

Quarante éoliennes simulées dans de vraies images Sentinel-2 d'Oklahoma, dont seize sans défaut. Seuil : le plus grand écart parmi ces seize.

| Dates | Seuil | 5° vus | 10° vus | 15° vus |
|---|---|---|---|---|
| 20 | 4,1° | 62 % | 88 % | 100 % |
| 40 | 3,7° | 75 % | 100 % | 100 % |
| 141 | 2,3° | 100 % | 100 % | 100 % |

Trop beau pour être généralisé : un seul site, plat et uniforme, le seul où ce lecteur marche ; des ombres simulées ; aucun effet de relief ni de sillage. Le défaut est sous-estimé d'un cinquième.

## Écarts au protocole

- **Le choix des douze parcs CBERS reposait sur un compte inexact.** Des jours étaient comptés deux fois là où deux cases de l'archive se recouvrent, et le contour d'une case était pris sur une seule scène. Avec le bon compte, six seulement des douze parcs ont 20 jours de prise (c00 à c05). Les douze avaient été fixés avant toute lecture : ils sont tous jugés.
- **Les lectures CBERS ont été faites deux fois** : d'abord par une chaîne d'étude, puis par le script du dépôt, avec le contour exact de chaque scène et quelques dates de plus. Sur les vues communes, elles diffèrent de 0,3° en médiane. Les chiffres publiés sont ceux de la seconde fois. La première donnait 81 % au critère 4 et 3,4° au critère 5.
- **c00 n'était pas vraiment neuf** : la recherche du décalage entre image et carte a été mise au point dessus. Il échoue, et n'entre pas dans les critères 4 et 5.
- **Positions des éoliennes** : elles viennent d'OpenStreetMap, par Overture Maps, et non de Global Renewables Watch comme écrit plus haut.
- **« Date lisible » n'était pas définie.** Pris ici : au moins 4 machines acceptées ce jour-là.
- **Le protocole ne disait pas que le vent sert au nettoyage du fond**, d'où les points sans éolienne.
- **Critère 6** : une date sur deux seulement (141 sur 282), pour le temps de calcul.
- **« 39 zones » VENµS** : l'archive en compte 236, dont 68 avec des éoliennes et 41 avec au moins huit.
- **Lignes VENµS des fichiers publiés** : elles viennent de la chaîne d'étude. Le script publié, relancé sur un parc (FR-LUS), redonne les mêmes directions. Tout le reste vient des scripts du dépôt.
- Le lecteur de VENµS se trompe parfois de position : sur 3 parcs, certaines machines sont déplacées de plus de 20 m, à la limite de la recherche. Une partie des échecs vient peut-être de là. Pas creusé.

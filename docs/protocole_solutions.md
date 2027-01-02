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

**Recherche du changement, figée sur l'essai 6 avant d'avoir regardé l'essai 7** (27 décembre 2026, 20 h 32 UTC) : test de Pettitt, sur les rangs des écarts divisés par la dispersion du parc ce jour-là. Un jour sans vent, où chaque machine regarde ailleurs, compte donc moins.
Choisi parmi huit variantes, sur des sauts ajoutés aux 157 machines de l'essai 6 : c'est elle qui en voit le plus.

## Essai 8 : les photos d'avion refaites chaque année

Ajouté le 27 décembre 2026 à 21 h 25 UTC, quand le responsable a ouvert les sites d'images à la machine de calcul. **Écrit avant de lire ces parcs.** Déjà regardés pour mettre au point le téléchargement, donc hors jugement : 4 cases de 4 km, au Flevoland et à Gand (`TRIAL` dans `scripts/67_yearly_photos.py`).

**Pourquoi là.** Aux Pays-Bas et en Flandre, le terrain est plat : le relief ne peut pas expliquer un écart. Et les photos, à 25 cm ou mieux, laissent voir l'orientation à l'œil.

- **Photos** : Pays-Bas, 15 séries de 2016 à 2026 (neuf à 25 cm, six à 8 cm) ; Flandre, une série chaque hiver de 2012 à 2026. Toutes sont demandées à 25 cm.
- **Parcs** : cases de 4 km (grille néerlandaise) avec au moins 8 machines dans OpenStreetMap, dont au moins 8 que l'outil voit déjà sur la photo de 2017 (Pays-Bas) ou de 2016 (Flandre). Tous sont lus. Une case compte pour un parc : deux cases voisines ne sont pas réunies, car elles peuvent venir de deux vols (précisé à 21 h 51 UTC, avant de regarder les lectures).
- **Lecture** : l'outil livré, réglages d'origine. L'heure des photos n'est pas publiée : l'ombre n'est donc pas lue.
- **Défaut de ces photos** : ce sont des mosaïques. Deux machines d'un même parc peuvent avoir été photographiées à des minutes, voire des jours d'écart. Seule protection : la règle de la commande, qui écarte les dates où le parc n'est pas d'accord avec lui-même.

11. Sur les parcs qui ont au moins 10 dates lisibles : 8 lectures acceptées sur 10 à moins de 20° de la direction du parc, et écart persistant retrouvé à 3° près en médiane des parcs, entre dates paires et impaires. Ce sont les critères 4 et 5.
12. `eolien offsets`, une fois le virage du vent retiré (règle de `scripts/65_without_operator.py`, inchangée), ne signale pas plus de machines que la commande livrée, et perd au plus 5 points sur les défauts ajoutés de 10° et de 15°, pour les machines à 10 dates ou plus.
    Le second garde-fou, l'accord du rotor et de l'ombre, ne peut pas être rejugé ici.
13. Au moins une machine porte un **défaut établi**, c'est-à-dire qui remplit tout ceci :
    - signalée par la commande, virage du vent retiré, avec au moins 10 dates utiles et 10° d'écart ;
    - 10° d'écart aussi avec chacune de ses deux plus proches voisines, et du même côté sur 85 % des dates ;
    - encore 10° aux dates où aucune machine n'est en amont (à moins de 1 500 m et à 20° près), sur 3 dates au moins ;
    - du même côté, avec 7° ou plus, par vent d'est comme par vent d'ouest, avec 3 dates au moins de chaque côté ;
    - l'écart se voit à l'œil : mesuré sur les photos sans savoir quelle machine est la suspecte, il vaut au moins 7°, du même côté.
14. Au moins une machine **change** d'écart de 10° ou plus à une date, avec 5 % de fausses découvertes au plus parmi toutes les machines testées. Ses deux plus proches voisines ne changent pas (moins de 7°), et le changement tient sans les dates à machine en amont.
    Le test de Pettitt ne peut rien voir avec 15 dates. Un autre test a été réglé sur les parcs CBERS déjà lus, puis figé ici **avant de regarder ces lectures** (27 décembre 2026, 21 h 32 UTC) :
    - les écarts sont ceux que garde `eolien offsets`, divisés par la dispersion du parc ce jour-là (4° au moins), et ramenés à 4 dispersions au plus de la médiane de la machine ;
    - meilleur partage en un avant et un après, 4 dates au moins de chaque côté, test de Student dont la dispersion est tirée vers celle du parc (poids de 16 dates) ;
    - le hasard est imité en tirant 400 000 suites parmi les écarts de toutes les machines, chacun compté depuis la médiane de la sienne.

    Choisi parmi sept variantes. Sur les 281 machines CBERS à 10 dates, ramenées à 15 dates au plus, il voit 3 % des sauts ajoutés de 10°, 16 % de ceux de 15° et 40 % de ceux de 20°, chaque machine étant jugée au seuil de 5 % divisé par 281.
    Il est un peu optimiste : 2,1 % des machines y passent sous une probabilité de 1 %.
15. **Un second appareil confirme.** Ajouté à 21 h 45 UTC, avant de lire un seul point laser de ces parcs et avant de regarder les lectures des photos. Le relevé laser des Pays-Bas, AHN4 (2020 à 2022), donne la direction du rotor d'environ une machine sur trois, sans photo et sans l'outil.
    Écart au laser : direction de la machine moins la médiane des autres machines de sa case vues à moins de 15 minutes. Il en faut au moins quatre, dont 80 % à moins de 20° de cette médiane ; un écart de plus de 45° est écarté. C'est la règle de `eolien offsets`.
    - Sur les machines qui ont au moins 10 dates utiles en photo, l'écart au laser suit l'écart durable que donne `eolien offsets` : pente positive, intervalle à 95 % (parcs tirés au sort) entièrement au-dessus de 0, sur 100 machines au moins.
    - Chaque machine qui remplit les conditions du critère 13 est décalée du même côté au laser, de 7° ou plus. Si le laser ne la voit pas, c'est écrit.
16. **Comparer aux voisines retrouve mieux les défauts.** Ajouté à 22 h 02 UTC, avant de regarder les lectures. Sur les parcs CBERS déjà lus, deux machines à moins de 350 m partagent, le même jour, 39 % de la variance de leur écart au parc : c'est le vent du moment, pas leur réglage.
    Règle essayée (`scripts/70_neighbours.py`) : l'écart de chaque machine est prédit d'après celui des autres machines lues ce jour-là, les plus proches comptant le plus, puis ce qui est prédit est retiré. Les réglages viennent de ces parcs et sont figés ici.
    Les méthodes sont comparées à nombre égal d'alertes : le seuil de chacune signale 5 % des machines sans défaut ajouté. Sur les 281 machines CBERS à 10 dates, un défaut ajouté de 10° est vu dans 59 % des cas par la commande livrée, 70 % avec le virage du vent retiré, 79 % contre les voisines ; un défaut de 15°, dans 88, 95 et 97 % des cas.
    - Demandé sur les photos annuelles, machines à 10 dates utiles ou plus : au moins 5 points de mieux que la commande livrée pour un défaut de 10°, avec un intervalle à 95 % (parcs tirés au sort) au-dessus de 0, et rien de perdu à 15°.

**Contrôle sans critère, ajouté à 21 h 58 UTC, avant de regarder les lectures : la machine, ou le vent local ?** Un vent qui change d'un endroit à l'autre du parc donne aussi un écart durable, que le laser verrait aussi. Mais il toucherait de la même façon deux voisines, alors qu'un défaut n'en touche qu'une.
Chaque machine est donc comparée à sa plus proche voisine : l'écart durable de l'une aux dates paires contre celui de l'autre aux dates impaires, puis l'écart durable de l'une contre l'écart au laser de l'autre. Près de zéro, l'écart est propre à la machine. Essayé sur des données fabriquées : 9 % en commun quand l'écart est propre à la machine, 87 % quand il vient du vent.

## Essai 9 : une machine seule dans son image

Écrit à 22 h 25 UTC, avant toute mesure. Ni le point 1 ni le point 2 : une erreur franche trouvée par l'autre session le 27 décembre, sur une photo de l'IGN (`0.576241, 49.80217`). La machine est seule dans l'image, bien visible, et l'outil livré lit à sa place un croisement de traces de tracteur, à 84 m, avec une confiance de 0,85.

**Cause trouvée.** Sans angle de visée, l'outil cherche de quel côté penchent les mâts. À trois machines ou plus, le parc vote. À une ou deux, l'outil prend le moyeu le plus vraisemblable jusqu'à 112 m du pied : 0,88 pour les traces, 0,68 pour la vraie machine. Dire que la photo est prise à la verticale (`--off-nadir 0 --view-azimuth 0`) suffit à lire la bonne.

**Mesure** (`scripts/71_single_machine.py`) : des machines lues avec leur parc, d'accord avec lui, sont relues seules. Une lecture acceptée est « fausse » si elle s'écarte de plus de 30° de la première. Ce n'est pas une vérité, seulement une machine contre elle-même.
- Photos d'avion de l'essai 8, sans l'heure : une photo tirée au sort par machine, 1 200 machines au plus.
- Satellite fin, visée oblique, avec l'heure : les 79 images Maxar de `data/satellite_vues.csv` où au moins quatre machines sont connues.

**Correction essayée**, hors de l'outil livré : à une ou deux machines, regarder d'abord autour du pied ; s'y tenir si un moyeu y est net (vraisemblance de 0,5 et 0,3 de plus que le suivant), sinon chercher plus loin comme avant. Seuils pris d'emblée, essayés sur la seule photo de l'IGN.

17. **Corriger sans nuire.** Sur les photos d'avion, la correction divise au moins par deux le nombre de lectures fausses, sans perdre plus de 2 points de lectures acceptées. Sur satellite, où le moyeu est vraiment loin du pied, elle n'ajoute pas plus de 1 point de lectures fausses.
18. **Le conseil suffit.** Sur les photos d'avion, dire à l'outil livré que la photo est prise à la verticale divise aussi par deux le nombre de lectures fausses.

**Troisième mesure, ajoutée à 23 h 01 UTC**, après les deux premières et avant celle-ci. Les deux premières n'ont donné aucune lecture fausse (0 sur 1 177 photos d'avion, 0 sur 234 images satellite), mais ces machines avaient été choisies parce que leur parc était bien lu. C'est peut-être trop facile. Donc, sans ce tri :
- 1 000 machines tirées au sort dans `data/ign_turbines.csv`, chacune donnée seule, sur la photo actuelle de l'IGN, sans heure. Celles qui sont hors de France n'ont pas de photo ;
- pas de lecture de référence : une lecture acceptée est fausse si l'œil voit que la machine n'est pas là où l'outil la met, ou regarde à plus de 30° de là ;
- regardées à l'œil : toutes celles où les trois façons de lire ne s'accordent pas (accepté ou non, 30°, ou 30 m), et 60 autres tirées au sort ;
- les critères 17 et 18 sont rejugés là-dessus, s'il y a au moins quatre lectures fausses.

## Essai 10 : la machine suspecte d'Allemagne, sur d'autres photos

Écrit à 22 h 53 UTC, avant d'ouvrir une seule de ces images. L'essai 8 n'a prouvé aucun défaut, mais une machine s'y détache : la n° 9 de la case 054_081 (50,93105 ; 6,27254), en Allemagne, juste après la frontière. Neuf photos de 2016 à 2025, et neuf fois elle est tournée de 10 à 50° dans le même sens par rapport à ses cinq plus proches voisines. Parmi 1 438 machines vues au moins sept fois, c'est la seule dans ce cas. Elle n'avait pas assez de dates pour le critère 13, et elle a été choisie après coup : il faut donc d'autres images.

- **Images** : photos aériennes actuelles et anciennes de Rhénanie-du-Nord-Westphalie, gratuites, prises par un autre service. Toutes les séries où la machine est debout. Une photo déjà vue dans l'essai 8 est écartée.
- **Lecture** : l'outil livré, réglages d'origine, sur toutes les machines du parc.
- **Mesure** : direction de la machine moins la médiane de ses cinq plus proches voisines acceptées sur la même photo. La date compte si au moins quatre des cinq sont à moins de 25° de cette médiane, et si l'écart ne dépasse pas 90°. Un écart est plafonné à 45°.

19. **Le défaut se retrouve sur des images neuves.** Au moins trois dates ; une seule au plus du côté opposé ; écart moyen d'au moins 1,65 × 12° / √n, soit moins de 5 % de risque d'être un hasard (12° : ce qu'une machine ordinaire change d'une date à l'autre). À trois dates, il faut donc 11,4° ; à cinq, 8,9°.
    - Contrôle à l'œil, à l'aveugle, sur ces images : la machine et ses deux plus proches voisines, vignettes tournées d'un angle tiré au sort. Même sens, et 7° ou plus en médiane.

Sans critère : la machine n° 20 du même parc (50,92631 ; 6,28133), +15° dans l'essai 8, et le relevé laser du même service, s'il les voit.

## Essai 11 : deux images Pléiades à 0,5 m face aux capteurs

Écrit à 23 h 11 UTC, avant d'ouvrir la moindre mesure des capteurs pour ces deux dates. Pour le point 2, il manquait une mesure au sol au moment d'une image satellite fine et gratuite. L'IGN publie deux images Pléiades (0,5 m) du parc de La Haute Borne, en 2013 et en 2014, et les capteurs de ce parc sont publics de 2013 à janvier 2018. Ces images avaient été laissées de côté, faute de jour connu ([`protocole_haute_borne.md`](protocole_haute_borne.md)).

- **Images** : flux `ORTHOIMAGERY.ORTHO-SAT.PLEIADES.2013` et `.2014`. Trois des quatre machines y sont : R80790, R80721 et R80736. Les réseaux de l'outil n'ont jamais appris sur cette zone (`KEEP_OUT` dans `scripts/27_fetch_ign.py`).
- **Lecture** : l'outil livré, réglages d'origine. La position du soleil lui est donnée, mesurée sur l'ombre des mâts (80 m) : azimut 153,1° et hauteur 63,3° en 2013 ; 157,3° et 63,4° en 2014. Les lectures sont donc figées sans connaître la date, et publiées avant l'ouverture des capteurs.
- **Jour et heure** : le soleil les place entre début juin et début juillet, vers 10 h 47 (2013) et 10 h 54 UTC (2014), à quelques minutes près. Le jour exact est cherché dans les catalogues publics de prises de vue, sans regarder les capteurs. À défaut, l'orbite du satellite et l'angle de visée donnent des jours possibles.
- **Vérité** : direction de la nacelle, interpolée entre les deux enregistrements de 10 minutes qui encadrent la prise, recalée au nord par les sillages (`scripts/33_north_by_wakes.py`), sur une période de calage stable qui contient le jour. Celle de 2014 est déjà publiée ; celle de 2013 est à calculer de la même façon, sans regarder l'image.

20. **L'outil lit juste à 0,5 m.** Au moins cinq lectures acceptées sur six, écart médian de 5° au plus, aucune à plus de 15°. Une machine qui a tourné de plus de 15° entre les deux enregistrements est signalée, pas retirée.
    Si le catalogue ne donne pas un jour unique, le critère n'est jugé que si un seul des jours possibles convient, et si un jour pris au hasard ferait aussi bien dans moins de 5 % des cas, nombre de jours possibles compris.

**Jour trouvé, écrit avant d'ouvrir les capteurs.** Le catalogue public [DINAMIS](https://catalogue-dinamis.data-terra.org/) donne l'heure et l'angle de visée de chaque prise Pléiades (`results/pleiades_haute_borne_prises.csv`). L'angle dit où doit tomber le haut du mât, à 80 m de haut ; on le compare à celui que l'outil mesure sur l'image.
- 2013 : prise du **9 juillet à 10 h 47 min 02 s UTC**, à 1,4 m près. Les autres jours de 2013 sont à 13 m au moins.
- 2014 : prise du **24 juin à 10 h 55 min 30 s UTC**, à 2,4 m près. C'est le seul jour de 2014 au catalogue ; l'autre prise du même jour, 13 secondes plus tôt, est à 12 m.

**Précisions ajoutées à 23 h 18 UTC, toujours avant l'ouverture.** Semaine par semaine, les nacelles comparées entre elles et à la météo ERA5 montrent deux choses :
- *Le calage a bougé fin avril 2014*, de 4 à 7° selon la machine, au milieu de la période déjà publiée (décembre 2013 à octobre 2014). Le recalage est donc refait par le même programme sur deux périodes stables : du 22 avril 2013 au 20 avril 2014 pour la première image, du 9 juin au 31 octobre 2014 pour la seconde. Le critère se juge là-dessus. Le résultat avec le calage déjà publié est donné à côté ; s'il ne donne pas le même verdict en 2014, le critère est dit « non tranché ».
- *R80790 était à l'arrêt d'avril à décembre 2013.* Sa nacelle est mesurée, mais son nord ne se vérifie qu'avant (janvier à mars 2013) et après l'arrêt. Celui d'après sert de référence ; l'écart avec celui d'avant est publié.

## Essai 12 : photos d'avion de 2014 face aux capteurs

Écrit le 28 décembre 2026 à 3 h 52 UTC, avant d'ouvrir la moindre mesure des capteurs pour ces deux dates. L'IGN publie le jour de vol de ses photos (graphe de mosaïquage). Les quatre machines de La Haute Borne ont été photographiées en 2014, pendant que leurs capteurs mesuraient : R80721 et R80736 le 21 juin, R80711 et R80790 le 26 septembre.

- **Images** : flux `ORTHOIMAGERY.ORTHOPHOTOS2014`, demandé à 0,5 m par pixel. Les réseaux de l'outil n'ont jamais appris sur cette zone (`KEEP_OUT` dans `scripts/27_fetch_ign.py`).
- **Heure** : elle n'est pas publiée. Elle est retrouvée par la direction de l'ombre des mâts, qui tourne de 14 à 20° par heure ce jour-là : un tiers de degré vaut une minute. Mesurée machine par machine, puis moyennée par vol ; si les deux machines d'un vol donnent des heures à plus de 6 minutes d'écart, l'essai s'arrête là.
- **Lecture** : l'outil livré, réglages d'origine, avec cette heure. Une lecture sans l'heure est donnée à côté, sans critère. Les lectures sont publiées avant l'ouverture des capteurs.
- **Vérité** : direction de la nacelle, interpolée entre les deux enregistrements de 10 minutes qui encadrent la prise, moins le décalage du nord déjà publié pour la période du 9 juin au 31 octobre 2014 (`results/pleiades_haute_borne_nord.json`).

21. **L'outil lit juste sur photo d'avion, face aux capteurs.** Quatre lectures acceptées sur quatre, écart médian de 5° au plus, aucune à plus de 15°. Une machine qui a tourné de plus de 15° entre les deux enregistrements est signalée, pas retirée.

## Essai 13 : les machines de La Haute Borne étaient-elles mal alignées en 2014 ?

Écrit le 28 décembre 2026 à 3 h 56 UTC, après l'essai 12 et **avant tout calcul sur les girouettes**.

**L'idée.** Le nord de chaque nacelle est calé par les sillages, donc sur la direction du *vent*. Si une machine regarde toujours un peu à côté du vent, ce calage cache son défaut. L'image, elle, donne la vraie direction de la nacelle. L'écart entre l'image et la nacelle calée est donc le défaut d'alignement, s'il y en a un. Or cet écart n'est pas centré sur zéro. Pour les nacelles restées immobiles (2° au plus entre les deux enregistrements qui encadrent l'image), les tables déjà publiées donnent (relecture du 28 décembre : en 2014, ce sont trois lectures sur **deux** machines, et non trois machines) :

| Année | Écarts, un par lecture | Moyenne |
|---|---|---|
| 2014 | −6,7 ; −6,5 ; −7,8 | −7,0° |
| 2015 | −5,0 ; −7,4 | −6,2° |
| 2016 | −2,5 ; −1,3 ; −4,6 ; +0,3 | −2,0° |
| 2017 | +0,6 ; +4,2 ; −3,0 | +0,6° |

Les images disent donc : en 2014, ces machines regardaient environ 7° à gauche du vent ; en 2016 et 2017, plus ou presque plus. (R80790 en 2013, −17,8°, est à part : elle était à l'arrêt depuis trois mois.)

**La preuve indépendante : la puissance selon la girouette**, sans image et sans nord. Une machine produit le plus quand elle est face au vent. Bien réglée, son maximum tombe à l'angle moyen que montre sa girouette. Mal réglée, il tombe à côté, du côté où elle devrait tourner.
- Pour chaque paire de machines et chaque enregistrement de 10 minutes, on compare les deux puissances : ln(P1/P2) = c − k(g1 − b1)² + k(g2 − b2)², où g est l'angle de la girouette et b celui du maximum. Le vent, commun aux deux, s'élimine. c est libre pour chaque paire et chaque secteur de 5°.
- Gardés : les deux machines entre 150 et 1 500 kW, girouettes à 20° au plus, nacelles qui n'ont pas bougé de plus de 2° pendant l'enregistrement, hors sillage (perte prévue sous 1 % pour les deux, modèle de `scripts/33_north_by_wakes.py`).
- Défaut d'une machine = b − moyenne de g. Négatif : la nacelle regarde à gauche du vent, comme pour les images. Intervalle à 95 % par tirage des jours.

22. **La puissance confirme le défaut lu sur les images.** (a) Du 9 juin au 31 octobre 2014, la moyenne des quatre machines est négative, intervalle compris, entre −3 et −15°. (b) Du 10 décembre 2015 au 12 janvier 2018, elle est plus proche de zéro d'au moins 3°, et l'intervalle de la différence ne contient pas zéro.
    Les deux tenus : un défaut réel est établi par deux méthodes indépendantes. Un seul, ou aucun : rien n'est établi, et on le dit.

## Essai 14 : la Wallonie et le Mecklembourg-Poméranie

Écrit le 28 décembre 2026 à 4 h 35 UTC, **avant de lire ces parcs**. Déjà regardé : quelles séries couvrent quel parc (photo pleine ou vide), et 4 parcs de mise au point tirés au sort, hors jugement (`TRIAL` dans `scripts/78_more_countries.py`).

La même recherche que l'essai 8, dans deux régions dont les anciennes photos d'avion sont en libre accès :

| | Wallonie | Mecklembourg-Poméranie (nord de l'Allemagne) |
|---|---|---|
| Séries de photos | 17, de 2006 à 2026, chacune sur tout le pays | une par an de 2002 à 2025, chacune sur une partie du pays : 8 à 10 par parc |
| Parcs d'au moins 8 machines (cases de 4 km, positions d'OpenStreetMap) | 26, 292 machines | 108, 1 573 machines |

Lecture : l'outil livré (1.6.0), photos demandées à 25 cm, sans l'heure, qui n'est pas publiée. Un parc est gardé si l'outil voit au moins 8 machines sur une même série. Une photo reprise l'année suivante ne compte qu'une fois.

23. **Les images se lisent.** Parcs qui ont au moins 6 dates lisibles : 8 lectures acceptées sur 10 à moins de 20° de la direction du parc. Et, pour les machines vues à 10 dates ou plus, écart persistant retrouvé à 3° près en médiane des parcs, entre dates paires et impaires.
    (Les 10 dates par machine ont été précisées à 4 h 42 UTC, avant toute lecture hors des 4 parcs d'essai : avec 6 dates, 3° sont hors d'atteinte par construction.)
24. **Au moins une machine porte un défaut établi** : les conditions du critère 13, contrôle à l'œil compris. Au Mecklembourg, où chaque parc n'a que 8 à 10 photos : 7 dates utiles au lieu de 10, et 2 dates de vent d'est et de vent d'ouest au lieu de 3.
25. **Au moins une machine change d'écart** à une date : le critère 14, inchangé, sur les machines qui ont 10 dates utiles.

Publiés aussi : le nombre de machines que le hasard ferait retenir (à chaque date, les écarts sont redistribués entre les machines du parc), et la part retrouvée de défauts ajoutés de 5, 10 et 15°.

26. **Une machine signalée comme disparue l'est vraiment.** Ajouté le 28 décembre 2026 à 7 h UTC, après les résultats de la [France](protocole_france.md) et avant de voir un seul chiffre sur ces deux régions. La règle de l'étude sur la France est appliquée sans changement (`vanished`, dans `scripts/74_france.py`). À l'œil et à l'aveugle, au moins la moitié des machines signalées sont confirmées : visibles sur une photo d'avant, elles manquent, ou n'ont plus de pales, pendant l'absence. Une machine démontée pour être remplacée compte comme vraie : l'image dit qu'elle manque, pas pourquoi.

## Essai 15 : le laser wallon, un second appareil

Écrit le 28 décembre 2026 à 8 h 36 UTC, **après** les résultats de l'essai 14 et avant de mesurer quoi que ce soit au laser. Déjà vu, à l'œil et sans mesure : l'ombrage du laser sur les cinq machines groupées du parc 049_0027, celui de la machine qui remplit les conditions du critère 24. Aucun autre parc.

- **Données** : l'altitude de surface de toute la Wallonie, mesurée au laser par avion en 2021-2022 (tous les 50 cm, jour et heure connus) et en 2013-2014 (tous les mètres). Service public de Wallonie, CC BY 4.0. La nacelle y fait une tache allongée, bien plus haute que le champ.
- **Mesure** (`scripts/83_wallonia_laser.py`) : les points à plus de 30 m au-dessus du sol, à moins de 25 m de la position connue ; la plus grande tache, limitée à 10 m autour de son centre ; son grand axe est celui de la nacelle. La mesure est gardée si la tache couvre 15 à 150 m² et si elle est au moins 1,8 fois plus longue que large. L'avant et l'arrière ne se distinguent pas : tout est compté à 180° près.
- **Écart au laser** : l'axe de la machine moins l'axe médian des autres machines du parc, s'il y en a au moins 3 et si 6 sur 10 sont d'accord à 20° près, comme pour l'essai 8. En 2021-2022, les autres machines doivent avoir été survolées le même jour, à 30 minutes près. Au-delà de 40° d'écart, la mesure ne compte pas.
- **Écart sur les photos** : la moyenne des dates utiles, pour les machines qui en ont au moins 6. (10 aux Pays-Bas, mais la Wallonie n'a que 19 machines à 10 dates.)

27. **Le laser retrouve les écarts durables des photos.** Les machines de Wallonie et celles des Pays-Bas (critère 15, manqué de peu) sont réunies : la pente de l'écart au laser selon l'écart sur les photos est positive, et son intervalle à 95 % (parcs tirés au sort) ne contient pas zéro. Publiée aussi pour la Wallonie seule.

Publié sans critère, puisque l'ombrage a déjà été vu : l'écart au laser de la machine du critère 24, à côté de celui des machines ordinaires. **Une seule date au laser ne prouve ni ne réfute un défaut** : sans aucun défaut, une machine s'écarte déjà de ses voisines de 9 à 13°.

## Essai 16 : la machine de Wallonie sur les images de Google Earth

Écrit le 28 décembre 2026 à 10 h 21 UTC, avant toute lecture. Demandé par le responsable.

- **Images** : celles que Google Earth montre à différentes dates. Elles sont seulement regardées, dans un navigateur : ni copiées en masse, ni redistribuées.
- **Machines** : les cinq du groupe de la machine 5 du parc 049_0027 (n° 3 à 7), sous des lettres tirées au sort. **Le lecteur ne sait pas laquelle est suspecte.** La clé est dans `data/google_earth_cle.csv` : ne pas la donner au lecteur.
- **Lecture** : à l'œil, nord en haut, vue à la verticale, la direction vers laquelle regarde le rotor, au plus à 10° près.
- **Dates écartées** : une image de la même année que l'une de nos photos, où les cinq machines regardent dans les mêmes directions à 10° près. C'est la même photo.
- **Écart** : la direction de la machine 5 moins la direction médiane des machines 3, 4 et 6. Pas de la 7, qui penche de l'autre côté. Une date compte si ces trois-là sont lues et à moins de 30° les unes des autres.

28. **L'écart est retrouvé sur d'autres images** : au moins 4 dates neuves, +7° ou plus en moyenne, du même côté sur 80 % des dates. À +3° ou moins, il est démenti. Entre les deux, ou avec moins de dates, rien n'est tranché.

Message donné au lecteur, tel quel, dans une conversation neuve qui n'a pas lu le dépôt :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de cinq éoliennes à plusieurs dates. Regarde seulement, ne télécharge rien.

A : https://earth.google.com/web/@50.281731,5.058271,280a,300d,35y,0h,0t,0r
B : https://earth.google.com/web/@50.287079,5.055019,280a,300d,35y,0h,0t,0r
C : https://earth.google.com/web/@50.284637,5.050082,280a,300d,35y,0h,0t,0r
D : https://earth.google.com/web/@50.282318,5.065381,280a,300d,35y,0h,0t,0r
E : https://earth.google.com/web/@50.289131,5.060318,280a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Pour chaque date depuis 2010, regarde les cinq éoliennes l'une après l'autre.
3. Vue du dessus, les pales forment un trait, et la nacelle dépasse derrière ce trait. Note vers où regarde le rotor : l'angle qui va de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Au plus près, à 5 ou 10° près. L'ombre au sol aide.
4. Si tu n'es pas sûr, écris-le. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les cinq réponses pareilles : c'est leurs différences qui m'intéressent.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

## Essai 17 : États-Unis, des photos d'avion sur 15 ans et un laser pour contrôler

Écrit le 28 décembre 2026 à 10 h 21 UTC, avant toute lecture des feuilles jugées. But, donné par le responsable : **une vraie éolienne mal alignée, prouvée, à montrer en exemple.**

**Pourquoi là.** Le programme public NAIP photographie chaque État tous les un à trois ans depuis 2010. L'État américain a aussi relevé presque tout le pays au laser, avec l'heure de chaque point. Photos et laser sont dans le domaine public : on pourra les montrer.

- **Machines** : l'inventaire public américain (USWTDB, janvier 2019), rotor de 60 m ou plus.
- **Feuilles** : la tuile de la photo, 6 km sur 7, la même chaque année. Une photo compte pour une machine si elle est prise après l'année de son installation. Une feuille est gardée si 6 machines au moins ont 7 dates.
- **Deux lots**, lus tous les deux quel que soit le résultat du premier. Lot 1 : Iowa, Illinois, Minnesota, Dakota du Nord et du Sud, Wisconsin, plats et souvent photographiés ; 405 feuilles, 8 195 machines. Lot 2 : les autres États ; 699 feuilles, 18 489 machines.
- **Mise au point, hors jugement** : les feuilles 511_1613, 562_1584, 597_1575 et 651_1390 (Texas, Oklahoma, Kansas, Indiana). Elles ont montré que l'outil accepte 97 % des lectures, que donner l'heure n'apporte rien ici, et qu'une machine s'écarte de 12° d'une date à l'autre : en été, à midi, le vent tourne beaucoup.
- **Lecture** : l'outil livré (1.6.1), réglages d'origine, sans l'heure. Les photos à 30 cm sont lues à 60 cm.

**Les suspectes des photos.** Une lecture sert si `eolien offsets` la garderait, et si 5 machines de la feuille servent ce jour-là. L'écart de chaque date est compté depuis la médiane du jour, divisé par la dispersion du jour (4° au moins) et borné à 2,5 fois elle. La moyenne pesée par ces dispersions, virage du vent retiré comme dans la commande livrée, dit si l'écart est net. L'**écart durable**, en degrés, est la médiane des dates : elle ignore un jour où la machine était arrêtée. (Corrigé à 10 h 41 UTC, avant d'avoir regardé un seul écart : sur des données inventées, la moyenne bornée affichait 11° pour un défaut de 17°.) Ce calcul a été choisi sur nos anciennes données (Pays-Bas, Flandre, Wallonie, Mecklembourg), où il retrouve un peu plus de défauts ajoutés que la moyenne simple.
Le hasard est mesuré en redistribuant, chaque jour, les écarts entre les machines de la feuille (200 tirages). Une machine est **suspecte** si elle a au moins 5 dates utiles, un écart durable de 10° ou plus, et si la liste entière ne contient pas plus de 10 % de machines dues au hasard (Benjamini-Hochberg, lot par lot).

**Le laser**, relevés 3DEP de l'USGS, après l'installation de la machine, sur toutes les machines des deux lots. Orientation de chaque passage : la mesure du troisième essai laser, avec le contrôle de stabilité du cinquième. Écart au laser : la direction de la machine moins la direction médiane des autres machines à moins de 5 km, mesurées le même jour à 30 minutes près, s'il y en a au moins 4 et si 6 sur 10 sont à moins de 20° de cette médiane. Au-delà de 45°, la mesure ne compte pas. Un jour compte pour un.

**Les candidates du laser** (ajouté à 10 h 27 UTC, pendant la lecture du lot 1, avant d'avoir regardé un seul écart). La mise au point du laser, sur 13 machines d'une feuille hors jugement, a montré une nuit de vent régulier où neuf voisines regardaient dans la même direction à 3° près. Un seul relevé peut donc montrer un défaut que huit photos d'été verraient mal. Le laser cherche, et les photos, indépendantes, confirment :
- une **candidate** a un écart au laser de 8° ou plus, et d'au moins 3 fois la dispersion de sa feuille ce jour-là (2° au moins). À plusieurs jours, c'est la moyenne pesée qui compte. Beaucoup seront seulement arrêtées ce jour-là ;
- elle est **établie** si ses photos montrent un écart durable de 8° ou plus du même côté, sur 5 dates utiles au moins, et si la liste entière ne contient pas plus de 5 % de machines dues au hasard (Benjamini-Hochberg sur les candidates, hasard mesuré par les mêmes tirages, d'un seul côté).

29. **Le laser confirme les suspectes des photos.** L'écart au laser, compté du côté de l'écart des photos, vaut en moyenne au moins la moitié de celui des photos, et son intervalle à 95 % (feuilles tirées au sort) ne contient pas zéro. Les deux lots réunis.
30. **Un exemple établi.** Au moins une machine remplit tout :
    - suspecte des photos ou établie, avec 12° ou plus, 7 dates utiles ou plus, et le même côté sur 85 % des dates ;
    - 10° de plus que chacune de ses deux plus proches voisines lues ;
    - 10° ou plus sur les dates où aucune machine n'est en amont, avec 3 dates au moins ;
    - 7° ou plus du même côté par vent d'est et par vent d'ouest, avec 2 dates au moins chacun ;
    - 7° ou plus du même côté à l'œil et à l'aveugle, sur des vignettes mélangées et tournées au hasard ;
    - un relief qui n'explique pas le quart de l'écart ;
    - **7° ou plus du même côté au laser**, en moyenne sur les jours mesurés.

    Sur une partie des dates, l'écart est aussi leur médiane. « En amont » : une machine de l'inventaire à moins de 1 500 m, à 20° près. Le nombre de machines que le hasard ferait passer est publié, l'œil et le relief non comptés. Il doit rester sous 0,1.

    **Ajouté le 28 décembre 2026 à 11 h 55 UTC**, après avoir vu le premier lot, avant toute lecture du second. Une machine du premier lot remplit tout, mais elle a son moyeu à 80 m et la plupart de ses voisines l'ont à 100 m. Le vent tourne avec la hauteur, surtout tôt le matin. **Un exemple ne sera donc dit établi que s'il tient aussi face aux seules machines de même hauteur** (moyeu à 5 m près, à moins de 5 km, quatre au moins) : 10° ou plus sur les photos, sur 5 dates au moins et du même côté sur 85 % d'entre elles, et 7° ou plus au laser. S'il n'y a pas assez de ces voisines, il n'est pas établi. C'est une règle écrite après coup pour le premier lot, d'avance pour le second. Le critère d'origine reste publié tel quel.
31. **Les photos confirment les candidates du laser.** Leur écart sur les photos, compté du côté du laser, est positif en moyenne, intervalle à 95 % compris, et cinq machines au moins sont établies.

**Ce que cela ne prouvera pas** : que le défaut existe encore aujourd'hui, ni combien d'électricité il a coûté. Un parc rénové entre-temps a changé de nacelles. Et personne n'aura mesuré la machine au sol.

## Essai 18 : la machine de l'Illinois sur les images de Google Earth

Écrit le 28 décembre 2026 à 13 h UTC, avant toute lecture. C'est la seule machine du premier lot de l'essai 17 qui remplit les conditions d'origine, sans être établie : son écart au laser est trop petit face aux machines de même hauteur.

- **Images** : comme à l'essai 16, seulement regardées dans un navigateur.
- **Machines** : elle et quatre de ses plus proches voisines, au moyeu à 80 m aussi, sous des lettres tirées au sort. Clé, à ne pas donner au lecteur : `data/google_earth_cle_illinois.csv`.
- **Dates écartées** : source « USDA » ou « FSA », ou date à moins de trois jours d'une de nos photos. Ce sont les mêmes photos.
- **Écart** : sa direction moins la direction médiane des voisines lues. Une date compte si trois voisines au moins sont à 20° ou moins de cette médiane, et si la machine est lue avec « oui ». Seules les lectures « oui » servent. Un écart de plus de 45° ne compte pas.

32. **L'écart est retrouvé sur d'autres images** : au moins 5 dates neuves, une médiane de −8° ou plus loin de zéro, du même côté sur 80 % des dates. Il est démenti si la médiane est au-dessus de −3° avec 5 dates. Sinon, rien n'est tranché.

Le lecteur se trompe parfois de 10°, et une machine d'exemple n'est établie que par l'essai 17 : ce contrôle ne remplace pas le laser. Message donné au lecteur, tel quel, dans une conversation neuve qui n'a pas lu le dépôt :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de cinq éoliennes à plusieurs dates. Regarde seulement, ne télécharge rien.

A : https://earth.google.com/web/@41.189793,-90.126396,240a,300d,35y,0h,0t,0r
B : https://earth.google.com/web/@41.176491,-90.132492,240a,300d,35y,0h,0t,0r
C : https://earth.google.com/web/@41.185791,-90.149895,240a,300d,35y,0h,0t,0r
D : https://earth.google.com/web/@41.18539,-90.130096,240a,300d,35y,0h,0t,0r
E : https://earth.google.com/web/@41.193192,-90.142097,240a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Pour chaque date depuis 2012, regarde les cinq éoliennes l'une après l'autre. Prends toutes les dates où les éoliennes se voient, une dizaine si possible.
3. Zoome assez pour bien voir la nacelle, le petit bloc blanc allongé en haut du mât. Les pales sont à un bout de ce bloc. Note vers où regarde le rotor : l'angle qui va de l'arrière de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Donne-le à 5° près.
4. Ne prends pas le mât ni l'ombre pour la nacelle. Si tu hésites entre deux sens opposés, écris « non » dans la dernière colonne.
5. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les cinq réponses pareilles : c'est leurs différences qui m'intéressent.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

## Essai 19 : trois machines américaines, sur d'autres images

Écrit le 28 décembre 2026 à 15 h 04 UTC. Les deux lots de l'essai 17 sont jugés, aucune machine n'y est établie. Trois sont revues parce que leur écart ressort encore face à leurs plus proches voisines, un choix fait après coup : **Hoosier** en Indiana (n° 3027658), **Rocky Ridge** en Oklahoma (n° 3041275) et **Ensign** au Kansas (n° 3038267). Aucune des images ci-dessous n'a encore été regardée.

33. **Hoosier sur les photos de l'Indiana.** L'État publie ses propres photos du comté de Benton, de 2013, 2018 et 2023 (CC0). Lecture par l'outil 1.6.1, réglages d'origine. Écart : sa direction moins la médiane des machines de même hauteur à moins de 5 km, quatre au moins, lectures acceptées avec un accord de 0,8 ou plus. **Retrouvé** : deux dates utiles au moins, toutes du côté négatif, −8° ou plus loin de zéro en moyenne. **Démenti** : moyenne au-dessus de −3°. Entre les deux, rien n'est tranché. Une date à moins de trois jours d'une de nos photos ne compte pas.
34. **Les trois machines sur Google Earth.** Chacune avec ses quatre plus proches voisines, toutes de même hauteur, sous des lettres tirées au sort (`data/google_earth_cle_usa.csv`, à ne pas donner au lecteur). Mêmes règles que le critère 32 : cinq dates neuves au moins, une médiane de 8° ou plus du côté attendu (négatif pour Hoosier et Rocky Ridge, positif pour Ensign), ce côté sur 80 % des dates. Démenti si la médiane est à moins de 3° de ce côté.

**Hoosier ne sera montrée comme un exemple que si les deux critères la retrouvent.** Même alors, il faudra dire que le laser du 7 avril 2018 ne montre pas l'écart. Les deux autres n'ont pas de photos d'État ni de laser : Google Earth seul ne suffira pas à en faire un exemple.

Message donné au lecteur, tel quel, dans une conversation neuve qui n'a pas lu le dépôt :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de quinze éoliennes, en trois groupes de cinq, à plusieurs dates. Regarde seulement, ne télécharge rien. Finis un groupe avant de passer au suivant.

Groupe 1
A : https://earth.google.com/web/@40.721092,-87.258194,236a,300d,35y,0h,0t,0r
B : https://earth.google.com/web/@40.725094,-87.263992,236a,300d,35y,0h,0t,0r
C : https://earth.google.com/web/@40.710194,-87.254593,236a,300d,35y,0h,0t,0r
D : https://earth.google.com/web/@40.726593,-87.258698,236a,300d,35y,0h,0t,0r
E : https://earth.google.com/web/@40.718891,-87.255592,236a,300d,35y,0h,0t,0r

Groupe 2
F : https://earth.google.com/web/@35.082195,-98.942894,501a,300d,35y,0h,0t,0r
G : https://earth.google.com/web/@35.082092,-98.952393,501a,300d,35y,0h,0t,0r
H : https://earth.google.com/web/@35.077793,-98.957993,501a,300d,35y,0h,0t,0r
I : https://earth.google.com/web/@35.084095,-98.949493,501a,300d,35y,0h,0t,0r
J : https://earth.google.com/web/@35.081493,-98.945694,501a,300d,35y,0h,0t,0r

Groupe 3
K : https://earth.google.com/web/@37.630592,-100.26619,841a,300d,35y,0h,0t,0r
L : https://earth.google.com/web/@37.630493,-100.253693,841a,300d,35y,0h,0t,0r
M : https://earth.google.com/web/@37.630592,-100.259995,841a,300d,35y,0h,0t,0r
N : https://earth.google.com/web/@37.630695,-100.278694,841a,300d,35y,0h,0t,0r
O : https://earth.google.com/web/@37.630592,-100.272392,841a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Pour chaque date depuis 2010, regarde les cinq éoliennes du groupe l'une après l'autre. Prends toutes les dates où elles se voient, une dizaine si possible.
3. Zoome assez pour bien voir la nacelle, le petit bloc blanc allongé en haut du mât. Les pales sont à un bout de ce bloc. Note vers où regarde le rotor : l'angle qui va de l'arrière de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Donne-le à 5° près.
4. Ne prends pas le mât ni l'ombre pour la nacelle. Si tu hésites entre deux sens opposés, écris « non » dans la dernière colonne.
5. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les réponses pareilles : c'est leurs différences qui m'intéressent.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

## Ce que ces essais ne prouveront pas

- Qu'un écart persistant est un défaut : le relief et le sillage des voisines dévient aussi le vent.
- La justesse absolue : si tout un parc est décalé du même angle, le comparer à lui-même ne le montre pas.

# Résultats

Mesurés du 27 au 29 décembre 2026, après l'envoi du protocole. **Compte arrêté à l'essai 39** ; les suivants, 40 à 57, ont chacun leur tableau plus bas. Sur quatre-vingt-trois critères jugés, quarante-six sont manqués (1, 3, 5, 7, 10, 11, 13 à 18, 20, 21, 23, 25 à 27, 29, 31, 32, 36, 38, 44 à 46, 49, 50, 52 à 58, 62, 65, 66, 68, 69, 71, 74, 77, 79, 80 et 82). Trente sont tenus, dont un sans valeur (2), un qui n'a pas tenu la seconde fois (8), deux fragiles (42 et 63) et un dont la seule machine a été démentie ensuite (30). Six n'ont pas pu être mesurés (19, 37, 39, 40, 61 et 67) et deux ne tranchent rien (28 et 33). Le 34 attend ses lectures. Ce qu'on en tire : [`solutions.md`](solutions.md).

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 1. VENµS : direction du parc | 5 parcs sur 7 | 1 sur 7 | **manqué** |
| 2. VENµS : écart persistant répété | 3° | 1,3° | tenu, mais **ne prouve rien** : des points sans éolienne se répètent aussi |
| 3. VENµS et Sentinel-2 concordent | hasard sous 1 % | corrélation 0,09 sur 127 machines ; hasard 31 % | **manqué** |
| 4. CBERS-4A : lectures à moins de 20° du parc | 8 sur 10 | 81 % de 2 743 lectures, 9 parcs | tenu, de justesse |
| 5. CBERS-4A : écart persistant répété | 3° | 3,4°, 8 parcs | **manqué** |
| 6. Défaut caché de 10° | 8 sur 10, 5 % de fausses alertes | 8 sur 8, avec un seuil qui ne signale aucune des 16 machines sans défaut | tenu, sur un seul site |
| 7. Triple comparaison, face au laser | 1° | rotor 4,3° au lieu de 3,0° ; ombre 5,9° au lieu de 7,2° | **manqué** : méthode abandonnée |
| 8. Relief calculé et écart lu vont ensemble | hasard sous 1 % | essai 6 : corrélation 0,22, hasard 0,1 % ; essai 7 : 0,13, hasard 6,7 % | tenu, puis **manqué** |
| 9. Machines suspectes : ni relief, ni sillage | relief sous le quart de l'écart ; 10° sans sillage | les deux suspectes : relief 0,0° ; sans sillage, −15,3° et +12,2° | tenu |
| 10. Un changement net d'écart | au moins une machine | aucune sur 157, puis aucune sur 185 | **manqué**, deux fois |
| 11. Photos annuelles : lectures à moins de 20° du parc ; écart persistant répété | 8 sur 10 ; 3° | 85 % de 16 241 lectures, 86 parcs ; 3,2°, 83 parcs | première moitié tenue, seconde **manquée de peu** |
| 12. Virage du vent retiré : pas plus d'alertes, presque autant de défauts | 5 points perdus au plus | 38 alertes au lieu de 42 ; 1 point perdu à 10° comme à 15° | tenu, mais sert peu en terrain plat |
| 13. Un défaut établi | au moins une machine | quatre machines examinées, aucune ne remplit tout | **manqué** |
| 14. Un changement net d'écart | au moins une machine | deux sauts nets sur 606 machines, mais une voisine saute avec elles | **manqué** |
| 15. Le laser confirme les écarts durables | pente au-dessus de 0, intervalle compris | 0,31 (−0,05 à 0,63), 205 machines, 28 parcs | **manqué de peu** |
| 16. Comparer aux voisines | 5 points de mieux à 10° | 7 points de moins (−16 à +2) | **manqué** : idée abandonnée |
| 17. Machine seule : la correction évite des lectures fausses | deux fois moins | 4 fausses sur 514 avec l'outil livré, les 4 mêmes avec la correction | **manqué** |
| 18. Machine seule : dire que la photo est prise à la verticale | deux fois moins | les 4 mêmes | **manqué** |
| 19. Machine d'Allemagne, sur des photos neuves | 3 dates, moins de 5 % de hasard | serveur injoignable | pas mesuré |
| 20. Images satellite à 0,5 m, face aux capteurs | 5° de médiane, 15° au pire | 6 lectures : 8,4° de médiane, 17,8° au pire | **manqué** |
| 21. Photos d'avion, face aux capteurs | 5° de médiane, 15° au pire | 4 lectures : 18,1° de médiane, 33,1° au pire ; les quatre nacelles tournaient | **manqué** |
| 22. La Haute Borne : la puissance confirme le défaut lu sur les images | entre −3 et −15° en 2014 ; 3° plus près de zéro ensuite | −4,3° (−6,3 à −2,9) en 2014, puis +0,5° (0,1 à 1,0) | **tenu** : un vrai défaut, corrigé à l'automne 2014 |
| 23. Wallonie et Mecklembourg : les images se lisent | 8 lectures sur 10 à moins de 20° ; écart répété à 3° près | 84 % de 7 053 lectures, 87 parcs ; 3,6°, 15 parcs | première moitié tenue, seconde **manquée** |
| 24. Un défaut établi | au moins une machine | **une machine de Wallonie remplit toutes les conditions**, contrôle à l'œil compris : +13° sur 10 dates. Le hasard en donnerait 0,01 | **tenu** |
| 25. Un changement net d'écart | au moins une machine | un saut de 15,8° sur 19 machines ; trop peu de dates sans machine en amont pour le vérifier | **manqué** |
| 26. Une machine signalée comme disparue l'est vraiment | la moitié | 5 sur 14 | **manqué** |
| 27. Le laser wallon retrouve les écarts durables | pente au-dessus de 0, intervalle compris | 0,28 (−0,03 à 0,55), 220 machines, 31 parcs. La Wallonie n'en apporte que 15 et, seule, ne dit rien : 0,08 (−9,49 à 0,36) | **manqué de peu** |

Fichiers : `results/grossier_*.csv` et `grossier_bilan.json` (`scripts/64_coarse_shadow.py`), `results/cbers_*` (`scripts/63_cbers.py`), `results/triple_lectures.csv` et `moment_bilan.json` (`scripts/62_same_moment.py`), `results/sans_exploitant_bilan.json` (`scripts/65_without_operator.py`), `results/annuel_*` (`scripts/67_yearly_photos.py` et `69_yearly_laser.py`), `results/voisines_bilan.json` (`scripts/70_neighbours.py`), `results/seule_*` (`scripts/71_single_machine.py`), `results/pleiades_haute_borne_*` (`scripts/72_pleiades_sensors.py`).

## Essais 1 et 2, résultat : VENµS et Sentinel-2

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

## Essai 3, résultat : CBERS-4A

| Parc | Machines | Dates | Lectures acceptées | Dates lisibles | À moins de 20° | À l'envers | Écart répété à |
|---|---|---|---|---|---|---|---|
| c00, Ceará | 20 | 28 | 49 sur 560 | 4 | | | |
| c01, Rio Grande do Sul | 15 | 21 | 283 sur 315 | 21 | 83 % | 6,0 % | 2,4° |
| c02, Chili | 15 | 53 | 202 sur 795 | 21 | 76 % | 3,5 % | 3,8° |
| c03, Chili | 19 | 59 | 832 sur 1 121 | 49 | 80 % | 8,3 % | 1,7° |
| c04, Ceará | 18 | 23 | 277 sur 414 | 21 | 90 % | 0,4 % | 3,1° |
| c05, Ceará | 32 | 24 | 107 sur 768 | 12 | 93 % | 2,2 % | trop peu de machines à 10 dates |
| c06, Chili | 30 | 14 | 410 sur 420 | 14 | 78 % | 4,9 % | 3,6° |
| c07, Chili | 18 | 13 | 218 sur 234 | 13 | 57 % | 7,3 % | 9,2° |
| c08, Bahia | 18 | 15 | 248 sur 270 | 15 | 89 % | 0,8 % | 1,9° |
| c09, Uruguay | 19 | 7 | 121 sur 133 | 7 | | | |
| c10, Bahia | 18 | 16 | 212 sur 288 | 16 | 92 % | 0,5 % | 3,9° |
| c11, sud du Brésil | 23 | 7 | 89 sur 161 | 7 | | | |

« À l'envers » : à plus de 90° du parc. Une partie est vraie : une machine arrêtée regarde ailleurs. « Écart répété à » : incertitude de l'écart persistant, soit la moitié de l'écart-type entre les deux moitiés des dates.

**Contrôle ajouté après coup : le vent d'ERA5**, que l'outil n'a pas vu (`results/cbers_vent.csv`). Les neuf parcs à 10 dates lisibles :

| Vent d'ERA5 | Dates | Parc contre vent, médiane | Dates à l'envers | Lectures à moins de 20° du parc | Dispersion du parc |
|---|---|---|---|---|---|
| 0 à 3 m/s | 62 | 59° | 24 | 68 % | 14,0° |
| 3 à 5 m/s | 42 | 14° | 3 | 84 % | 7,5° |
| 5 m/s ou plus | 74 | 10° | 2 | 92 % | 7,0° |

Dès que le vent souffle, le parc entier regarde le vent, à la précision d'ERA5 près. Les lectures à 2 m sont donc bonnes ; ce sont les matins sans vent qui brouillent le Chili.

**Essai ajouté après coup : la commande livrée**, `eolien offsets`, écrite bien avant ces images. Sur les treize parcs, elle juge 182 machines et en signale 7 : atacama n° 9 (−17,4°, 16 dates) ; c01 n° 5 (+13,5°, 11 dates) ; c02 n° 9 (−19,4°, 3 dates) ; c02 n° 6 (+11,6°, 5 dates) ; c03 n° 3 (−6,3°, 35 dates) ; c06 n° 2 (+10,9°, 10 dates) ; c08 n° 11 (+10,8°, 11 dates).
On ajoute ensuite un défaut à une machine à la fois, dans un sens puis dans l'autre :

| Dates utiles | Machines | 5° signalés | 10° | 15° |
|---|---|---|---|---|
| 3 à 9 dates | 66 | 8 % | 38 % | 64 % |
| 10 à 19 dates | 98 | 23 % | 61 % | 90 % |
| 20 dates ou plus | 18 | 61 % | 97 % | 100 % |

En lui donnant le vent d'ERA5, elle écarte les jours sous 4 m/s : 152 machines jugées, 2 signalées, et un défaut de 10° signalé dans 59 % des cas avec 10 à 19 dates. Ni mieux ni moins bien, avec moins de dates.

**Autre calcul, seuil fixé pour 5 % de machines signalées à tort**, sur les neuf parcs, avec un nombre de dates tiré au sort :

| Dates | Machines | Seuil | 5° vus | 10° vus | 15° vus |
|---|---|---|---|---|---|
| 5 | 153 | 17,6° | 6 % | 13 % | 32 % |
| 10 | 140 | 12,6° | 9 % | 29 % | 70 % |
| 20 | 25 | 7,6° | 17 % | 82 % | 97 % |
| 40 | 18 | 5,4° | 38 % | 97 % | 100 % |

Moins bon que la commande livrée, qui laisse de côté les jours où le parc n'est pas d'accord avec lui-même.

## Essai 4, résultat : défauts cachés

Quarante éoliennes simulées dans de vraies images Sentinel-2 d'Oklahoma, dont seize sans défaut. Seuil : le plus grand écart parmi ces seize.

| Dates | Seuil | 5° vus | 10° vus | 15° vus |
|---|---|---|---|---|
| 20 | 4,1° | 62 % | 88 % | 100 % |
| 40 | 3,7° | 75 % | 100 % | 100 % |
| 141 | 2,3° | 100 % | 100 % | 100 % |

Trop beau pour être généralisé : un seul site, plat et uniforme, le seul où ce lecteur marche ; des ombres simulées ; aucun effet de relief ni de sillage. Le défaut est sous-estimé d'un cinquième.

## Essais 6 et 7, résultat : se passer d'un exploitant

Essai 6 : les 13 parcs de l'essai 3, 157 machines à 10 dates. Essai 7 : 18 cases de 4 km de plus, 255 machines lues, 185 à 10 dates. Aucune suspecte à l'essai 7, avec la même règle.

**Relief.** Il compte peu : 0,8° d'écart-type calculé dans les deux essais, contre 5,7° et 4,3° lus. Le retirer ne change rien à la part qui se répète : 4,0° (2,0 à 5,7) et 3,6° (2,0 à 4,7).

**Suspectes, écart selon la direction du vent** (nombre de dates). Le relief donnerait le même écart pour deux vents opposés, et l'écart contraire pour un vent perpendiculaire.
- Chili : NE −14,5° (14), E −15,7° (1), O −19,8° (4), NO −0,8° (1).
- Brésil : N +12,7° (5), NE +10,4° (4), E +10,8° (2), S +59,4° (1), SO +15,6° (1), O +8,9° (1), NO +12,4° (2).

**Changement d'écart.** Le plus net de l'essai 6 : c04 n° 11, au Ceará, +11,5° à partir du 17 juin 2023. Rotor +10,5°, ombre +14,5°, voisines +0,7° et −1,5°. Parmi toutes les machines testées, 7 % de risque d'être un hasard, pour 5 % permis : pas retenu.
Le plus net de l'essai 7 : +7,6°, 89 % de risque. Sauts ajoutés que la méthode retrouve (essai 6 ; essai 7) :

| Dates | Machines | Saut de 10° vu | 15° | 20° |
|---|---|---|---|---|
| 10 à 19 dates | 116 ; 101 | 0 % ; 0 % | 1 % ; 0 % | 3 % ; 5 % |
| 20 dates ou plus | 41 ; 84 | 15 % ; 7 % | 24 % ; 24 % | 51 % ; 45 % |

## Ajouté après coup : le vent qui tourne, et deux garde-fous

En regardant l'essai 7, un parc du Pérou (d00, d01 et d02, 38 machines sur 6 km) montre des écarts de −21° au sud à +18° au nord-est, au rotor comme à l'ombre. Vérifié à l'œil sur les images, par l'IA : les rotors tournent bien peu à peu d'une machine à la suivante. C'est le vent qui tourne, pas les machines qui sont déréglées.

`eolien offsets` compare chaque machine à la direction commune du parc : elle signale alors les machines des bords. Deux garde-fous essayés, sur les 31 cases réunies en 18 parcs (deux cases dont des machines sont à moins de 2 km forment un même parc) :
- **le virage du vent est retiré** s'il est net, c'est-à-dire si une pente régulière prédit chaque machine à partir des autres avec 20 % d'erreur en moins. C'est le cas de trois parcs, d'un bout à l'autre : c03+d03 (28 machines) 7,4° ; d00+d01+d02 (38 machines) 27,2° ; d10+d11 (18 machines) 11,7° ;
- **le rotor et l'ombre**, lus séparément, doivent montrer chacun au moins la moitié de l'écart, du même côté.

| `eolien offsets` | Machines signalées, sur 381 | Défaut de 5° retrouvé, 10 à 19 dates | 10° | 15° |
|---|---|---|---|---|
| telle que livrée | 32 | 29 % | 65 % | 91 % |
| virage du vent retiré | 19 | 23 % | 62 % | 92 % |
| et rotor et ombre d'accord | 15 | 20 % | 61 % | 90 % |

Le seuil de 20 % a été pris d'emblée, sans en essayer d'autre. Mais l'idée vient de ces parcs, et elle est jugée sur eux : à refaire sur des parcs jamais lus. L'outil livré n'est pas modifié.

## Essai 8, résultat : les photos d'avion refaites chaque année

294 cases ont au moins 8 machines, 202 ont une photo de départ, **120 parcs** sont retenus : 107 aux Pays-Bas, 13 en Flandre. 1 988 machines, 27 194 vues sur 30 séries de photos, 20 295 lectures acceptées. Là où une machine est debout et dans la photo, l'outil en accepte 87 % aux Pays-Bas et 81 % en Flandre ; les plus anciennes sont moins bien lues (59 % en Flandre en 2012, 78 % aux Pays-Bas en 2016).

**Critère 12, la commande livrée tient en Europe.** Sur 1 842 machines à 3 dates utiles ou plus (`results/annuel_bilan.json`) :

| `eolien offsets` | Machines signalées | Défaut ajouté de 5° retrouvé, avec 10 à 19 dates (606 machines) | 10° | 15° | avec 3 à 9 dates (1 236 machines) |
|---|---|---|---|---|---|
| telle que livrée | 42 | 19 % | **64 %** | **95 %** | 9, 35 et 66 % |
| virage du vent retiré | 38 | 18 % | 63 % | 94 % | 8, 33 et 65 % |

C'est le même résultat que sur CBERS-4A (65 et 91 %), sur un autre continent et avec d'autres images. Le virage du vent est net dans 13 parcs, de 3 à 16° d'un bout à l'autre.
*Refait le 28 décembre : une machine très à l'écart ne fixe plus la pente. Les alertes passent de 40 à 38, les défauts retrouvés ne changent pas.*

**Critère 13, les quatre machines examinées.** Aucune n'arrive au contrôle à l'œil.

| Machine | Position | Écart durable | Dates | Ce qui manque |
|---|---|---|---|---|
| 068_135 n° 1 | 52,86590 ; 7,13110 | +11,2° | 10 | 9,5° de plus que ses voisines, pour 10 demandés ; deux dates seulement par vent d'ouest, deux sans machine en amont |
| 061_129 n° 13 | 52,63939 ; 6,74339 | +13,9° | 13 | sa voisine, la n° 14, est décalée aussi |
| 061_129 n° 14 | 52,64157 ; 6,74538 | +10,0° | 13 | idem |
| 009_097 n° 4 | 51,47872 ; 3,68777 | −10,8° | 11 | 5,1° de plus que ses voisines |

**Sur 606 machines à 10 dates utiles ou plus, aucune n'a d'écart durable de 15°** ; le plus grand vaut 13,9°. Un défaut permanent de 15° est donc rare dans ces parcs : moins d'une machine sur cent.

**Critère 14.** 069_142 n° 5 saute de 20,6° en 2024, mais une voisine saute de 22,6°. 038_119 n° 13 saute de 24,1° en 2021, une voisine de 8,8°. Le test voit mal : 3 % des sauts ajoutés de 10°, 15 % de ceux de 15°, 34 % de ceux de 20°.

**Critère 15.** Laser du 30 novembre 2019 au 25 mars 2022 : 875 machines lues, 612 mesurées, 364 avec un parc d'accord. Avec le hasard des photos, on attendait une pente de 0,37 ; on trouve 0,31. Le sens est donc le bon, mais 205 machines ne suffisent pas à exclure zéro. Neuf machines ont 7° ou plus en photo : six sont du même côté au laser, et l'écart y est plus petit (2,4° au lieu de 7,9°). Le laser n'a vu aucune des quatre machines du critère 13.

**Critère 16.** À nombre égal d'alertes, comparer aux voisines retrouve 70 % des défauts de 10°, la commande livrée 77 %.

**Contrôle : la machine, ou le vent local ?** Indécis. La part commune avec la plus proche voisine vaut 47 %, mais l'intervalle va de −9 à 107 %.

### Regardé après coup

- **Le calcul des voisines avait un défaut.** Quand toutes les machines sauf une sont sur une même droite, la pente du vent en travers est inconnue, et 27 écarts sur 14 668 deviennent absurdes. Jamais vu sur les parcs CBERS. Corrigé, le calcul ne gagne toujours rien : 2 points de moins à 10° (−11 à +4). Ici, deux voisines à moins de 350 m ne partagent le même jour que 24 % de leur écart, contre 39 % sur CBERS.
- **Une machine se détache quand même : 054_081 n° 9** (50,93105 ; 6,27254), en Allemagne, juste après la frontière. La commande livrée la signale : +19,8° sur 8 dates utiles, toutes du même côté. Trop peu de dates pour le critère 13.
    - Mesurée à l'œil par l'IA, à l'aveugle (elle et ses deux plus proches voisines, 27 vignettes mélangées et tournées au hasard) : **+20° en moyenne**, 8 dates sur 9 du même côté. L'outil donne aussi +20°, et s'écarte de l'œil de 2,3° en médiane. **Ce n'est donc pas une erreur de lecture.**
    - Mais son écart change beaucoup d'une photo à l'autre, de −8 à +54°. Un simple défaut de réglage serait plus régulier. Défaut, vent local, ou photos prises à des moments différents : rien ne tranche ici. D'où l'essai 10.

## Essai 9, résultat : une machine seule dans son image

| Images | Machines | Outil livré : acceptées, fausses | Correction | Photo dite verticale |
|---|---|---|---|---|
| Photos d'avion de l'essai 8 | 1 200 | 1 177, aucune | 1 178, aucune | 1 176, aucune |
| Satellite Maxar | 239 | 234, aucune | 229, aucune | |
| **France, machines tirées au sort** | 587 | 514, **4** | 516, 4 | 512, 4 |

Les deux premières lignes sont trop faciles : ces machines avaient été bien lues avec leur parc. En France, l'échantillon prévu (65 lectures) n'en contenait qu'une de fausse, trop peu pour juger. **Les 516 lectures acceptées ont donc été regardées une par une, à l'œil, par l'IA** (`results/seule_oeil.csv`) : 4 sont fausses, soit 0,8 % (0,3 à 2,0 %), et ce sont les mêmes avec les trois façons de lire.
- Trois machines sont lues **à l'envers** : 48,00609 ; −2,78032, puis 49,50732 ; 5,67775, puis 49,60358 ; 2,11856 (celle-ci est presque certaine, pas plus). L'heure de la photo n'était pas donnée, donc l'ombre n'a pas servi.
- Une lecture est un **croisement de traces de tracteur**, à 39 m du pied, sur une photo où aucune machine n'est visible (49,57947 ; 2,63560).

Ni la correction ni le conseil n'en évitent une seule : critères 17 et 18 manqués. Avec les seules 65 vignettes prévues, ils n'auraient pas pu être jugés. L'erreur trouvée par l'autre session est donc rare, et son remède ne règle pas les autres.

**Piste vue après coup** : trois de ces quatre lectures ont une confiance sous 0,92, comme 18 lectures sur 514 seulement. Exiger 0,92 pour une machine seule sans l'heure en éviterait trois et perdrait 3 % des bonnes. À vérifier sur d'autres machines avant d'en faire une règle.

Pas regardé : les 71 machines que l'outil a refusées ou n'a pas vues.

## Essai 10, résultat : la machine suspecte d'Allemagne

**Pas mesuré.** Le responsable a ouvert l'accès aux photos de Rhénanie-du-Nord-Westphalie, mais leur serveur coupe la connexion à la machine de calcul avant tout échange (trois essais, deux adresses). La règle reste figée : à refaire depuis un autre réseau.

## Essai 11, résultat : deux images Pléiades à 0,5 m face aux capteurs

Capteurs ouverts à 23 h 19 UTC, après le commit `25e1db9`, sans rien changer aux lectures, au jour ni au calage.

| Image | Machine | Lu | Nacelle recalée | Écart | Direction de la nacelle pendant ces 20 minutes |
|---|---|---|---|---|---|
| 9 juillet 2013 | R80790 | 58,9° | 76,7° | **−17,8°** | immobile, machine à l'arrêt |
| | R80721 | 42,5° | 51,5° | −9,0° | de 36 à 57° |
| | R80736 | 45,7° | 55,6° | −9,9° | de 45 à 68° |
| 24 juin 2014 | R80790 | 58,3° | 66,1° | −7,8° | immobile |
| | R80721 | 72,6° | 70,4° | 2,2° | de 47 à 90° |
| | R80736 | 79,1° | 75,9° | 3,2° | de 28 à 85° |

**Critère 20 manqué** : les six lectures sont acceptées, mais l'écart médian est de 8,4° et le pire de 17,8°. Avec le calage déjà publié, c'est pareil (8,2° et 17,8°). Quatre écarts sur six tiennent dans la marge annoncée (± 9,5°). La météo seule ferait 9,8° : six lectures ne montrent pas que l'outil fait mieux.

**Regardé après coup :**
- *Le pire écart vient du capteur.* R80790 était à l'arrêt. D'après ses trois voisines, et sans image, le nord de sa nacelle était alors décalé de −10° (−8 à −13°), au lieu de −30,5° quand elle tourne. Avec ce nord-là, l'écart tombe à 2,8°. Le critère resterait quand même manqué, de peu : 5,5° de médiane, 9,9° au pire.
- *Le vent était faible, de 4 à 7 m/s, et les nacelles bougeaient.* Quatre sur six ont balayé de 21 à 57° pendant les vingt minutes qui encadrent l'image : leur direction à la seconde de la prise n'est pas connue. Les quatre lectures tombent dans l'arc balayé.
- *Un écart reste sans explication* : −7,8° pour R80790 en 2014, nacelle immobile et nord bien calé.
- La vraie heure de prise change les lectures de 0,2° au plus. À cette heure-là, le soleil calculé est à moins de 2° de celui mesuré sur l'ombre.

Le catalogue signale cinq autres jours de prise Pléiades sur ce parc pendant que les capteurs tournaient, avec peu de nuages : 15 mars, 16 et 17 juillet 2013, 11 juin 2015, 6 septembre 2016. Elles sont dans l'archive « Pléiades World Heritage » du CNES. Conditions lues le 27 décembre 2026 : usage non commercial, aucun prix annoncé, mais réservé aux membres d'un organisme adhérent de [DINAMIS](https://dinamis.data-terra.org/utilisateurs-eligibles/). Un particulier n'y a pas accès : l'essai s'arrête là.

## Essai 12, résultat : photos d'avion de 2014 face aux capteurs

Capteurs ouverts à 3 h 55 UTC, après le commit `93fd7d2`. Aucune lecture n'a changé.

| Vol | Machine | Lu | Nacelle recalée | Écart | Direction de la nacelle pendant la demi-heure |
|---|---|---|---|---|---|
| 21 juin 2014, 14 h 31 UTC | R80721 | 46,7° | 59,5° | −12,8° | de 35 à 60° |
| | R80736 | 32,3° | 359,2° | **+33,1°** | de 351 à 43° |
| 26 septembre 2014, 10 h 20 UTC | R80711 | 294,6° | 271,1° | +23,5° | de 266 à 304° |
| | R80790 | 293,7° | 304,0° | −10,3° | de 274 à 305° |

**Critère 21 manqué** : quatre lectures acceptées, 18,1° d'écart médian, 33,1° au pire.

**Pourquoi : la vérité était trop floue, encore une fois.** Par un vent de 3 à 4 m/s, les quatre machines venaient de tourner de 25 à 52°. Un enregistrement de dix minutes ne dit pas où était la nacelle à la seconde de la photo. Les quatre lectures tombent dans l'arc balayé. Regardées à l'œil, elles sont bonnes à quelques degrés près : le rotor est perpendiculaire à la direction lue, la nacelle derrière.

**Ce que ça ne montre pas** : que l'outil lit juste sur ces photos. Les capteurs de ce parc ne peuvent pas le dire par vent faible, et il n'y a pas d'autre photo libre pendant qu'ils tournaient.

## Essai 13, résultat : les machines de La Haute Borne étaient mal alignées en 2014

Calculé à 3 h 56 UTC, après le commit `5257182`, sans rien changer à la règle (`results/haute_borne_girouettes.json`).

| Période | Défaut moyen des quatre machines (95 %) | R80711 | R80790 | R80721 | R80736 |
|---|---|---|---|---|---|
| 2013 | −4,0° (−4,8 à −3,2) | −4,0° | −4,0° | −3,7° | −4,1° |
| janvier à avril 2014 | −3,5° (−5,1 à −2,4) | −3,2° | −3,6° | −3,7° | −3,4° |
| **9 juin au 31 octobre 2014** | **−4,3° (−6,3 à −2,9)** | −4,1° | −4,5° | −4,2° | −4,5° |
| 15 juillet au 20 novembre 2015 | +0,8° (−0,2 à 2,0) | +0,1° | +1,5° | +0,7° | +0,8° |
| **10 décembre 2015 au 12 janvier 2018** | **+0,5° (0,1 à 1,0)** | +0,6° | +0,6° | +0,7° | +0,2° |

**Critère 22 tenu, ses deux moitiés.** Le changement vaut 4,8° (3,4 à 7,0). Les quatre machines regardaient à gauche du vent, puis plus du tout. De deux mois en deux mois, le défaut est présent jusqu'en septembre-octobre 2014 et a disparu en novembre-décembre. L'explication la plus simple est une correction du réglage à l'automne 2014 ; aucun document public ne le dit.

**Contre-épreuve avec un outil public.** [OpenOA](https://github.com/NREL/OpenOA), du laboratoire américain NREL, mesure le désalignement par une autre méthode, et prend justement ce parc comme exemple. Lancé sans rien y changer (`scripts/77_openoa_check.py`), il trouve −9,5° avant le 10 octobre 2014 (de −7,6 à −12,9° selon la machine), puis +3,1° depuis décembre 2014 (de +2,6 à +3,5°). Son exemple publié mélange les deux époques, et le défaut n'y apparaît pas.

| Méthode | 2014 | Ensuite |
|---|---|---|
| Images, face aux nacelles calées par les sillages | −7,0° (3 lectures, 2 machines) | −2,0° en 2016, +0,6° en 2017 |
| Puissance, machines comparées deux à deux | −4,3° | +0,5° |
| Puissance, OpenOA | −9,5° | +3,1° |

**Ce qui est établi, par la puissance** : un vrai défaut d'alignement, commun aux quatre machines, disparu à l'automne 2014. Les images en avaient donné l'idée, avec le bon signe, sur deux machines.

**Ce qui ne l'est pas :**
- *La taille exacte.* Entre 4 et 10° selon la méthode. Regardé après coup avec dix réglages du calcul : −2,1 à −7,9° avant, +0,1 à +1,9° après. Le signe et la disparition ne dépendent d'aucun d'eux, la taille si.
- *Les images seules n'auraient rien dit.* Les quatre machines étaient décalées ensemble : `eolien offsets` compare une machine à son parc et n'aurait rien signalé. Il a fallu les capteurs du parc pour connaître la direction du vent.
- *2015 ne colle pas.* Les images donnent −6,2°, sur deux machines à l'arrêt, alors que la puissance ne voit plus de défaut. Inexpliqué.
- *Trois lectures de 2014, sur deux machines immobiles, c'est peu.* Les autres tournaient, et s'écartaient de +2 à +33°. L'idée est venue en regardant ces écarts ; seule la preuve par la puissance était prévue d'avance.

## Essai 14, résultat : la Wallonie et le Mecklembourg-Poméranie

120 parcs gardés sur 132, 1 698 machines, 17 356 lectures, 8 182 acceptées (`results/pays_*`, `scripts/78_more_countries.py`).

**Critère 23, première moitié tenue, seconde manquée.** 84 % des lectures sont à moins de 20° de leur parc. Mais l'écart durable ne se retrouve qu'à 3,6° près d'une moitié des dates à l'autre.

**Défauts ajoutés, avec la commande livrée** : à 10 dates ou plus, 21 % de ceux de 5° sont signalés, 63 % de ceux de 10°, 92 % de ceux de 15° (19 machines). De 3 à 9 dates : 8, 32 et 63 % (798 machines). C'est ce qu'on avait trouvé en Amérique du Sud, aux Pays-Bas et en Flandre.

**Critère 24 tenu : une machine remplit toutes les conditions écrites d'avance.** C'est la première : aucune n'y arrivait aux Pays-Bas, en Flandre ni en France. Machine 5 du parc 049_0027 (50,281731 ; 5,058271), près de Ciney, en Wallonie.

| Condition | Demandé | Obtenu |
|---|---|---|
| Écart à son parc | 10°, 10 dates | **+13,0°**, 10 dates |
| Écart de plus que ses deux voisines | 10° | 14,3° |
| Même côté | 85 % des dates | 100 % |
| Sans machine en amont | 10°, 3 dates | +13,8°, 6 dates |
| Par vent d'est, par vent d'ouest | 7° du même côté, 3 dates chacun | +17,6° (7 dates), +10,3° (3 dates) |
| À l'œil, à l'aveugle | 7° du même côté | **+9,8°**, 10 dates |
| Machines que le hasard ferait retenir | — | 0,01 |

- **La lecture est juste.** Sur les 48 vignettes mélangées et tournées au hasard, l'œil et l'outil sont d'accord à 1,5° près (`results/pays_oeil.csv`).
- **Le terrain ne l'explique pas.** Le calcul de relief de l'essai 6 donne 0,1° d'écart en moyenne, 0,9° au plus (`results/pays_relief.csv`).
- **Sa plus proche voisine, la machine 7, à 510 m, penche de l'autre côté** : −11,2° sur 12 dates. La commande livrée la signale aussi. Jusqu'en 2021, seules les cinq machines du groupe sont lues : chacune des deux grossit donc l'écart de l'autre. Face aux machines 3, 4 et 6 seulement, l'écart de la machine 5 tombe à **+10,3°**. Il lui manque 0,1° par vent d'ouest (6,9° au lieu de 7) pour remplir elle aussi les conditions.
- **L'écart semble plus petit depuis 2024** : 10 à 22° de 2016 à 2023, 3 à 10° sur les trois photos suivantes. Trop peu de dates pour le dire.
- **Le laser du 4 mars 2022 ne le montre pas** : +1° ce jour-là pour la machine 5, −9° pour la machine 7 (essai 15). Un seul jour ne tranche pas.

**Ce que cela vaut.** « Établi » veut dire : selon cette règle. Personne n'a mesuré cette machine au sol, et une cause locale que nous n'avons pas imaginée reste possible. C'est la meilleure candidate trouvée jusqu'ici pour une vérification sur place.

**Critère 25 manqué.** Machine 1 du parc 048_0027 : saut de 15,8° en 2021, voisines calmes, mais pas assez de dates sans machine en amont.

**Critère 26 manqué : 5 machines sur 14 seulement ont vraiment disparu.** À l'œil, à l'aveugle, 42 vignettes (`results/pays_presence.csv`) :

| Ce que montre la photo | Machines | Lesquelles |
|---|---|---|
| **Vraiment sans rotor** | **5** | une démontée, tronçons du mât posés au sol, en Wallonie près de la frontière allemande (50,321594 ; 6,397128) ; quatre sans pales au Mecklembourg (54,143494 ; 13,208552 — 53,995602 ; 13,138228 — 54,345356 ; 13,140274 — 54,163418 ; 12,676594) |
| Aucune pale autour du mât, mais le bout de l'ombre est caché par des arbres | 1 | 53,799702 ; 13,397572 |
| La machine est là, avec ses pales | 4 | son rotor est effacé ou découpé par le traitement de la photo |
| Pas d'image à cet endroit : bord blanc tout proche | 3 | l'outil a dit « aucune éolienne » |
| Illisible | 1 | photo faite de plusieurs prises |

En France, la même règle donnait 6 machines sur 13. Deux leçons. **Tout près d'un bord blanc, l'outil peut dire « aucune éolienne »** si le fichier ne déclare pas cette valeur (`nodata`) : le script ne la déclarait pas ([mode d'emploi](exploitation.md)). Et les photos allemandes récentes effacent ou découpent des rotors, à cause du traitement qui redresse les hauteurs.
Autre leçon, sur l'outil : sur la photo de 2024, une machine ordinaire du même parc est lue et acceptée alors que ses pales ne se voient pas.

**L'Espagne et la Basse-Saxe n'ont pas été lues.** Leurs photos publiques n'ont que 7 et 4 dates environ là où nous avons regardé : trop peu pour les 10 dates demandées.

## Essai 15, résultat : le laser wallon

**Critère 27 manqué de peu.** Les deux relevés donnent une tache sur 296 vignettes sur 500, mais la règle n'en garde que 70, et 16 écarts seulement une fois exigés trois voisines d'accord. Avec 15 machines de plus, la pente passe de 0,31 à 0,28, et l'intervalle touche encore zéro (−0,03 à 0,55).
Le modèle d'altitude est trop grossier : les pales s'y mêlent à la nacelle. Les points bruts du laser feraient mieux ; ils ne sont pas essayés ici.

## Essai 16, résultat : la machine de Wallonie sur Google Earth

**Critère 28 : rien n'est tranché.** Deux dates utiles seulement, pour quatre demandées (`scripts/88_google_earth.py`, `results/google_earth_bilan.json`). Lecture à l'aveugle par Claude dans Chrome, sur l'ordinateur du responsable : sept dates, cinq machines.

| Date | Machine 5, face aux machines 3, 4 et 6 | |
|---|---|---|
| 1er mai 2024 | **+10°** | compte |
| 13 août 2025 | **+20°** | compte, de justesse : les trois autres sont à 30° les unes des autres, la limite |
| 21 mai 2020 | | écartée : les trois autres sont à 70° les unes des autres |
| 4 mai 2023 | | écartée : la machine 4 est lue à l'opposé des autres |
| 29 et 30 septembre, 1er octobre 2015 | | machine 5 absente de l'image |

- **Les deux dates vont dans le sens attendu**, celui de nos photos (+10° face à ces trois machines). Deux dates peuvent l'être par hasard une fois sur deux.
- **Le lecteur n'a pas inventé** : il a laissé vide la machine 5 en 2015. Nos photos la montrent à partir de 2016 seulement, ce qu'il ne savait pas.
- **Après coup, contre notre idée** : en 2023, si la machine 4 a été lue à l'envers, l'écart de la machine 5 serait de −5°.
- **Après coup aussi** : la machine 7 penche de nouveau de l'autre côté, de 10 et 30°.

## Essai 20 : les éoliennes arrêtées de France, vérifiées dans les dossiers de l'État

Écrit le 28 décembre 2026 à 16 h 56 UTC, avant de chercher. **Déjà vu** : les résultats de [`protocole_france.md`](protocole_france.md), donc Santilly et Saint-Georges-sur-Arnon, et les 13 machines disparues. Ces deux machines et ces 13 ne comptent pas ici. **Pas vu** : ce que donne la règle ci-dessous, ni les dossiers des autres parcs.

**Le but.** Montrer un défaut que l'image a vu, et qu'un document officiel confirme. Ce n'est pas un mauvais alignement : c'est une machine qui ne suit plus le vent.

**Les lectures** sont celles déjà publiées (`results/france_lectures.csv.gz`), sans rien relire. La direction du parc et son accord (80 %) sont ceux de `eolien offsets`.

**Une machine est candidate** si elle a été lue à moins de 20° de son parc à trois dates au moins (elle existe, et sa position est bonne), et si l'un des deux cas se présente :

- **bloquée** : à deux dates ou plus, espacées d'au moins 30 jours, elle est à plus de 30° de son parc ; ces directions tiennent dans ± 10° ; aucune lecture acceptée entre les deux n'en sort ; le parc a tourné de plus de 40° entre deux de ces dates. C'est le critère 5 de France avec deux dates au lieu de trois ;
- **de travers, puis absente** : à une date elle est à plus de 30° de son parc, et à la date suivante, moins de 24 mois après, l'outil répond « pas d'éolienne » pendant que 80 % de ses voisines déjà lues, quatre au moins, sont vues.

**Le hasard** : à chaque date, les lectures sont redistribuées au sort entre les machines du même parc, 200 fois, et le même tri est refait.

**L'œil** : deux images par candidate, la machine et sa plus proche voisine lue, tournées d'un angle tiré au sort et mélangées, sans nom ni date. Bloquée est **confirmée à l'œil** si les deux directions lues à l'œil sont à moins de 20° l'une de l'autre, une fois remises au nord, et si la voisine a tourné de plus de 30°. De travers puis absente : la direction est à moins de 20° de celle de l'outil, et l'œil ne voit pas de rotor sur la seconde image. S'il y a plus de 40 candidates, les 40 qui ont le plus de dates, puis le plus grand virage du parc.

**Les dossiers** : tous les documents et rapports d'inspection publics (Géorisques) des parcs éoliens à moins de 5 km. Une candidate est **appuyée** si un document dit qu'une machine de ce parc a été arrêtée, endommagée ou en panne entre 12 mois avant la première date et 12 mois après la dernière. Elle est **établie** si le document désigne cette machine-là : position officielle à moins de 150 m. **Témoin** : autant de machines tirées au sort dans d'autres parcs, avec les mêmes périodes, et la même recherche.

| Critère | Tenu si |
|---|---|
| 35. Un nouvel exemple | une candidate au moins, confirmée à l'œil, est établie par un document |
| 36. Les dossiers confirment plus que le hasard | la part appuyée est plus grande chez les candidates confirmées à l'œil que chez les témoins (test exact, moins de 5 %) |
| 37. Des accidents vers l'outil | parmi les arrêtés de mesures d'urgence de ces parcs, de juillet 2013 à décembre 2025, absents de la liste des 32 accidents déjà utilisée, où une machine est tombée, a brûlé ou a perdu une pale : une machine manque sur une image des 18 mois suivants plus souvent que sur celles des 18 mois d'avant (test exact apparié, moins de 5 %). Moins de dix accidents jugeables : non mesuré |

**Limites connues d'avance.** Un arrêt pour entretien ne laisse souvent aucun document public : une candidate sans document n'est pas une erreur. Un document sans position ne désigne pas la machine. Avec deux dates seulement, deux lectures fausses peuvent se ressembler : c'est ce que mesurent le hasard et l'œil.

## Essai 21 : des dossiers de l'État vers les images

Écrit le 28 décembre 2026 à 17 h 33 UTC, avant d'ouvrir ces documents. C'est l'essai 20 à l'envers : on part de ce que l'État a écrit, et on regarde si l'image le montrait. **Déjà vu, et ne compte pas** : Santilly, Saint-Georges-sur-Arnon, Greneville-en-Beauce, les 13 machines disparues, les 32 accidents de la base ARIA, les huit accidents de `data/accidents_georisques.csv`, et les cas cités dans l'essai 20 (Rehaincourt, Francheville, Murat-sur-Vèbre).

**Les documents** : tous les rapports d'inspection, mises en demeure et leurs levées, arrêtés de mesures d'urgence, conservatoires ou d'évaluation des parcs éoliens à moins de 5 km des 589 parcs suivis (`results/georisques_documents.csv.gz`). Un scan est lu par reconnaissance de caractères, 20 pages au plus. Les autres arrêtés (autorisations, prescriptions) ne sont pas lus : ils disent les règles, rarement une panne.

**Les phrases** : celles qui parlent d'une éolienne à l'arrêt, en panne, brûlée, tombée, cassée ou démontée. Une phrase présente dans trois documents ou plus est du texte de loi : elle est retirée. Les autres sont lues une à une.

**La liste des cas officiels** (`data/etats_georisques.csv`) est écrite et poussée **avant** de la croiser avec les lectures d'images. Un cas dit le parc, l'éolienne si elle est nommée, ce qui est arrivé, les dates et le document. Deux sortes :

- **accident** : une éolienne a brûlé, est tombée, a perdu une pale ou un gros morceau de pale, avec sa date, de juillet 2013 à décembre 2025 ;
- **arrêt long** : une éolienne nommée, ou tout le parc, est restée arrêtée au moins 60 jours, avec un début et une fin, ou deux dates où elle est dite arrêtée sans remise en marche entre les deux. Un démontage pour remplacer le parc n'est pas un arrêt. Un arrêt la nuit ou en saison, pour les oiseaux ou les chauves-souris, non plus.

**Sur les images**, sans rien relire :

- un accident est **vu** si une machine déjà lue manque dans le parc sur une image des 18 mois suivants (même calcul que `scripts/82_known_accidents.py`). Témoin : les 18 mois d'avant ;
- un arrêt est **vu** si une machine concernée est lue à deux dates de la période, espacées d'au moins 30 jours, dans des directions à moins de 20° l'une de l'autre, alors que la référence a tourné de plus de 40°. La référence est la direction moyenne des machines non concernées à moins de 30 km, sur la même prise de vue : trois au moins, d'accord à 0,8. Témoin : les mêmes machines, deux dates hors de la période.

**Une paire par machine pour le critère 40** : pendant l'arrêt, la paire de dates où la référence a le plus tourné ; hors de l'arrêt, celle où elle a tourné de la quantité la plus proche. Le test exact porte sur les machines où l'une des deux paires est « même direction » et pas l'autre. Quand tout un parc est arrêté, une machine tirée au sort compte pour lui. (Précisé à 17 h 36 UTC, avant d'ouvrir les documents.)

**L'œil** : chaque cas vu et désigné est contrôlé à l'aveugle, vignettes tournées au sort et mélangées à autant de vignettes de machines voisines.

**Un cas désigne la machine** si le document donne une position officielle à moins de 150 m, ou si toutes les éoliennes du parc sont concernées.

| Critère | Tenu si |
|---|---|
| 38. Deux nouveaux exemples | deux cas au moins, dans deux parcs différents, sont vus par l'outil, confirmés à l'œil, et le document désigne la machine |
| 39. Les accidents se voient | une machine manque après plus souvent qu'avant (test exact apparié, moins de 5 %), sur dix accidents jugeables au moins ; sinon : non mesuré |
| 40. Les arrêts longs se voient | la part de paires « même direction » est plus grande pendant l'arrêt que hors de l'arrêt (test exact, moins de 5 %), sur dix machines jugeables au moins, comptées une fois chacune ; sinon : non mesuré |

**La liste, écrite avant de regarder les images** (`data/etats_georisques.csv`, 28 décembre 2026) : 16 accidents nouveaux, dont 10 dans des parcs suivis ; 18 arrêts longs, dont 10 où une éolienne au moins est située. Les autres sont gardés dans la liste, sans mesure.

- **Lecture réelle** : 2 771 phrases ont été gardées par le filtre. Un second tri par mots en a retenu 746, lues par l'IA ; les autres ne l'ont pas été une à une. Une recherche à part (« arrêté depuis… », « jusqu'en… ») a porté sur tous les textes : elle a retrouvé l'arrêt du Causse d'Aumelas, que la règle des trois documents avait écarté.
- **Dates prudentes** : « de juin 2024 à février 2025 » devient du 30 juin 2024 au 1er février 2025.
- **Positions** : elles viennent des arrêtés publiés, ou du point officiel du parc quand toutes ses éoliennes sont concernées. Aumelas : 31 éoliennes d'après l'État, 31 dans notre liste.
- **Doutes notés d'avance** : à Auchay-sur-Vendée, le redémarrage était « progressif » ; ce cas ne compte pas comme désigné. À Bernagues, le parc était déjà arrêté le jour par périodes depuis 2020 : le témoin hors période peut donc être faussé. À Roussas (Claves), le feu est resté en bas des mâts.
- **Écartés** : arrêts de jour pour les oiseaux, parcs arrêtés pour être remplacés (Léhaucourt, Lislet, Omissy, Fiennes, Salses-le-Château), arrêts sans fin connue (Anoux, Amanty, Fresnes-en-Saulnois, Derval, Fitou), départ de feu éteint dans une armoire (Tigny-Noyelle), petit morceau de pale (Peux-et-Couffouleux), accidents de 2026.
- **Déjà certain** : avec 10 cas situés de chaque sorte, dont plusieurs dans le même parc, les critères 39 et 40 ont peu de chances d'être mesurables. Le critère 38 reste ouvert.

**Limites connues d'avance.** Une seule image satellite par an : beaucoup d'arrêts tomberont entre deux images. Une éolienne en panne peut rester libre de tourner avec le vent : un arrêt non vu n'est pas une erreur de lecture. Les rapports ne sont publics que depuis 2022.

## Essai 22 : une éolienne arrêtée, vue sur une seule image

Écrit le 28 décembre 2026 à 18 h 07 UTC, **après** avoir vu les lectures de l'essai 21, mais avant d'ouvrir les images et avant le calcul du critère 42.

**Ce qui est déjà vu.** L'essai 21 demandait deux images pendant l'arrêt : il n'y en a presque jamais deux. Sur une seule image, trois éoliennes nommées par l'État ne regardent pas comme leurs voisines :

| Éolienne | Image | Lue à | Ses voisines |
|---|---|---|---|
| Beaucaire n° 3, arrêtée du 13 février au 23 avril 2024 | 21 mars 2024 | 172° | 24 à 32° |
| Beaucaire n° 5, pale tombée le 11 février 2024 | 21 mars 2024 | 303° | 24 à 32° |
| Framerville E15, nacelle brûlée le 22 mars 2024 | 24 juin 2024 | 289° | 29 à 65° |

**Une machine de travers** : elle est lue à plus de 40° de la moyenne des autres machines de son parc, sur la même prise de vue ; ces autres sont trois au moins, d'accord à 0,8.

**L'œil** : les trois machines et leurs voisines, sur ces images, tournées au sort, sans nom, mélangées à des vignettes d'autres parcs. Une machine est confirmée si l'œil la lit à moins de 20° de l'outil, et à plus de 40° de la moyenne des voisines lues à l'œil (deux au moins, d'accord entre elles à moins de 30°).

**Des parcs que nous n'avons pas regardés ainsi** : les accidents de la base ARIA et de `data/accidents_georisques.csv`, dans les parcs suivis. Pour chacun, la première image datée après l'accident et la dernière avant, à 18 mois au plus. On compare la part de machines de travers. Une image dont on ne connaît que l'année ne compte pas. Les dix accidents nouveaux de l'essai 21 ne comptent pas : leurs lectures sont déjà vues.

| Critère | Tenu si |
|---|---|
| 41. Deux exemples établis | deux éoliennes au moins, dans deux parcs, confirmées à l'œil et désignées par l'État (position officielle à moins de 150 m) |
| 42. Pas un hasard | sur les autres parcs accidentés, la part de machines de travers est plus grande après qu'avant (test exact des signes, d'un seul côté, moins de 5 %), dix parcs jugeables au moins ; sinon : non mesuré |

**Le critère 41 est jugé sur des cas choisis parce qu'ils étaient frappants.** Il établit des exemples, pas une fréquence. Seul le 42 dit si c'est la règle ou l'exception.

## Essai 23 : les suspectes du Chili et du Brésil sur Google Earth

Écrit le 28 décembre 2026 à 18 h 35 UTC, avant toute lecture. Demandé par le responsable. Ce sont les deux seules machines sur 342 à remplir la règle stricte de CBERS-4A (`docs/solutions.md`, solution 1). Google Earth montre d'autres satellites, plus fins.

- **Déjà vu** : les lectures de CBERS-4A. Avec les voisines et le calcul ci-dessous, la machine du Chili (−22,88479 ; −68,96099) y est à −14,8° en médiane, du même côté 18 fois sur 19. Celle du Brésil (−30,27080 ; −50,79615) est à +8,4° seulement, 11 fois sur 13. **Le Chili est donc la cible principale** ; au Brésil, le critère a des chances d'être manqué même si l'écart existe.
- **Machines** : chacune avec ses quatre plus proches voisines, sous des lettres tirées au sort. Clé, à ne pas donner au lecteur : `data/google_earth_cle_sud.csv`.
- **Écart** : sa direction moins la direction médiane des voisines lues. Une date compte si trois voisines au moins sont à 20° ou moins de cette médiane, et si la machine est lue avec « oui ». Seules les lectures « oui » servent. Un écart de plus de 45° ne compte pas. Deux dates à moins de trois jours l'une de l'autre comptent pour une.

43. **Chili** : cinq dates au moins, une médiane de −8° ou plus loin de zéro, du même côté sur 80 % des dates. Démenti si la médiane est au-dessus de −3° avec cinq dates. Sinon, rien n'est tranché.
44. **Brésil** : pareil, dans l'autre sens (+8° et +3°).

**Si le critère est tenu**, la machine devient notre exemple d'éolienne durablement tournée autrement que ses voisines, trouvée par l'image et revue par d'autres satellites. On ne dira pas pourquoi : rien n'aura été mesuré au sol. Un relief ou un sillage peut aussi tourner une machine.

Messages donnés au lecteur, tels quels, chacun dans une conversation neuve qui n'a pas lu le dépôt. Chili :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de cinq éoliennes à plusieurs dates. Regarde seulement, ne télécharge rien.

A : https://earth.google.com/web/@-22.887611,-68.954967,2437a,300d,35y,0h,0t,0r
B : https://earth.google.com/web/@-22.884789,-68.960987,2432a,300d,35y,0h,0t,0r
C : https://earth.google.com/web/@-22.879960,-68.961075,2458a,300d,35y,0h,0t,0r
D : https://earth.google.com/web/@-22.888773,-68.968090,2417a,300d,35y,0h,0t,0r
E : https://earth.google.com/web/@-22.892820,-68.955044,2443a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Commence par la liste des dates où les éoliennes se voient. Prends-les toutes, dix si possible, cinq au moins. Pour chaque date, regarde les cinq éoliennes de A à E avant de passer à la date suivante.
3. Vérifie à chaque fois que la date affichée est la bonne : Google Earth peut la changer quand on se déplace. Note la date complète (jour, mois, année).
4. Zoome assez pour bien voir la nacelle, le petit bloc blanc allongé en haut du mât. Les pales sont à un bout de ce bloc. Note vers où regarde le rotor : l'angle qui va de l'arrière de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Donne-le à 5° près.
5. Ne prends pas le mât ni l'ombre pour la nacelle. Si tu hésites entre deux sens opposés, écris « non » dans la dernière colonne.
6. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les cinq réponses pareilles : c'est leurs différences qui m'intéressent. Ne cherche rien d'autre sur ces éoliennes.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

Brésil :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de cinq éoliennes à plusieurs dates. Regarde seulement, ne télécharge rien.

F : https://earth.google.com/web/@-30.267679,-50.795605,1a,300d,35y,0h,0t,0r
G : https://earth.google.com/web/@-30.264549,-50.795074,1a,300d,35y,0h,0t,0r
H : https://earth.google.com/web/@-30.273916,-50.796677,1a,300d,35y,0h,0t,0r
I : https://earth.google.com/web/@-30.270798,-50.796146,1a,300d,35y,0h,0t,0r
J : https://earth.google.com/web/@-30.277067,-50.797207,2a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Commence par la liste des dates où les éoliennes se voient. Prends-les toutes, dix si possible, cinq au moins. Pour chaque date, regarde les cinq éoliennes de F à J avant de passer à la date suivante.
3. Vérifie à chaque fois que la date affichée est la bonne : Google Earth peut la changer quand on se déplace. Note la date complète (jour, mois, année).
4. Zoome assez pour bien voir la nacelle, le petit bloc blanc allongé en haut du mât. Les pales sont à un bout de ce bloc. Note vers où regarde le rotor : l'angle qui va de l'arrière de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Donne-le à 5° près.
5. Ne prends pas le mât ni l'ombre pour la nacelle. Si tu hésites entre deux sens opposés, écris « non » dans la dernière colonne.
6. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les cinq réponses pareilles : c'est leurs différences qui m'intéressent. Ne cherche rien d'autre sur ces éoliennes.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

## Essai 24 : la machine du Brésil a-t-elle changé en 2021 ?

Écrit le 28 décembre 2026 à 20 h 08 UTC, **après** avoir jugé le critère 44 (démenti, résultat plus bas), mais avant de relire une seule image.

**Ce qui est déjà vu.** L'écart durable cherché n'existe pas. Mais, rangées par date, les deux séries montrent la même chose. L'écart est celui du critère 44, sans écarter les dates au-dessus de 45° (plafonnées à 60°) :

| | Jusqu'en juillet 2020 | Depuis mars 2021 |
|---|---|---|
| Google Earth, lu par Claude dans Chrome | −5, −10, +5, +5, −18, −5 | +60, +55, +22 |
| CBERS-4A, lu par l'outil | 0, −1, −1, +6 | +23, +40, +41, +51, +6, +3, +8, +17, +12, +38 |

La meilleure date de changement parmi toutes, avec des dates mélangées au sort : moins d'une chance sur 3 000. Pour ses quatre voisines, 41 à 92 %. C'est vu après coup, et les deux séries l'ont été ensemble.

**Ce qu'on fait.** Les images CBERS-4A sont relues à l'œil et à l'aveugle : la machine 5 et sa voisine n° 3, à toutes les dates où trois voisines au moins sont d'accord à 20° près. Vignettes sans date ni nom, mélangées et tournées au sort. Cinq de ces dates n'ont jamais été lues : l'outil y avait refusé la machine. L'écart est la lecture à l'œil moins la médiane des quatre autres machines, lues par l'outil.

45. **Le changement est dans l'image, pas dans l'outil** : pour la machine 5, la médiane depuis 2021 dépasse d'au moins 15° celle d'avant, et le test de rang exact, d'un seul côté, est sous 1 % ; pour la voisine, la différence des deux médianes est sous 10°. Trois dates lues avant et cinq après, au moins ; sinon : non mesuré.

**Limite.** Ce sont les mêmes images que l'outil : l'œil contrôle la lecture, il n'ajoute pas de date indépendante, sauf les cinq jamais lues. Aucune autre image libre et assez fine n'a été trouvée : celles que Maxar a publiées après les inondations de mai 2024 ne couvrent pas ce parc.

## Essai 25 : le reste de l'Amérique du Sud, à la recherche d'un autre exemple

Écrit le 28 décembre 2026 à 20 h 19 UTC, avant de lire un seul de ces parcs.

- **Parcs** : comme à l'essai 7, les cases de 4 km avec au moins 8 machines jamais lues, mais vues au moins **14** jours par CBERS-4A au lieu de 20. Cela fait 86 parcs et 1 117 machines (`scripts/96_cbers_rest.py`). En dessous de 14 jours, trop peu de machines auraient dix dates lisibles.
- **Lecture** : la même qu'aux essais 3 et 7.

46. **Au moins une machine remplit la règle stricte de l'essai 3** : dix dates, 10° d'écart au parc et à ses deux plus proches voisines, du même côté sur 85 % des dates, au rotor comme à l'ombre, par vent d'est comme par vent d'ouest. **Et** elle garde 7° ou plus, du même côté, dans chaque moitié de ses dates.

Une machine retenue ne sera qu'une **suspecte**. Elle deviendrait un exemple si d'autres images la confirment, avec la règle du critère 43. L'essai 23 l'a montré : sur deux suspectes, une seule l'a été. La règle des deux moitiés n'aurait d'ailleurs pas écarté celle du Brésil. On publie aussi le nombre de suspectes que le hasard donnerait.

### Essai 25, résultat : aucune autre machine mal tournée

Les 86 parcs sont lus sans échec : 1 108 machines ont au moins une lecture, 869 en ont dix nettes ou plus, dans 78 parcs (`results/cbers_reste_lectures.csv`, `results/cbers_reste_bilan.json`).

**Critère 46 : manqué.** Aucune machine ne remplit la règle de l'essai 3, même sans la condition des deux moitiés. Le hasard seul en donnerait 0,42.

Cela ne dit pas que les 869 sont bien réglées : la règle ne voit que les écarts de 10° ou plus, avec du vent des deux côtés. L'éolienne du Chili reste le seul exemple trouvé par ce satellite.

## Essai 26, résultat : l'éolienne d'Allemagne est retrouvée

**Critère 47 : tenu, nettement.** Neuf dates utiles, **+17,5° en médiane, neuf fois sur neuf à droite de ses voisines** (`scripts/100_british_farms.py allemagne`, `scripts/88_google_earth.py`, `results/google_earth_allemagne_bilan.json`). Il fallait cinq dates, +8° et 80 %. Lecture par l'outil livré, sans réglage.

| Date | Les quatre voisines regardent vers | La machine, face à elles |
|---|---|---|
| 2007 (jour inconnu) | 206° | 0° |
| 30 septembre 2013 | 108° | +10° |
| 4 octobre 2014 | 116° | +21° |
| 5 octobre 2018 | 92° | +28° |
| 24 mars 2020 | 105° | +13° |
| 25 mars 2020 | 88° | +31° |
| 20 avril 2020 | 96° | +22° |
| 8 mars 2026 | 119° | +15° |
| 11 août 2026 | 73° | +18° |

**Ce que cela établit.** Une éolienne (50,93105 ; 6,27254) regarde 11 à 18° à droite de ses voisines, sur des images que l'outil n'avait jamais vues, prises par d'autres. L'essai 8 l'avait trouvée sur neuf photos néerlandaises de 2016 à 2025. C'est notre deuxième éolienne durablement mal tournée **trouvée par l'image et confirmée par d'autres images**, après celle du Chili, et la plus nette.

**Contrôles faits après coup :**

- **Par hasard**, en tirant une machine au sort à chaque date, on obtient un écart aussi grand moins d'une fois sur 10 000, et le critère passe 1,5 fois sur 100. La machine et le côté étaient annoncés d'avance.
- **À l'œil, par une IA qui connaissait la réponse** : les flèches de l'outil suivent bien les nacelles aux neuf dates.
- **Contre notre idée** : deux voisines penchent de l'autre côté, de −12° et −8° en médiane. Une partie de l'écart peut donc venir d'elles, ou d'un vent qui change d'une machine à l'autre. Face à ses deux voisines droites, prises une par une, l'écart médian n'est plus que de **+11 et +12°**, toujours à droite sauf en 2007. L'écart vrai est donc plutôt entre 11 et 18°.
- **Un seul côté du vent** : huit dates sur neuf sont par vent d'est. L'essai 8 a deux dates par vent de sud et de sud-ouest, à +30 et +33°.

**Ce que cela n'établit pas.** La cause, ni la perte d'énergie : personne n'a mesuré au sol. En 2007 l'écart était nul, mais une seule date ne prouve pas un changement.

## Essai 26 : la suspecte d'Allemagne sur Google Earth

Écrit le 28 décembre 2026 à 20 h 19 UTC. Le serveur des photos de Rhénanie-du-Nord-Westphalie coupe toujours la connexion (essai 10). On passe donc par Google Earth, comme pour le Chili.

- **Déjà vu** : les neuf photos de l'essai 8, où cette machine (50,93105 ; 6,27254) est tournée à droite de ses voisines, de façon irrégulière, entre −8 et +54° à l'œil.
- **Machines** : elle et ses quatre plus proches voisines, à moins de 380 m. Lettres K à O ; la clé est dans `data/google_earth_cle_sud.csv`, à ne pas donner au lecteur.
- **Calcul** : celui des critères 43 et 44. Une date est aussi écartée si toutes les machines lues y sont à moins de 10° d'une même photo de l'essai 8, prise la même année : ce serait la même photo.

47. **Allemagne** : cinq dates au moins, une médiane de +8° ou plus, du même côté sur 80 % des dates. Démenti si la médiane est sous +3° avec cinq dates. Sinon, rien n'est tranché.

**Changement de lecteur, écrit le 29 décembre 2026 à 00 h 10 UTC, avant d'ouvrir une image.** Le réseau est maintenant ouvert : les vues sont prises par la machine de calcul, sans passer par le responsable. Comme elle connaît la clé, un œil ne serait pas aveugle. C'est donc **l'outil livré (1.6.1)** qui lit, sans réglage, avec l'heure tirée de l'ombre des mâts comme à l'essai 29. Une seule vue par date montre les cinq machines. Le calcul et le critère 47 ne changent pas ; une lecture refusée par l'outil compte comme « non lue ».

Message prévu au départ, finalement non utilisé :

```
Ouvre Google Earth dans le navigateur : https://earth.google.com/web/
Je veux connaître la direction de cinq éoliennes à plusieurs dates. Regarde seulement, ne télécharge rien.

K : https://earth.google.com/web/@50.932110,6.268593,100a,300d,35y,0h,0t,0r
L : https://earth.google.com/web/@50.931053,6.272537,100a,300d,35y,0h,0t,0r
M : https://earth.google.com/web/@50.933708,6.275612,100a,300d,35y,0h,0t,0r
N : https://earth.google.com/web/@50.929401,6.275072,100a,300d,35y,0h,0t,0r
O : https://earth.google.com/web/@50.934441,6.272330,100a,300d,35y,0h,0t,0r

1. Affiche les images historiques (icône d'horloge, ou menu Affichage). Garde le nord en haut et la vue bien à la verticale.
2. Commence par la liste des dates où les éoliennes se voient. Prends-les toutes, dix si possible, cinq au moins. Pour chaque date, regarde les cinq éoliennes de K à O avant de passer à la date suivante.
3. Vérifie à chaque fois que la date affichée est la bonne : Google Earth peut la changer quand on se déplace. Note la date complète (jour, mois, année).
4. Zoome assez pour bien voir la nacelle, le petit bloc blanc allongé en haut du mât. Les pales sont à un bout de ce bloc. Note vers où regarde le rotor : l'angle qui va de l'arrière de la nacelle vers les pales. 0 = haut de l'écran (nord), 90 = droite (est), 180 = bas, 270 = gauche. Donne-le à 5° près.
5. Ne prends pas le mât ni l'ombre pour la nacelle. Si tu hésites entre deux sens opposés, écris « non » dans la dernière colonne.
6. Si on ne voit pas la machine, laisse vide. N'invente rien, et ne cherche pas à rendre les cinq réponses pareilles : c'est leurs différences qui m'intéressent. Ne cherche rien d'autre sur ces éoliennes.

Donne-moi à la fin un seul tableau CSV, une ligne par date et par éolienne :
date,source écrite en bas de l'écran,lettre,direction,sur (oui/non)
```

## Essai 27 : prouver un défaut de réglage par la production publique, au Danemark

Écrit le 28 décembre 2026 à 20 h 52 UTC, avant de chercher le moindre saut. Déjà vu, et rien d'autre : le nombre de machines, et la variation d'un mois à l'autre (4 % en valeur courante).

**L'idée.** Le terrain ne change pas d'un coup. Si une machine de travers se redresse au moment où sa production remonte, c'est que son réglage a été corrigé. L'État danois publie la production mensuelle de chaque éolienne mesurée seule : aucun exploitant n'est nécessaire.

**Première étape, sans image** (`scripts/97_danish_power.py`) :

- **Machines** : 500 kW ou plus, au moins 40 mois mesurés depuis janvier 2023, dans des groupes d'au moins 4 du même modèle, à moins de 700 m l'une de l'autre.
- **Mesure** : production du mois face à la médiane des autres du groupe. Un mois où la machine fait moins de 60 % de son niveau habituel est une panne : écarté.
- **Saut** : la date qui sépare le mieux un avant et un après, 10 mois au moins de chaque côté, saison déduite. Le hasard est imité en retirant les restes par blocs de six mois.

48. **Au moins cinq machines sautent de 4 % ou plus vers le haut**, avec 5 % de fausses découvertes au plus sur toutes les machines.

Un saut de production a bien d'autres causes : pale réparée, bridage pour le bruit, arbres coupés, compteur. **Il ne prouve rien seul.**

**Seconde étape, avec les photos aériennes danoises.** Elle demande une clé, au nom du responsable. Sa règle est plus bas.

### Essai 27, résultat de la première étape

**Critère 48 : tenu.** Sur 526 machines jugées, en 85 groupes, 39 montent d'un coup de 4 % ou plus face à leurs voisines, et 50 descendent (`results/danemark_sauts.csv`, `results/danemark_bilan.json`). Il fallait cinq hausses.

- **La méthode voit surtout les gros défauts** : elle retrouve 13 % des sauts ajoutés de 3 %, 36 % de ceux de 5 %, 64 % de ceux de 8 %. Un défaut de 10° coûte 3 à 5 % : on en manquera plus de la moitié.
- **Beaucoup de ces hausses ont sans doute une autre cause.** Elles vont de 5 à 31 %, et les plus fortes dépassent ce que coûte un défaut de 15°. Dans cinq groupes, deux ou trois machines montent le même mois ou à deux mois près : cela fait penser à un bridage levé.
- **Ce n'est donc pas une liste de défauts**, mais une liste d'endroits où regarder les photos.

### Essai 27, seconde étape : les machines qui sautent étaient-elles de travers ?

Écrit le 28 décembre 2026 à 21 h 06 UTC. **Déjà vu** : les dates des photos, et les photos de huit groupes sans aucun saut (36 machines), qui ont servi à mettre la lecture au point et ne seront pas jugées. **Pas encore vu** : aucune photo d'un groupe où une machine saute.

**Les photos.** Skråfoto, du service public danois : 2017, 2019, 2021, 2023 et 2025, à 10 cm, datées à la seconde, avec l'angle exact de l'appareil. On garde celles prises presque à la verticale (moins de 25°), trois au plus par machine et par année. L'outil lit chaque machine sans savoir si elle saute.

**Ce que la mise au point a montré.** Deux photos prises à quelques secondes d'écart donnent la même direction, à 2° près en valeur courante. Mais deux voisines saines diffèrent déjà de 6,5° à un instant donné : **une seule photo ne prouve rien**, il faut plusieurs années.

**La mesure** (`scripts/98_danish_photos.py`) : écart de chaque machine à la médiane d'au moins trois voisines photographiées à moins de 15 minutes. Plus de 45° : machine à l'arrêt ou mal lue, écartée. « Avant » est la médiane des années qui précèdent le saut (deux au moins), « après » celle des années qui suivent. Les machines des mêmes groupes sans saut retenu servent de témoins ; elles sont traitées pareil, avec leur propre meilleure date.

49. **En moyenne, les machines qui sautent bougent dans le sens attendu** : plus droites après une hausse, plus de travers après une baisse. Avance sur les témoins, tirée au hasard 5 000 fois : 5 % au plus.
50. **Au moins une machine est un défaut corrigé, montré deux fois** : hausse de production ; avant, 8° ou plus de travers, du même côté toutes les années sauf une au plus, sur trois années au moins ; après, 4° au plus ; changement plus grand que chez 95 % des témoins. Puis confirmée à l'œil, sur des vignettes mélangées à des témoins. Le nombre de témoins qui passent la même règle est publié à côté.

**Ce que cela prouverait.** Le terrain n'a pas changé : image et production qui se corrigent ensemble désignent un réglage. Sans document de l'exploitant, cela reste l'explication la plus solide, pas un aveu. **Faiblesse connue d'avance** : il n'y a le plus souvent qu'une année de photos après le saut, celle de 2025.

### Essai 27, résultat de la seconde étape : aucun défaut corrigé trouvé au Danemark

289 machines ouvertes, 3 685 vues lues, 88 % nettement (`results/danemark_photos.csv`, `results/danemark_photos_bilan.json`). 118 machines ont assez d'années pour être jugées : 15 en hausse, 22 en baisse, 81 témoins.

- **Critère 49 : manqué.** Les machines qui sautent ne bougent pas plus que les autres dans le sens attendu : 0,6° d'avance, un tirage au hasard fait aussi bien 29 fois sur 100.
- **Critère 50 : manqué.** Aucune machine ne remplit la règle, aucun témoin non plus. Il n'y avait donc rien à confirmer à l'œil.

**Ce que cela veut dire.** Les hausses de production trouvées à la première étape ont, pour la plupart, une autre cause qu'un gros défaut d'alignement. Un défaut de quelques degrés passerait inaperçu : le changement d'un témoin atteint 21° une fois sur vingt, avec une seule année de photos après le saut.

**Regardé après coup**, donc sans valeur de preuve :

- **La lecture est très fine sur ces photos** : 1 534 paires prises à moins de 30 secondes d'écart donnent la même direction à 1,7° près en valeur courante, 4,7° neuf fois sur dix. Cela mesure la constance de l'outil, pas sa justesse.
- **L'écart d'une machine à ses voisines ne se répète pas** d'une année à l'autre (corrélation 0,01). Il vient presque entièrement du vent du moment. **Une machine vue de travers sur une seule date ne dit donc rien de son réglage.**
- **Six machines sur 171 sont de travers du même côté toutes les années**, de 8° ou plus. Le hasard en donne 2,8 en moyenne, et six ou plus une fois sur dix-sept : pas assez pour en montrer une.

## Essai 28 : les Pays-Bas à fond, combien d'éoliennes sont mal réglées ?

Demandé par le responsable : un seul pays, fait proprement, avec assez d'erreurs trouvées pour appliquer ensuite la méthode ailleurs. Écrit le 28 décembre 2026 à 22 h 26 UTC, avant de lire le pays.

**Pourquoi les Pays-Bas.** Terrain plat, 2 860 éoliennes à terre dans notre liste, dont 2 341 ont au moins trois voisines à moins de 1 500 m. Et surtout deux sources ouvertes jamais utilisées ici (`basisdata.nl`) :

- **Quatre relevés laser** : AHN3 (2014 à 2020), AHN4 (2020 à 2022), AHN5 (2023 à 2025) et AHN6 (depuis 2025, incomplet). Chaque point a son heure. Ils donnent la direction du rotor sans photo et sans notre outil.
- **Les photos aériennes une par une** (CC BY 4.0) : printemps 2024, 2025 et 2026 à 8 cm, étés 2024 et 2025 à 25 cm. La plupart sont datées à la seconde, avec la position et l'angle de l'appareil. Fini le défaut des mosaïques de l'essai 8, où deux voisines pouvaient venir de deux moments différents.

**Déjà vu, donc sans valeur de preuve à lui seul** : les photos annuelles de l'essai 8 et une partie de l'AHN4. Jamais lus : AHN3, AHN5, AHN6 et les photos une par une. Parcs de mise au point, hors jugement : les quatre de l'essai 8, plus les cases 032_128, 040_145 et 039_119, tirées au sort.

**Mesure.** L'écart d'une machine est sa direction moins la médiane d'au moins trois voisines, à moins de 2 500 m, vues à moins de 15 minutes (dans la même série annuelle pour les mosaïques). Une valeur par machine, par jour et par source. Le jour ne compte pas si moins de 80 % des voisines sont à moins de 20° de leur médiane, ou si l'écart dépasse 45° : la machine est alors arrêtée ou mal lue.

**Étape A, compter.** Pour chaque machine, on multiplie son écart un jour en photo par son écart un autre jour au laser. En moyenne, ce produit donne le carré de l'écart durable : le vent du moment et les erreurs propres à chaque appareil s'annulent. On en tire la part des machines à plus de 5, 8 et 10° de leurs voisines, en supposant une répartition en cloche, puis une répartition à bords plus larges.

51. **Des écarts durables existent et se mesurent.** L'intervalle à 95 % de ce produit (parcs tirés au sort) est au-dessus de zéro. Le même calcul entre une machine et sa plus proche voisine donne moins de la moitié : sinon, c'est le vent local.

**Étape B, nommer.** Les photos désignent, le laser juge.

- **Désignée** : 8 jours de photo au moins ; médiane de 7° ou plus ; du même côté 80 % des jours ; encore 5° ou plus face à chacune de ses deux plus proches voisines, et les jours sans machine en amont (trois au moins).
- **Confirmée** : 2 jours de laser au moins, médiane de 5° ou plus, du même côté. **Démentie** : médiane sous 2°, ou de l'autre côté. Entre les deux, ou avec un seul jour : non tranchée.

52. **Le laser confirme les désignées, pas les autres.** Parmi celles qu'il peut juger, au moins 60 % sont confirmées. Parmi les machines droites en photo (médiane sous 2°), au plus 15 % passent la même barre, d'un côté ou de l'autre.
53. **Il y a assez d'exemples** : au moins dix machines confirmées.

**Règle corrigée à 22 h 35 UTC**, pendant la lecture du laser mais avant d'avoir regardé un seul résultat du pays. J'ai essayé le jugement sur des données inventées (`scripts/99_netherlands.py simuler`, `results/pays_bas_simulation.json`), avec 7° de bruit par lecture :

- Le comptage est juste. Il donne zéro quand il n'y a rien, et le contrôle par la plus proche voisine reconnaît le vent local.
- Nommer est plus dur. Sur 27 machines faussées de 12° cachées dans le pays, dont 15 réparées en 2021, 9 sont désignées, mêlées à 26 autres qui n'ont que de petits écarts. (Chiffres de la dernière version, avec les réparations de l'étape D ; sans réparation, 14 et 35.) Avec ce bruit, le critère 52 serait manqué : il ne peut être tenu que si les lectures réelles sont plus régulières. Il n'est pas assoupli pour autant.

Deux changements. Au critère 52, les machines droites se comptent **d'un seul côté** (la moitié de celles qui passent d'un côté ou de l'autre), car une désignée n'est confirmée que d'un seul côté : la première écriture doublait le hasard. C'est plus facile à tenir. Au critère 53, les dix machines se comptent **une fois retirées** celles que le hasard confirmerait. C'est plus dur.

**Étape D, ajoutée à 22 h 53 UTC : les écarts qui disparaissent.** Demandé par le responsable : un mauvais réglage trouvé et prouvé. Ajoutée pendant les lectures, sans avoir regardé un résultat du pays. Une machine de travers pendant des années, puis droite, ne s'explique ni par le terrain ni par une position de voisine : ils n'ont pas bougé.

- **Réparée en photo** : il existe une année qui sépare ses jours de photo en deux groupes d'au moins 4 jours ; avant, médiane de 7° ou plus, du même côté 80 % des jours ; après, médiane de 3° au plus. Si plusieurs années conviennent, on prend celle où la baisse est la plus forte.
- **Prouvée par le laser** : au moins un jour avant, médiane de 5° ou plus du même côté ; au moins un jour après, médiane de 3° au plus de ce côté. Les relevés AHN3 sans date sont antérieurs à 2020 : ils ne comptent que si le changement est de 2020 ou plus tard.

54. **Au moins une machine réparée est prouvée par le laser, au-delà du hasard.** Première écriture trop lâche, corrigée à 22 h 57 UTC, toujours sans résultat du pays : sur des données inventées sans aucun défaut, elle « prouvait » 11 machines. La règle ajoute donc un seuil sur la netteté du changement (écart entre les deux moyennes, divisé par son incertitude). On mélange 100 fois les dates de chaque machine, et on prend le plus bas seuil où le hasard ne prouve en moyenne que 0,05 machine dans tout le pays. Une moyenne d'au moins 3° avant le changement est aussi demandée. Refait sur les données inventées : plus aucune fausse preuve, mais aucune des 15 vraies réparations n'est prouvée non plus avec 7° de bruit. Il faudra des lectures plus régulières, ou un défaut plus gros.

Même alors, on aura prouvé un écart durable qui a pris fin, pas lu le rapport de maintenance.

**Étape C, sans critère** : combien de jours faut-il ailleurs ? On refait l'étape B avec 3, 5, 8, 12 et 16 jours, pour savoir ce que la méthode trouverait dans un pays moins bien photographié.

**Ce que cela ne dira pas.** L'écart est mesuré face aux voisines, pas face au vent. Un parc entier mal réglé de la même façon ne se voit pas. La cause reste inconnue : mauvais réglage, girouette décalée, ou écart voulu par l'exploitant. Si les écarts sont rares ou petits, on le publiera : le taux est utile même s'il est bas.

### Essai 28, résultat

Calculé le 29 décembre 2026 (`results/pays_bas_bilan.json`). 2 860 machines, 13 460 écarts : 1 712 machines vues au laser (2 jours en médiane), 1 954 en photo (4 jours).

| Critère | Demandé | Mesuré | |
|---|---|---|---|
| 51. Des écarts durables existent | au-dessus de zéro ; deux fois moins avec la plus proche voisine | 5,0 [3,7 ; 6,2] ; 1,2 avec la voisine | **tenu** |
| 52. Le laser confirme les désignées | 60 % ; 15 % au plus chez les droites | quatre désignées, deux jugeables, **les deux démenties** ; 10 % chez les droites | **manqué** |
| 53. Dix machines confirmées | dix | aucune | **manqué** |
| 54. Une réparation prouvée | une | aucune, sur 26 changements vus en photo | **manqué** |

**Un gros écart est très rare aux Pays-Bas.** L'écart durable d'une machine à ses voisines est de 2,2° (écart-type). Selon la forme supposée de la répartition :

| Écart durable | Part des machines | Au plus |
|---|---|---|
| plus de 5° | 3 % environ | 5 % |
| plus de 8° | moins de 1 % | 1 % |
| plus de 10° | 0 à 0,3 % | 0,5 %, soit 14 machines dans tout le pays |

Voilà pourquoi la chasse ne ramène rien ici : il n'y a presque rien à trouver, et chaque machine n'a que quelques dates. Ce taux ne dit rien d'un parc entier mal réglé de la même façon, comme à Penmanshiel (essai 30).

**Une erreur corrigée après le premier jugement.** Au premier passage, les photos annuelles de l'essai 8 n'entraient pas dans le calcul : le script cherchait le statut « accepte » au lieu de « ok », et des numéros de machine changés depuis. Aucune machine n'avait alors huit jours de photo, et les critères 52 à 54 étaient manqués faute de dates. Corrigé (machines rapprochées à moins de 30 m), puis rejugé avec la même règle. Les quatre verdicts sont les mêmes ; ce sont les chiffres d'après la correction qui sont donnés ici.

**Après coup : dix-sept machines penchent du même côté en photo et au laser** (`suspectes`, `results/pays_bas_suspectes.csv`). C'est tentant, et ce n'est pas une trouvaille :

- le pur hasard en donnerait 2 ; mais les petits écarts ordinaires entre voisines, mesurés au critère 51, en donneraient déjà **14** ;
- la meilleure des dix-sept (52,362125 ; 5,332885) est à +18° en photo et +14° au laser sur 12 jours. Sur les quatre photos datées à la seconde, elle change de côté : +10, **−10**, +13 et +24° face aux machines à moins de 2 500 m.

![La meilleure suspecte et ses voisines sur quatre dates : à droite d'elles le 1er septembre 2024, le 13 mai 2025 et le 22 mars 2026, à gauche le 20 mars 2025](pays_bas_exemple.jpg)

*Fait par `scripts/104_dutch_example.py`. Photos : Beeldmateriaal Nederland, CC BY 4.0.* Je n'avais d'abord mis que les deux dates favorables : l'image était très convaincante, et trompeuse.

**Étape C** : avec 3 jours de photo, 35 machines désignées, 4 confirmées et 9 démenties ; avec 5 jours, 19, 2 et 5 ; avec 8 jours, 4, 0 et 2. Moins de dates donne plus de noms, pas de meilleurs. (Ces nombres sont des moyennes de tirages, arrondies.)

## Essai 29 : quarante et une éoliennes britanniques, l'image face aux capteurs

Écrit le 28 décembre 2026 à 23 h 12 UTC, **avant de lire une direction et avant d'ouvrir les capteurs**. Déjà regardé : de petites vues par date, pour savoir quelles images existent et si les machines s'y voient.

**La question.** L'outil trouve-t-il une machine mal réglée avec l'image seule, et les capteurs lui donnent-ils raison ?

| Parc | Machines | Dates retenues, toutes pendant les années de capteurs |
|---|---|---|
| Kelmarsh (Angleterre) | 6 | 13 septembre 2016 (une partie des machines), 8 avril 2017, 5 avril 2018, 31 mai 2020, 15 juin 2022, 2 janvier 2025 si les capteurs vont jusque-là |
| Penmanshiel (Écosse) | 14 | 11 octobre 2019, 19 avril 2021, 25 février 2022, 15 mai 2024 |
| Hill of Towie (Écosse) | 21 | 25 juin 2018, 9 avril 2019, 30 mai 2020, 13 septembre 2021, 12 juillet et 11 août 2022, 12 mai 2025 ; pour la partie est, les dates que Google Earth y montre |

- **Images** : Google Earth, une vue par parc et par date, une vingtaine en tout, pour la recherche et hors usage commercial. Seules les directions lues sont publiées. Une date est écartée, avant lecture, si les machines ne s'y voient pas nettement ou si l'image est un collage de deux jours.
- **Lecture** : l'outil livré (1.6.1), sans réglage. Google ne donne que le jour : l'heure vient de la direction de l'ombre des mâts, comme à l'essai 12. Lectures et heures sont publiées avant d'ouvrir les capteurs.
- **Capteurs** : direction de la nacelle et puissance toutes les 10 minutes, CC BY 4.0. Le nord de chaque nacelle est calé sans image, par les sillages (`scripts/33_north_by_wakes.py`). Une machine qui a tourné de plus de 2° autour de l'heure de l'image est écartée.
- **Défaut par la puissance** : la méthode de l'essai 13, sans image et sans nord, sur les six mois qui entourent chaque date.

55. **L'image dit vrai.** Au moins 60 lectures acceptées et comparables. Écart médian à la nacelle de 5° au plus, 80 % à moins de 10°, et 2 % au plus à l'envers.
56. **L'image seule trouve un mauvais réglage, et la puissance le prouve.** Désignée : au moins 3 dates, écart médian de 5° ou plus face aux autres machines du parc vues sur la même image, du même côté à toutes les dates sauf une au plus. Prouvée : la puissance donne un défaut du même côté, d'au moins 3°, dont l'intervalle à 95 % ne contient pas zéro. Il en faut au moins une, et au moins la moitié des désignées doivent être prouvées.
57. **Une machine droite est vraiment droite.** Parmi celles vues à 3 dates ou plus avec un écart médian sous 2°, la puissance donne moins de 3° de défaut dans 80 % des cas.

**Ce qui peut manquer.** Rien ne dit qu'une de ces 41 machines ait été mal réglée. Si la puissance n'en montre aucune à 5° ou plus, le critère 56 est manqué faute de défaut à trouver, et on l'écrira ainsi. À Hill of Towie, des machines ont été tournées exprès début 2026, mais aucune image de cette période n'a été vue.

### Essai 29 : les suspectes, nommées avant d'ouvrir les capteurs

Écrit le 28 décembre 2026 à 23 h 58 UTC. **Aucun fichier de capteurs n'a encore été téléchargé.** 22 captures, 16 dates de parc, 217 vues de machines, 210 lectures acceptées par l'outil (`results/britanniques_lectures.csv`).

| Désignée par l'image seule | Dates | Écart au parc, médiane | Écarts, date par date |
|---|---|---|---|
| Hill of Towie, T12 | 4 | **+13,9°** | +15, +2, +16, +13 |
| Kelmarsh, KWF6 | 4 | +10,0° | +15, +5, −34, +17 |
| Kelmarsh, KWF5 | 5 | −8,5° | −11, −30, −8, +18, −6 |
| Hill of Towie, T01 | 6 | −7,9° | −10, −6, −10, 0, −4, −10 |
| Penmanshiel, T06 | 4 | +7,8° | +4, +7, +10, +9 |
| Hill of Towie, T07 | 6 | −6,8° | −124, −6, −6, −2, −23, −7 |
| Hill of Towie, T11 | 6 | +6,2° | +14, +8, +5, +2, +19, +5 |
| Penmanshiel, T08 | 4 | −5,4° | −2, −19, −9, +6 |

Droites (critère 57) : 18 machines, colonne `droite` de `results/britanniques_designees.csv`.

**Dates écartées avant lecture.** Hill of Towie, 13 septembre 2021 : Google y remontre l'image du 30 mai 2020. Kelmarsh, 5 avril 2018 : une machine (KWF6) est sur la couture de deux jours, elle seule est écartée.

**Ce que la règle ne précisait pas, fixé maintenant :**

- **Heure** : une seule direction d'ombre par image, commune à toutes les machines du parc (`results/britanniques_heures.csv`). Machine par machine, c'était trop bruité. Réglage choisi sur l'accord des ombres entre elles. Erreur attendue : moins de 10 minutes. « Autour de l'heure » veut donc dire 10 minutes avant et après.
- **Puissance** : pour chaque machine, un seul défaut ajusté sur l'ensemble des périodes de six mois centrées sur ses dates d'image. Intervalle par tirage de semaines entières.
- **Le relief peut désigner à tort.** À Hill of Towie, le vent change de direction d'une machine à l'autre. La puissance, elle, ne dépend pas du relief : c'est elle qui tranche.

### Essai 29, résultat

Calculé le 29 décembre 2026. Tableaux : `results/britanniques_nord.csv`, `_puissance.csv`, `_ecarts.csv`, `_bilan.json`.

| Critère | Demandé | Mesuré | |
|---|---|---|---|
| 55. L'image dit vrai | 60 lectures, 5° au plus en médiane, 80 % à moins de 10° | 32 lectures, 4,5°, 72 % ; aucune à l'envers | **manqué** |
| 56. L'image trouve, la puissance prouve | au moins une, et la moitié des huit | une sur huit : Penmanshiel T08 | **manqué** |
| 57. Une machine droite est droite | 80 % sous 3° de défaut | 3 sur 18 | **manqué** |

**Les huit suspectes, une par une.** « Face à sa nacelle » : l'image comparée à la nacelle calée par les sillages, au même moment.

| Machine | L'image, face au parc | L'image, face à sa nacelle | La puissance | Verdict |
|---|---|---|---|---|
| Hill of Towie T12 | +13,9° | −1° (1 date) | +0,7°* | démentie : la nacelle montre le même écart, c'est le vent sur la colline |
| Hill of Towie T01 | −7,9° | −1° (4) | +0,3°* | démentie, même raison |
| Hill of Towie T07 | −6,8° | −4° (5) | +0,4°* | démentie en grande partie |
| Hill of Towie T11 | +6,2° | +2° (2) | +0,6°* | démentie |
| Kelmarsh KWF6 | +10,0° | −1° (2) | +0,5° [−0,6 ; +1,4] | démentie |
| Kelmarsh KWF5 | −8,5° | −4° (1) | −1,2° [−2,0 ; −0,6] | bon côté, mais petit |
| Penmanshiel T06 | +7,8° | −8° (2) | −3,1° [−3,9 ; −2,0] | démentie : elle est à gauche, pas à droite |
| Penmanshiel T08 | −5,4° | −16° (1) | **−4,6° [−5,9 ; −3,4]** | **prouvée, au sens de la règle** |

\* Limite de 15° au lieu de 2°, et valeur sous-estimée d'un facteur 2 à 4 : voir plus bas.

**T08 n'est pas le bel exemple qu'il paraît.** Elle est bien tournée de 4 à 5° à gauche du vent. Mais ses treize voisines aussi, ou presque. L'image l'a désignée parce qu'elle s'écartait de 5° de ses voisines, alors que la puissance ne trouve qu'un degré de différence. La chance y est pour beaucoup. La vraie découverte est ailleurs : tout le parc penche (essai 30).

**Pourquoi l'image se trompe de suspectes.** Quatre à sept dates ne suffisent pas, et le vent n'a pas la même direction d'un bout à l'autre d'un parc. À Hill of Towie, sur une colline, une nacelle bien réglée peut regarder à 10 ou 15° de ses voisines.

**Ce qui n'a pas marché dans la règle elle-même, et ce qui a été changé après :**

- *Nacelle immobile à 2° près* : à Hill of Towie, les extrêmes enregistrés sont bruités, et cette limite n'y garde que 5 % des relevés. Les défauts calculés n'y ont alors aucun sens (intervalles de plus de 30°), d'où le critère 57 manqué. Avec une limite de 15°, choisie après avoir vu cet échec mais avant toute comparaison aux images, 16 machines droites sur 18 sont sous 3°. Les verdicts des huit suspectes ne changent pas.
- *La girouette de Hill of Towie est affaiblie.* Pour 1° lu, la nacelle tourne ensuite de 2,5° (0,9° dans les deux autres parcs). Un défaut y est donc sous-estimé, d'un facteur 2 à 4. On peut y exclure un gros défaut, pas un petit.
- *Heure des images* : avec les nacelles qui ont tourné de 20° au plus, il reste 109 lectures, à 3,5° en médiane, 85 % à moins de 10°, aucune à l'envers. À Hill of Towie seul, l'écart moyen est de −0,2°. C'est la plus grande mesure de l'outil face à de vrais capteurs, mais elle est faite après coup, et le calage par les sillages peut lui-même être faux de 4° (essai 30).
- *Nord des nacelles* : un arrêt de quelques jours était pris pour un changement de nord. Corrigé avant de comparer aux images.

## Essai 30 : à Penmanshiel, tout le parc regarde-t-il à gauche du vent ?

Écrit le 29 décembre 2026 à 00 h 42 UTC, **avant d'ouvrir les années dont il parle**.

**Ce qui a été vu.** L'essai 29 cherchait une machine différente de ses voisines. Il a montré autre chose, qu'il ne cherchait pas : à Penmanshiel, les 14 machines regardent à gauche du vent. Deux mesures indépendantes le disent.

- **La puissance**, sans image : de −2 à −4,6° selon la machine, sur les 14, pour 2019, 2021 et 2022.
- **L'image**, face à la nacelle calée par les sillages : −10° en médiane, 23 lectures sur 23 du même côté.

Dans les deux autres parcs, les mêmes calculs donnent presque zéro. Mais c'est une découverte faite après coup. Elle ne vaut que si elle se retrouve sur des données jamais ouvertes.

**Encore fermé** : Penmanshiel en 2016, 2017, 2018, 2020, 2023 et 2024 (de 2024, seul le nombre de lignes d'un fichier a été vu) ; Kelmarsh en 2019, 2021 et 2023. L'image du 15 mai 2024 est lue et publiée depuis le 28 décembre, mais n'a pas été comparée aux capteurs.

**Mesure** : `scripts/101_farm_sensors.py`, sans changement. Puissance sur l'année entière, une valeur par machine et par année. Une année sans girouette, ou avec moins de six machines, ne compte pas. Pour l'image, la nacelle a tourné de 20° au plus autour de l'heure (la limite de 2° de l'essai 29 ne garde presque rien).

58. **Le défaut se retrouve à Penmanshiel.** Chaque année nouvelle, la médiane des machines est à −2° ou moins, et au moins 80 % des valeurs de toutes ces années sont négatives.
59. **Il ne vient pas de la méthode.** À Kelmarsh, mêmes capteurs et même constructeur, la médiane de chaque année nouvelle reste entre −1,5 et +1,5°.
60. **L'image le voit aussi.** Le 15 mai 2024, la médiane des écarts entre l'image et la nacelle calée est à −3° ou moins, sur trois machines au moins (seules cinq ont des capteurs ce jour-là).

**Une troisième mesure, ajoutée à 02 h 20 UTC.** Les années fermées ont été ouvertes entre-temps (critères 58 et 59). En cherchant une preuve qui ne dépende ni de l'image ni de la puissance, j'ai trouvé que le laser public d'Écosse (phase 3, `srsp-open-data`, Open Government Licence) couvre les 14 machines. Aucun point n'est encore téléchargé, sa date n'est pas connue. Le laser mesure la direction réelle du rotor, à l'heure exacte, sans vue de biais.

61. **Le laser le voit aussi.** Direction du rotor au laser (lecture et filtres des essais laser précédents, sans réglage) moins nacelle calée par les sillages, au même moment, nacelle tournée de 20° au plus : médiane de −2° ou moins, au moins 80 % des machines à gauche, sur cinq machines au moins. Si un laser public de Kelmarsh est lisible pendant ses années de capteurs, sa médiane doit rester entre −2 et +2°. Moins de cinq machines, ou un relevé sans date ou hors des années de capteurs : non jugé.

Si une année revient près de zéro, le critère 58 est manqué, mais on cherchera la date du changement : une correction faite par l'exploitant serait la meilleure des preuves.

**Limite connue.** Une image vue de biais peut décaler toutes ses lectures du même côté : les machines d'une même image ne sont pas des preuves séparées. Il y a trois images à Penmanshiel, pas 23.

### Essai 30, résultat : oui, 3 à 4° à gauche du vent, depuis 2017

Calculé le 29 décembre 2026 (`results/britanniques_annees.csv`, `_annees_bilan.json`).

| Critère | Demandé | Mesuré | |
|---|---|---|---|
| 58. Le défaut se retrouve à Penmanshiel | −2° ou moins chaque année nouvelle ; 80 % des valeurs à gauche | −1,7 (2016), −3,5 (2017), −3,1 (2018), −3,9 (2020), −3,9 (2023) ; **70 valeurs sur 70 à gauche** | **manqué de peu**, à cause de 2016 |
| 59. Rien au parc témoin | entre −1,5 et +1,5° | 0,0 (2019), +0,2 (2021), −0,5 (2023) | **tenu** |
| 60. L'image le voit aussi | −3° ou moins, trois machines | −9,9° (+2, −10 et −10°) | **tenu**, sur trois machines seulement |
| 61. Le laser le voit aussi | −2° ou moins ; témoin entre −2 et +2° | vol fait du 16 au 23 mai 2016, avant le premier relevé des capteurs (2 juin) ; témoin à −4,4° | **non jugé** |

![Défaut par la puissance, de 2016 à 2024 : Penmanshiel reste 3 à 4° à gauche du vent, Kelmarsh reste autour de zéro](penmanshiel_defaut.png)

**Ce qui est prouvé.** Les machines de Penmanshiel produisent le plus quand leur girouette marque 3 à 4° d'écart. Elles travaillent donc de travers, toutes du même côté. La règle a été écrite avant d'ouvrir cinq années entières, et les cinq penchent du même côté. La même méthode ne trouve rien à Kelmarsh. En 2016, année de la mise en service, le défaut est plus petit et le critère est manqué pour 0,3°. En 2024, cinq machines seulement ont des capteurs : −2,8 à −6,9°.

**Ce que l'image ajoute.** Sur ses quatre images, Penmanshiel est à −9,1° de ses nacelles calées en moyenne, contre −2,1° pour les neuf images des deux autres parcs. Si les images étaient distribuées au hasard entre les parcs, on verrait cela moins d'une fois sur cent (calculé après coup).

**Ce que le laser de Kelmarsh a corrigé.** Le 30 novembre 2018, un laser public y montre les rotors à 4,4° à gauche des nacelles calées (quatre machines), alors que la puissance n'y voit aucun défaut. **Le calage par les sillages est donc faux d'environ 4°.** Des 9 à 10° que montre l'image à Penmanshiel, 5 à 6 seulement seraient un vrai défaut. C'est plus proche des 3 à 4° de la puissance, mais la correction repose sur un seul jour.

**Ce qui n'est pas prouvé.**

- **L'image seule n'a pas trouvé ce défaut.** Il a fallu les capteurs. Un parc tourné tout entier du même côté est invisible pour `eolien offsets`, qui compare une machine à ses voisines.
- **La cause est inconnue** : girouette mal posée, réglage voulu par l'exploitant, ou vent dévié par la nacelle. Kelmarsh a le même constructeur, mais un autre modèle, la MM92. Voir « La cause », ci-dessous.
- La perte est petite : moins de 1 % de la production pour 3 à 4°.

### Essai 30, la cause : pas de raison publique

Cherché le 29 décembre 2026, à la demande du responsable. **Aucun document public ne dit que ce décalage est voulu, ni ne l'explique.** Ce qui existe :

- **L'exploitant, Cubico, a lui-même donné ces deux parcs pour un concours public** sur les défauts fixes d'alignement ([WeDoWind](https://www.wedowind.ch/blog/ode-space-static-yaw-misalignment-challenge), octobre 2023, avec le laboratoire américain NREL). Il demandait l'angle de chaque machine et l'énergie perdue. Aucun résultat officiel trouvé.
- **La cause la plus probable est la girouette.** Elle est derrière le rotor, qui fait tourner l'air. Son erreur de pose et cette rotation donnent un décalage fixe, corrigé d'habitude par un réglage ([Rott et al., 2023](https://wes.copernicus.org/articles/8/1755/2023/)). Un réglage incomplet donnerait ce qu'on voit : toutes les machines du même côté. **C'est une hypothèse.**
- **Un indice** : La Haute Borne, notre autre défaut prouvé, a le même modèle de machine, la Senvion MM82, et penchait aussi à gauche. Son défaut a disparu à l'automne 2014 : il pouvait donc se régler. Kelmarsh, le parc témoin à zéro, a des MM92. Deux parcs ne suffisent pas pour accuser un modèle.
- **Un choix de l'exploitant**, pour user moins les machines ou dévier leur sillage, reste possible. Rien ne l'indique.

**Une autre étude voit le contraire, et nous avons cherché pourquoi.** [Un projet public](https://github.com/petertrung-eaglys/maintenance-twin-wind) trouve aussi les 14 machines décalées toutes du même côté, mais de 2 à 9° **à droite**. Il connaît le vent par l'anémomètre de chaque machine, placé derrière le rotor. Refait en plus simple sur nos fichiers (`scripts/107_anemometer_check.py`, `results/britanniques_controles.csv`, médianes par année de 2017 à 2023) :

| Calcul | Penmanshiel | Kelmarsh, témoin |
|---|---|---|
| Anémomètre de la machine | +5,1 à +7,3° | **+14,9 à +25,0°, impossible** |
| Puissance des deux voisines, rangé par direction de nacelle | −5,4 à −4,1° | −1,4 à +0,3° |
| Idem, rangé par direction du vent | −5,6 à −4,2° | −1,0 à +0,1° |
| Puissance de toutes les machines | −3,0 à −2,1° | −0,7 à +0,1° |
| Idem, sillages compris | −2,7 à −2,3° | −0,6 à +0,1° |
| Puissances et relief inventés, sans défaut | −0,4 à +0,1° | +0,1 à +0,6° |
| Puissances et relief inventés, défaut de −3,5° | −3,8 à −3,4° | −3,4 à −2,8° |

L'anémomètre se trompe donc, et ce projet le soupçonnait pour Kelmarsh. Sans lui, **le côté tient** : au moins 97 valeurs sur 98 à gauche dans chaque calcul. **La taille est moins sûre qu'on ne l'écrivait** : 3 à 4° avec la règle écrite d'avance (six voisines), 2 à 5,6° selon les voisines. Un calcul plus grossier, une machine à la fois face à la moyenne des autres, ne donne que 0,3 à 1,2°, toujours à gauche (médianes de 2018 et 2021, essai rapide qui n'est pas dans le dépôt) ; pourquoi si peu n'est pas compris. La girouette exagère aussi parfois les écarts : l'angle réel peut être plus petit. Ces contrôles sont faits après coup.

## Essai 31 : un parc de 134 éoliennes, combien sont mal alignées ?

Écrit le 29 décembre 2026 à 02 h 58 UTC, **avant d'ouvrir une mesure**. Déjà regardé : la notice, le nom des colonnes et le plan du parc.

**Pourquoi.** Les capteurs publics d'un parc sont la seule piste qui ait prouvé un défaut (essais 13 et 30). SDWPF en donne 134 d'un coup, dix fois plus que les autres : un parc chinois, de janvier 2020 à décembre 2021, avec puissance, girouette et nacelle toutes les 10 minutes ([Zhou et al., 2024](https://www.nature.com/articles/s41597-024-03427-5)). Le lieu est tenu secret : **aucune image n'est possible**. L'essai dit combien de machines sont mal alignées dans un vrai parc, pas si l'image les verrait.

**Mesure** (`scripts/105_large_farm.py`). La méthode de l'essai 13, étendue : chaque machine est comparée à ses huit plus proches voisines, à moins de 1 500 m. Son défaut est l'angle de girouette où elle produit le plus, moins celui où elle travaille en moyenne. Seulement entre 150 et 1 200 kW, pales à 3° au plus, nacelle qui n'a pas tourné de plus de 5° d'un relevé à l'autre. Le sens (droite ou gauche) vient de la façon dont la nacelle suit sa girouette.

Sur un parc inventé (`results/grand_parc_simulation.json`), la méthode retrouve douze défauts de 3 à 12°, avec 0,2° d'erreur médiane, et n'accuse aucune machine droite.

62. **Le défaut appartient à la machine.** Calculé à part en 2020 et en 2021, il se répète : corrélation d'au moins 0,7 entre les 134 machines, écart médian de 1,5° au plus.
63. **Il y a au moins dix machines mal alignées**, en plus de ce que le hasard donnerait. Retenue : 4° ou plus sur les deux ans ; 3° ou plus du même côté chaque année, à lui seul ; intervalle à 95 % sans zéro chaque année. Hasard : les machines de 2021 sont mélangées, 500 fois.
64. **Il ne vient pas d'une voisine.** Refait avec deux moitiés différentes des voisines, le défaut reste à 3° ou plus du même côté dans les deux cas, pour au moins 80 % des machines retenues.

**Ce qui peut fausser.** Les sillages ne sont pas retirés : les machines sont à 480 m l'une de l'autre, presque toutes les directions seraient exclues. Une girouette affaiblie donnerait des défauts trop petits, comme à Hill of Towie. La cause d'un défaut restera inconnue, et rien n'aura été mesuré au sol.

### Essai 31, résultat : le critère principal est manqué, mais neuf machines restent de travers dix-huit mois

Calculé le 29 décembre 2026 (`results/grand_parc_machines.csv`, `_bilan.json`).

| Critère | Demandé | Mesuré | |
|---|---|---|---|
| 62. Le défaut se répète de 2020 à 2021 | corrélation 0,7 ; écart médian 1,5° | 0,42 ; 4,2° | **manqué** |
| 63. Dix machines de plus que le hasard | dix | 30 retenues, 15 attendues par hasard, soit 15 de plus | **tenu, mais fragile** : la moitié des 30 sont dues au hasard |
| 64. Pas la faute d'une voisine | 80 % | 100 % | **tenu** |

Avec le critère 62 manqué, **ces trente machines ne sont pas une liste de défauts prouvés**.

**Pourquoi il est manqué (après coup).** Refait trimestre par trimestre (`trimestres`, `results/grand_parc_trimestres.csv`) : au premier semestre 2020, une partie des relevés est à 30 minutes, et l'effet de la girouette sur la puissance y est quatre à six fois plus faible. Les défauts calculés n'y ont pas de sens (jusqu'à 155°). Depuis juillet 2020, il est normal, et le défaut se répète d'un trimestre au suivant : corrélation de 0,47 au début, 0,88 à la fin.

**Neuf machines sont à 3° ou plus du même côté pendant les six trimestres, de juillet 2020 à décembre 2021.** En mélangeant les machines, on en attend 0,07.

| Machine | Défaut, médiane des six trimestres | Du plus petit au plus grand |
|---|---|---|
| 78 | **12° à droite du vent** | 11 à 16° |
| 111 | 11° à droite | 8 à 14° |
| 45 | 8° à droite | 4 à 27° |
| 117 | 8° à droite | 5 à 9° |
| 7 | 7° à droite | 4 à 8° |
| 104 | 5° à gauche | 4 à 8° |
| 127 | 4° à gauche | 4 à 6° |
| 120 | 13° à droite | 5 à 28° |
| 92 | 22° à droite | 6 à 35° |

**C'est un indice fort, pas une preuve** : la règle « six trimestres » a été choisie après avoir vu les chiffres. Il ne reste pas de données fermées pour la vérifier sur ce parc.

- Au-delà d'une dizaine de degrés, la valeur est prolongée hors de ce que la girouette montre vraiment (3° d'écart-type) : retenir « beaucoup », pas « 22° ».
- Les sillages et le relief, propres à chaque emplacement, peuvent compter pour une partie. La cause est inconnue.
- Le lieu est secret : on ne peut ni montrer ces machines, ni dire si l'image les verrait.

## Essai 32 : deux autres parcs, en Grèce et en Irlande du Nord

Demandé par le responsable. Écrit le 29 décembre 2026 à 08 h 11 UTC, **avant d'ouvrir une mesure**. Déjà regardé : les notices, le nom des colonnes, les dates, le plan du parc irlandais et le rapport de pose du laser.

- **Un parc grec** ([Zenodo 14546480](https://zenodo.org/records/14546480), CC BY 4.0) : dix machines, puissance, girouette et nacelle toutes les 10 minutes, de janvier à juin 2020. Le lieu n'est pas donné : pas d'image possible.
- **Altahullion**, Irlande du Nord ([Zenodo 19948235](https://zenodo.org/records/19948235), CC BY 4.0) : sept machines à capteurs, de septembre 2025 à février 2026. Une seule, T11, a une girouette publiée. Mais **un laser posé au sol**, à 130 m d'elle, mesure le vent à hauteur de moyeu. C'est la première fois qu'on peut chercher un défaut sans croire la girouette.

**Mesure** (`scripts/106_two_farms.py`). Méthode et filtres de l'essai 31, puissances ramenées à 1 500 kW ; toutes les machines du parc sont comparées deux à deux. En Grèce, les relevés où le réseau bride la production sont écartés. En Irlande, l'angle au vent vient du laser (48 m ; moyeu à 49 m) moins la nacelle. Les directions où le laser est dans le sillage d'une machine à moins de 400 m sont écartées ; il en reste un tiers.

**Vu sur un parc inventé** (`results/deux_parcs_simulation.json`) : si le vent du laser diffère de celui des machines, calculer tout le parc d'un coup accuse à tort des machines droites. Chaque machine est donc jugée seule. Plus aucune droite n'est accusée, mais les défauts sont grossis, jusqu'à quatre fois : **le laser donne le côté, pas la taille**. Pour la même raison, il ne servira pas à juger le parc entier.

Un défaut **compte** s'il est de 3° ou plus, du même côté dans les deux moitiés de la période, sans zéro dans l'intervalle à 95 % de chacune. Un **parc entier** penche si sa médiane est à 2° ou plus dans chaque moitié, avec 80 % des machines du même côté.

65. **Grèce, le défaut se répète** : entre janvier à mars et avril à juin, écart médian de 1,5° au plus.
66. **Grèce, il y a un défaut** : au moins une machine, ou le parc entier.
67. **Irlande, le laser et la girouette disent la même chose** pour T11 : tous deux sous 3°, ou tous deux à 3° ou plus du même côté.
68. **Irlande, il y a un défaut** : au moins une machine sur sept, au laser.

**Ce qui peut manquer.** Rien ne dit que ces parcs aient un défaut. Six mois, dont un tiers des vents en Irlande, c'est peu : si les intervalles sont larges, on l'écrira.

### Essai 32, résultat : aucun défaut trouvé, et ces données ne permettaient pas d'en trouver

Mesuré le 29 décembre 2026 (`results/deux_parcs_bilan.json`, une ligne par machine dans `results/deux_parcs_machines.csv`).

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 65. Grèce, le défaut se répète | 1,5° au plus entre les deux moitiés | 11,1° | **manqué** |
| 66. Grèce, il y a un défaut | une machine ou le parc | aucun | **manqué** |
| 67. Irlande, laser et girouette d'accord | même verdict pour T11 | la girouette publiée est vide : sept relevés, tous à zéro | **non mesuré** |
| 68. Irlande, il y a un défaut | une machine sur sept | aucune sur six ; le fichier n'a la nacelle que de six machines | **manqué** |

**Cela ne veut pas dire que ces parcs sont bien réglés.** Les marges se comptent en dizaines de degrés pour presque toutes les machines : la mesure est aveugle.

**Trois anomalies vues après coup**, puis corrigées une seule fois (`results/deux_parcs_apres_coup.csv`) :

- en Irlande, les horloges des machines avancent de 10 minutes sur le laser, et deux d'entre elles (T15, T26) de 70 minutes jusqu'au passage à l'heure d'hiver. Le décalage se lit sur la vitesse du vent, sans regarder les défauts ;
- en Irlande encore, le nord de certaines nacelles bouge : il est recalé tous les 14 jours ;
- en Grèce, le nord de plusieurs nacelles saute de 35 à 140° pendant des semaines. Le vent du parc est alors pris à la médiane des nacelles, et chaque machine n'est comparée qu'aux quatre dont la puissance lui ressemble le plus.

**Rien ne change** : toujours aucune machine, mêmes critères manqués. Seules T11 (entre −0,3 et +4,4°) et T26 (entre −3,1 et +2,1°) ont alors une marge étroite. Aucun gros défaut ne s'y voit, sans que ce soit une preuve qu'elles sont droites.

**Pourquoi c'était impossible.** La méthode a besoin que la machine soit souvent un peu de travers, pour voir la puissance baisser de chaque côté.

| | Angle au vent, écart-type | Ce qu'un défaut de 5° change à la puissance | Écart ordinaire entre deux machines |
|---|---|---|---|
| Grèce, girouette | 1,7° | 0,7 % | 27 % |
| Irlande, laser, après correction | 4,0° | 1,7 % | 33 % |

Le signal est donc vingt à quarante fois plus petit que le bruit, et six mois ne suffisent pas à le faire sortir. Le parc inventé ne l'annonçait pas : ses angles variaient plus que ceux des vraies machines. **À faire avant de choisir un parc** : regarder d'abord cet écart-type et la longueur des relevés.

## Essai 33 : le calcul par la puissance retrouve-t-il un défaut imposé exprès ?

Écrit le 29 décembre 2026 à 9 h 19 UTC, avant d'ouvrir les périodes décalées. **Pourquoi** : Penmanshiel et La Haute Borne sont dits « prouvés » par ce calcul. Il n'a jamais été confronté à un défaut dont la taille est connue.

**Les données.** L'école suisse OST a décalé exprès son éolienne d'essai : rien de janvier au 2 juin 2025, puis 6°, puis 4°, puis 6° jusqu'en octobre ([Zenodo 17362783](https://zenodo.org/records/17362783), CC BY 4.0). Petite machine de 6 kW, une mesure par seconde.

**Le calcul** (`scripts/109_known_offset.py`) : moyennes de 30 secondes, vent de 2,5 à 5 m/s, pales pas encore tournées. À vent égal, à quel angle de girouette la machine produit-elle le plus ? Défaut : angle courant moins meilleur angle.

**Déjà vu** : les dates, le vent, et la période sans décalage, qui a servi au réglage. Le défaut y vaut −7,7°, de −6,8 à −9,6° selon le mois. Ce zéro décalé était attendu : sans voisine, il faut se fier à l'anémomètre de la nacelle, qui trompe ce calcul (essai 30). **On juge donc le changement, pas la valeur.** Pas encore vu : tout ce qui suit le 2 juin 2025.

69. **Les deux décalages sont retrouvés** : le défaut change de 4 ± 2° et de 6 ± 2° face à la période sans décalage, du même côté.
70. **Rien n'est inventé** : entre les deux moitiés de la période sans décalage, 2° de changement au plus.
71. **L'ordre est bon** : le changement à 6° est plus grand qu'à 4°.

**Ce que cela prouverait** : que le calcul donne la bonne taille quand un défaut apparaît. Pas que l'image le verrait : la machine n'enregistre pas la direction de sa nacelle.

### Essai 33, résultat : manqué, les décalages imposés ne se voient pas

| Période | Jours | Angle courant | Meilleur angle | Défaut | Change |
|---|---|---|---|---|---|
| sans décalage | 67 | −10,0° | −2,3° | −7,7° | |
| 4° imposés | 30 | −10,8° | −2,0° | −8,8° | −1,1° |
| 6° imposés | 44 | −9,5° | −2,6° | −7,0° | +0,7° |

- **Critère 69 : manqué.** Aucun des deux décalages n'est retrouvé, et les changements ne vont pas du même côté.
- **Critère 70 : tenu.** 1,1° entre les deux moitiés de la période sans décalage.
- **Critère 71 : manqué.** Le changement à 6° est plus petit qu'à 4° (`results/suisse_defaut_impose.json`).

**Regardé après coup.** Le décalage ne se voit nulle part : ni dans l'angle courant, ni dans le meilleur angle, ni dans la production à vent égal (9 % de moins à 4°, 2 % à 6°, dans le désordre). D'autres vents ou des moyennes de 5 minutes n'y changent rien. On ne sait pas si c'est notre calcul ou ces mesures qui sont en cause.

**Ce que cela change.** Ce calcul, sans voisine, ne doit pas servir de preuve. À Penmanshiel et à La Haute Borne, il compare des machines voisines, ce que cette éolienne seule ne permet pas de juger : ces cas tiennent, mais **la taille de leur défaut n'a jamais été vérifiée sur un défaut connu**.

## Essai 34 : au Danemark, combien d'alertes sont vraies ?

Écrit le 29 décembre 2026 à 9 h 24 UTC. **Pourquoi** : ailleurs, une alerte sur deux est fausse. Pour dire « on détecte les éoliennes en panne ou disparues », il faut huit alertes vraies sur dix, sur un lot jamais vu, avec une vérité qui ne vient pas de nous.

**Le lot.** Toutes les machines danoises à terre de 40 m de rotor ou plus que l'essai 27 n'a pas regardées : 2 973, dont 156 démontées depuis 2018. Photos aériennes de 2023 et 2025, trois au plus par machine et par année, **réduites à 50 cm avant lecture**, la finesse d'un satellite. La vérité : la production mensuelle et les dates de démontage publiées par l'État.

**Déjà vu** : les 289 machines de l'essai 27, qui ont servi au réglage et ne seront pas jugées. Avec 5 m/s de vent ou plus, trois alertes sur 382 : deux où l'outil confondait l'avant et l'arrière sur une photo, une vraie machine à l'arrêt, un camion de maintenance à son pied. D'où la règle « toutes les photos d'accord ». Du nouveau lot, seul le registre est connu, aucune photo.

**Les règles** (`scripts/110_danish_alerts.py`), sans choix à la main :

- **À l'arrêt** : deux photos au moins, toutes nettes et d'accord à 15° près ; vent de 5 m/s ou plus ; machine tournée à 60° ou plus du vent, et à 45° ou plus de ses voisines quand trois au moins sont photographiées dans le quart d'heure.
- **Disparue** : le registre donne une machine à cet endroit, et l'outil n'en voit aucune sur les photos de 2025 (deux au moins).

72. **Les alertes « à l'arrêt » sont bien lues** : huit sur dix au moins montrent une machine vraiment de travers du vent, à l'œil, vignettes mélangées à autant de témoins sans savoir lesquelles sont les alertes. C'est l'IA qui regarde, pas un humain.
73. **La production le confirme** : une perte de 20 % ou plus ce mois-là est au moins trois fois plus fréquente chez les alertes que chez les autres machines, hasard à 5 % au plus.
74. **Les alertes « disparue » sont vraies** : neuf sur dix au moins sont démontées d'après l'État à la date de la photo.
75. **Peu de disparues échappent** : neuf sur dix au moins des machines démontées avant 2025, sans remplaçante à moins de 100 m, donnent une alerte.

**Faiblesses connues d'avance.** Un arrêt de quelques heures ne se voit pas dans un total mensuel : le critère 73 ne confirmera que les longs arrêts. Une machine en panne peut rester face au vent : on publiera la part des machines sans production que l'image repère. Ces photos sont prises d'avion ; même réduites, elles restent plus propres qu'une image de satellite. Et « disparue » veut dire démontée ou détruite : l'image ne dit pas pourquoi.

### Essai 34, résultat : les machines à l'arrêt sont trouvées, la liste des disparues est fausse à moitié

2 971 machines, 16 380 photos, aucune erreur de lecture de fichier (`results/danemark_alertes_lectures.csv`, `results/danemark_alertes_bilan.json`).

**À l'arrêt : 51 alertes sur 2 912 cas jugeables, soit 50 machines, sur 28 jours différents.**

- **Critère 72 : tenu, 48 sur 48.** Les 48 alertes regardées sont vraiment de travers du vent, et aucun des 48 témoins. Les directions ont été écrites avant d'ouvrir la clé (`results/danemark_alertes_a_l_oeil.csv`). L'IA a regardé, pas un humain.
- **Critère 73 : tenu, 18 sur 22.** Pour 22 alertes, l'État publie la production de la machine seule. 18 perdent 20 % ou plus ce mois-là, et 15 en perdent 89 % ou plus. Chez les autres machines, c'est 79 sur 998 (8 %).
- **À l'inverse, l'image repère la moitié des machines sans aucune production ce mois-là : 12 sur 25.** Les 13 autres regardaient à peu près dans le vent.
- **Vu en passant** : une pale posée au sol au pied d'une machine (56,08706 ; 9,19193), dont la production est nulle ; trois pales couchées près d'une autre ; des véhicules garés au pied de plusieurs.

**Disparues : 226 alertes, 108 vraies.**

- **Critère 74 : manqué.** 48 %, pour 90 % demandés.
- **Critère 75 : tenu.** 99 des 103 machines démontées sont vues absentes.
- **Pourquoi, regardé après coup** : l'outil n'a pas inventé. 20 machines n'ont été construites qu'en 2026, après la photo : erreur de notre liste. Sur 24 autres tirées au sort, aucune éolienne n'est à l'endroit donné par le registre : ses coordonnées sont fausses, et 34 de ces machines produisent normalement ailleurs.
- **La bonne règle est donc « vue, puis absente ».** Sur ces photos, elle donne 27 alertes, dont 24 radiées, une radiée deux jours après la photo, une sans production, une fausse. Trouvé après coup : à rejuger sur des photos neuves, c'est l'essai 36.

## Essai 36 : « vue, puis absente », sur des photos neuves

Écrit le 29 décembre 2026 à 9 h 45 UTC, avant d'ouvrir une seule de ces photos. Même pays, mêmes machines que l'essai 34, mais les photos de **2017 et 2021**, à 50 cm. Machines en service au 1er janvier 2017.

**La règle** : l'outil voit la machine sur toutes les photos de 2017 et sur aucune de 2021, deux photos au moins chaque année.

79. **Les alertes sont vraies** : neuf sur dix au moins sont radiées du registre de l'État après la photo de 2017, et au plus six mois après celle de 2021.
80. **Peu échappent** : neuf sur dix au moins des machines vues en 2017, radiées avant la photo de 2021 et sans remplaçante à moins de 100 m, donnent une alerte.

### Essai 36, résultat : les deux critères manqués, de peu

2 808 machines photographiées les deux années, 2 701 vues en 2017, 101 alertes (`results/danemark_disparues.csv`, `results/danemark_alertes_bilan.json`).

- **Critère 79 : manqué d'une seule alerte.** 90 alertes sur 101 sont radiées dans les délais (89 %) ; il en fallait 91.
- **Critère 80 : manqué.** 85 des 100 machines démontées donnent une alerte ; il en fallait 90.

**Pourquoi : les 26 erreurs regardées une à une, après coup, sur les photos.**

| Les 11 fausses alertes | |
|---|---|
| Machine bien partie entre les deux photos : quatre fondations nues, que l'État ne radie que 14 mois plus tard, et deux emplacements devenus un chantier | 6 |
| Machine qui n'était déjà plus là en 2017, ou ombre d'une voisine prise pour elle | 4 |
| Machine toujours debout, que l'outil ne voit pas | 1 |

| Les 15 manquées | |
|---|---|
| Une nouvelle machine, plus grande, est déjà debout au même endroit : l'État ne la déclare en service que 5 à 7 mois après la photo | 7 |
| Machine radiée, mais encore debout | 3 |
| Vraie erreur de l'outil : une ombre voisine, ou rien, pris pour une machine | 5 |

**Ce que cela dit.** Compté sur les photos et non sur le registre, 96 alertes sur 101 sont vraies. Mais ce compte est fait après coup, par la même IA : il ne remplace pas les critères, qui restent manqués. Face au registre, une alerte « disparue » est vraie **neuf fois sur dix**, contre une sur deux avec la règle de l'essai 34.

## Essai 37 : la même règle, sur de vraies images satellite

Écrit le 29 décembre 2026 à 9 h 47 UTC. **Pourquoi** : l'essai 34 repose sur des photos d'avion. La promesse dit « depuis l'espace ».

**Le lot.** L'archive fMoW : des images de satellites américains à 0,3 à 1 m, prises de 2010 à 2017 dans 50 pays, sur des lieux que les réseaux livrés n'ont jamais appris. Lectures déjà faites pour la version 1.5, vent d'ERA5. Même règle que l'essai 34, sauf qu'il n'y a **qu'une image par machine**, donc rien pour vérifier que deux photos s'accordent : lecture nette, vent de 5 m/s ou plus, machine à 60° ou plus du vent.

**Déjà vu** : 984 cas jugeables, 40 alertes dans 12 pays. 21 avaient été annotées à l'aveugle lors d'examens plus anciens : 20 sont vraiment à 45° ou plus du vent. **Pas encore vu** : les 19 autres.

81. **Huit alertes neuves sur dix au moins sont vraies**, soit 16 sur 19 : machine vraiment à 45° ou plus du vent, à l'œil, vignettes mélangées à autant de témoins (`scripts/112_satellite_stopped.py`). Une vignette illisible compte comme fausse.

**Faiblesses.** Pas de production publique ici : on prouve que la machine n'est pas face au vent, pas depuis quand ni pourquoi. Et le vent vient d'un modèle à mailles de 30 km : en montagne, il peut se tromper, et une machine bien réglée passerait pour arrêtée.

### Essai 37, résultat : la règle tient sur de vraies images satellite

**Critère 81 : tenu, 18 alertes neuves sur 19.** La dix-neuvième est illisible, le rotor se perd sur un sol blanc : elle compte comme fausse. Chez les 19 témoins, une machine est de travers du vent, en Argentine : l'outil l'avait lue à l'envers, c'est une alerte ratée (`results/satellite_arret_a_l_oeil.csv`, `results/satellite_arret_bilan.json`). L'IA a regardé, pas un humain.

Avec les 21 alertes annotées avant, 38 sur 40 sont vraiment à 45° ou plus du vent, dans 12 pays.

**Contrôle ajouté après coup : le vent du modèle se trompe-t-il ?** Quand trois autres machines au moins sont lues à moins de 20 km et à moins d'une heure, on compare l'alerte à leur direction médiane. C'est possible pour 16 alertes : **les 16 sont à 45° ou plus de leurs voisines, et 14 de ces 16 sont confirmées à l'œil**. Le vent n'y est donc pour rien. Pour les 24 autres, on ne peut pas trancher, et l'erreur existe : **six alertes regardent dans le même sens que deux autres machines lues au même moment**, trois en Nouvelle-Calédonie le 27 décembre 2014 et trois en Chine le 13 mars 2017. Là, c'est sans doute le vent du modèle qui se trompe, pas les machines. **Les alertes solides sont donc 14, pas 38.**

**Ce que cela prouve** : depuis un satellite, l'outil trouve des machines qui ne sont pas face au vent. **Ce que cela ne prouve pas** : qu'elles sont en panne. Un entretien, un arrêt demandé par le réseau ou un vent tombé localement donnent la même image. Seul l'essai 34 a une production en face, et il est fait sur des photos d'avion.

## Essai 38 : la commande « eolien stopped », telle qu'elle sera livrée

Écrit le 29 décembre 2026 à 10 h 16 UTC, code compris, avant de chercher une seule machine à l'arrêt sur ces photos. **Pourquoi** : la commande diffère des essais 34 et 37. Elle se contente d'une photo, et range ses alertes en trois verdicts, un tri ajouté après avoir vu les images satellite. Elle n'entrera dans une version que si cet essai est tenu.

**Le lot.** Les machines danoises de l'essai 36, sur les photos de **2017 et 2021** : une seule photo par machine et par année, la plus à la verticale, redressée au niveau du sol comme une orthophoto ordinaire et réduite à 50 cm. Chacune passe par `eolien run`, puis tous les résultats par `eolien stopped`, sans aucun réglage (`scripts/113_judge_stopped.py`).

**Déjà vu.** L'essai 36 a lu d'autres cadrages de ces photos, pour savoir si la machine était là, pas où elle regardait. Les 26 machines dont j'avais regardé les photos sont retirées, et ont servi à vérifier que le programme tourne. Ce sont les machines de l'essai 34, à d'autres années.

82. **Les alertes « de travers, sans doute à l'arrêt » sont vraies** : neuf sur dix au moins montrent un rotor à 45° ou plus du vent, à l'œil, vignettes mélangées à autant de témoins « pas d'alerte ». Soixante au plus, tirées au sort. Une vignette illisible compte comme fausse. Avec moins de vingt alertes, l'essai ne prouve rien et compte comme manqué.
83. **Peu d'oubliées** : un témoin sur vingt au plus est de travers.

Publiés sans critère : combien de machines tombent dans chaque verdict, combien ne sont pas jugées et pourquoi, et la part vraie des « de travers, à vérifier ».

**Faiblesses.** L'IA regarde, pas un humain. L'État ne publie pas ici la production mensuelle de ces années : rien ne confirmera l'arrêt, seulement la direction. Et ce sont des photos d'avion réduites, pas des images de satellite.

### Essai 38, résultat : manqué, d'une alerte

- **82, manqué.** 33 alertes, 29 vraies : 88 %, il en fallait 30 (`results/danemark_commande_bilan.json`).
- **83, tenu.** Aucun des 33 témoins n'est de travers.

5 684 lectures : 2 806 « pas d'alerte », 33 « sans doute à l'arrêt », 5 « à vérifier » (toutes vraies à l'œil), 2 « vent douteux », et 2 838 « non jugées » : vent sous 5 m/s 2 257, lecture à vérifier 346, aucune éolienne vue 235.

**Les quatre fausses ont la même cause.** La machine regardait le vent, et l'outil l'a lue à l'envers, le mât penché passant pour la nacelle. C'est logique : une machine en marche lue à l'envers tombe exactement à l'opposé du vent, et les machines en marche sont cent fois plus nombreuses que les arrêtées. Or l'outil donne déjà sa certitude du sens (`p_front`), et la commande ne s'en servait pas.

**Correction, après coup.** À 150° ou plus du vent ou des voisines, l'alerte demande un sens certain à 0,9998 ; sinon elle devient « à vérifier ». Sur ces photos il resterait 28 alertes, toutes vraies. Ce chiffre ne prouve rien, puisque la correction en vient : d'où l'essai 39.

Le premier essai de la commande a aussi montré qu'une seule lenteur du service de vent arrêtait tout. Elle essaie maintenant trois fois.

## Essai 39 : la commande corrigée, sur d'autres photos

Écrit le 29 décembre 2026 à 10 h 33 UTC, code compris, avant de lire une seule de ces photos avec la commande.

**Le lot.** Comme l'essai 38, sur les photos de **2019, 2023 et 2025**. Celles de 2019 n'ont jamais servi pour ces machines. Celles de 2023 et 2025 ont été lues à l'essai 34, d'autres cadrages et une autre règle : les machines regardées alors, alertes et témoins, sont retirées, comme toutes celles des essais 36 et 38 : 181 en tout.

84. **Les alertes « de travers, sans doute à l'arrêt » sont vraies** : neuf sur dix au moins, jugées comme au critère 82. Il en faut quinze au moins, sinon l'essai compte comme manqué. C'est moins que les vingt de l'essai 38, parce que les machines déjà vues sont retirées et que la correction écarte des alertes.
85. **Peu d'oubliées** : un témoin sur vingt au plus est de travers.

Publiés sans critère : les mêmes comptes qu'à l'essai 38 et, pour 2023 et 2025, la production du mois des machines signalées.

**S'il est manqué**, je ne propose pas de livrer la commande. Je ne la corrigerai pas une troisième fois sur les mêmes photos.

### Essai 39, résultat : tenu, avec la correction

- **84, tenu.** 20 alertes sur 20 vraies à l'œil, à l'aveugle, sur 18 jours différents (`results/danemark_corrigee_bilan.json`).
- **85, tenu.** Aucun des 20 témoins n'est de travers.

8 068 lectures : 4 791 « pas d'alerte », 20 « sans doute à l'arrêt », 11 « à vérifier », 3 « vent douteux », 3 243 « non jugées » : vent sous 5 m/s 2 512, lecture à vérifier 400, aucune éolienne vue 331.

- **La correction a servi.** Sept alertes de plus auraient été données sans elle, dont quatre fausses : 23 vraies sur 27, soit 85 %, sous les 90 %.
- **« À vérifier » porte bien son nom** : 5 vraies sur 11. Les six autres sont des machines face au vent, lues à l'envers.
- **La production ne confirme rien ici.** L'État ne la publie que pour 2 des 20 machines, et elle était normale ce mois-là (96 et 97 % de l'habitude) : de travers le jour de la photo, donc sans doute arrêtées quelques heures ou quelques jours. Les machines restées longtemps en panne avaient presque toutes été trouvées à l'essai 34, donc retirées d'ici.

**Limites.** Vingt alertes, c'est peu : avec 20 sur 20, la vraie part peut encore descendre à 86 % (borne basse à 95 %). Une IA a regardé, pas un humain. Ce sont des photos d'avion réduites à 50 cm. Et sur une image de satellite, le sens est moins souvent certain : plus de machines iront dans « à vérifier », ce qui n'a pas été compté.

## Essai 40 : machines isolées et machines bloquées, sur satellite

Écrit le 29 décembre 2026 à 11 h 36 UTC, code compris, avant d'appliquer la règle à ces images. **Pourquoi** : sur satellite, la 1.7.0 laissait « à vérifier » 21 machines de travers pour 13 affirmées, faute de voisines pour vérifier le vent. Et une image seule ne dit pas si l'arrêt dure.

**Deux ajouts à `eolien stopped`**, réglés sur la moitié « apprentissage » de l'archive fMoW et sur les verdicts danois des essais 38 et 39 :

- **Machine isolée** (moins de trois voisines, aucune tournée comme elle) : l'alerte est donnée si une autre météo, MERRA-2 de la NASA, donne le même vent à 30° près, à 4 m/s ou plus, et met aussi la machine à 60° ou plus du vent. À 150° ou plus, elle reste « à vérifier » : certains modèles ont le rotor derrière le mât et tournent le dos au vent en marche.
- **Machine bloquée** : même position à 20° près à trois dates de suite ou plus, de travers du vent à deux d'entre elles au moins, alors que le vent a tourné de 60° ou plus. La commande donne la première et la dernière date.

**Ce que le réglage a appris.** Quand tout un groupe est tourné pareil hors du vent, la seconde météo confirme le vent dans cinq cas sur six sur satellite. La 1.7.0 disait alors « vent douteux » : c'était sans doute faux. Ces cas deviennent « à vérifier ». Deux dates seules ne prouvent rien : au Danemark, 20 couples sur 145 ont la même position par hasard ou presque.

**Le lot.** Les parts « réglage » et « test » de l'archive fMoW : 3 378 images, 1 612 lieux, lues avec la version actuelle. **Il n'est pas entièrement neuf** : la part « test » a servi aux examens mondiaux, et une IA y a déjà annoté les machines loin du vent. Ce qui est neuf : la règle n'y a jamais été appliquée, et ces annotations ne servent pas ici. Les réseaux livrés n'ont rien appris de cette archive.

86. **Les nouvelles alertes, isolées et bloquées, sont vraies** : neuf sur dix au moins montrent un rotor à 45° ou plus du vent d'ERA5, à l'œil, vignettes mélangées à autant de témoins « pas d'alerte ». Il en faut dix au moins, sinon l'essai compte comme manqué. Une vignette illisible compte comme fausse.
87. **Le second avis remplace bien les voisines.** L'œil ne dit pas si le vent annoncé est juste. On prend donc les machines qui ont trois voisines, on les juge **comme si elles étaient seules**, puis on regarde les voisines : neuf alertes sur dix au moins doivent être à 45° ou plus de leur direction. Il en faut dix au moins. Sur la moitié de réglage : 23 sur 23.
88. **Les machines dites bloquées n'ont pas bougé** : à l'œil, toutes leurs dates tiennent dans 30°, pour neuf machines sur dix au moins. Il en faut trois au moins.

Publiés sans critère : le nombre d'alertes avec et sans les deux ajouts, les témoins de travers, et ce qui reste « à vérifier ».

**S'il est manqué**, le ou les ajouts concernés ne seront pas proposés à la livraison. **Faiblesses** : une IA regarde, pas un humain ; aucune production n'est connue ; ERA5 et MERRA-2 partagent une partie de leurs observations, et peuvent se tromper ensemble dans une vallée.

### Essai 40, résultat : les machines isolées tiennent, la preuve manque pour les machines bloquées

3 306 images lues, aucune erreur de lecture, 5 997 lectures de machines (`results/satellite_isolees_verdicts.csv`, `results/satellite_isolees_bilan.json`). Les directions vues à l'œil ont été écrites avant d'ouvrir les verdicts (`results/satellite_isolees_a_l_oeil.csv`). Une IA a regardé, pas un humain.

- **Critère 86 : tenu, 13 sur 13.** Les 13 nouvelles alertes, 8 isolées et 5 lectures de machines bloquées, sont vraiment de travers du vent.
- **Critère 87 : tenu, 95 sur 98.** Jugées comme si elles étaient seules, 98 machines donnent une alerte, et leurs voisines la confirment 95 fois. Les 3 autres sont à 22, 31 et 37° de leurs voisines.
- **Critère 88 : manqué, faute de cas.** Deux machines seulement sont dites bloquées, il en fallait trois. Les deux n'ont pas bougé à l'œil : 5° d'écart au plus. L'une est à Hainan, en Chine (19,07040 ; 108,62553), quatre dates du 2 janvier au 10 juin 2017. L'autre est en Inde (8,16617 ; 77,57256), trois dates de novembre 2012 à février 2017. L'essai 41 rejuge cette règle sur plus de machines.

**Publié sans critère.** Sur ces images, la 1.7.0 donne 97 alertes. Avec les deux ajouts, 109. Avec la règle « isolée » seule, celle qui reste après l'essai 41, **106 : neuf de plus, les neuf vraies à l'œil**. Le gain est réel mais petit. Avec trois voisines ou plus, 58 alertes sur 60 regardées sont vraies ; une des deux autres était illisible. Chez les témoins, 2 sur 74 sont à 45° ou plus du vent à l'œil, et 2 sont illisibles. 51 machines restent « à vérifier », surtout des groupes entiers tournés pareil : 18 en Guadeloupe, 9 en Crimée.

**Ce qui limite vraiment la commande sur satellite** : 1 835 lectures ont moins de 5 m/s de vent, et 1 538 ont été refusées par l'outil. Aucune règle d'alerte n'y changera rien.

## Essai 41 : les machines bloquées, sur cinq dates au Danemark

Écrit le 29 décembre 2026 à 11 h 53 UTC, code compris (`scripts/115_blocked_machines.py`), avant tout calcul sur ces cinq dates réunies. **Pourquoi** : le critère 88 a manqué de cas, et l'œil seul ne dit pas si une machine est vraiment à l'arrêt.

**Le lot.** Les lectures déjà faites pour les essais 38 et 39 : photos de 2017, 2019, 2021, 2023 et 2025, à 50 cm. On garde les machines lues à trois dates ou plus. **Ce lot n'est pas neuf** : chaque date a déjà été jugée seule, et ces verdicts ont montré que deux dates ne suffisent pas. Ce qui est neuf : les cinq dates n'ont jamais été réunies, et la règle « bloquée » n'y a jamais été appliquée. Elle ne change pas.

89. **Elles n'ont pas bougé** : à l'œil, toutes leurs dates tiennent dans 30°, pour neuf machines sur dix au moins. Vignettes mélangées à celles de dix machines témoins. Il en faut cinq au moins, vingt au plus tirées au sort. Une vignette illisible compte comme fausse.
90. **Elles ne produisent pas** : l'État publie la production mensuelle depuis 2023. Pour huit machines bloquées sur dix au moins, elle est sous 20 % de celle des douze plus proches voisines, à taille de rotor égale, à chaque mois de photo de la période annoncée. Il en faut cinq dont la production est connue, sinon le critère n'est pas jugé.

**La règle « bloquée » sera proposée à la livraison si 89 tient et si 90 n'est pas manqué.** Sinon, elle est retirée de la commande. **Faiblesses** : des photos à deux ans d'écart ne disent pas ce que la machine a fait entre-temps ; une machine peut être remise en route puis s'arrêter à nouveau dans la même position.

### Essai 41, résultat : manqué, aucune machine bloquée au Danemark

2 695 machines lues à trois dates ou plus, 13 367 lectures (`results/danemark_bloquees_verdicts.csv`, `results/danemark_bloquees_bilan.json`).

- **Critère 89 : manqué.** Aucune machine n'est dite bloquée, il en fallait cinq. Aucune vignette n'a donc été regardée.
- **Critère 90 : pas jugé**, pour la même raison.
- **La règle « bloquée » est retirée de la commande**, comme écrit d'avance. Elle reste dans `scripts/115_blocked_machines.py`, pour refaire les chiffres.
- **Ce que l'essai apprend quand même.** 114 machines sont signalées à une date ou plus. Quatre seulement gardent la même position à trois dates, et aucune n'y reste de travers pendant que le vent tourne. Au Danemark, un arrêt de travers ne dure donc pas des années dans la même position. Et la règle n'invente rien : aucune fausse alerte, alors que 90 machines ont la même position à trois dates.
- **Une photo tous les deux ans ne suffit pas** pour suivre une panne. Les deux machines trouvées à l'essai 40 avaient, elles, plusieurs images dans l'année pour l'une, trois en quatre ans pour l'autre.

**Écart au protocole.** Le premier calcul portait sur 2 531 machines. L'essai 39 avait écarté exprès celles déjà signalées aux essais 34 et 38 : c'étaient justement les candidates. Leurs dates manquantes ont été lues ensuite, 924 photos de 185 machines, sans changer la règle ni les critères. Le résultat est le même : zéro.

## Essai 35 : une vraie machine mise de travers exprès, l'écart aux voisines la trahit-il ?

Écrit le 29 décembre 2026 à 9 h 27 UTC, avant d'ouvrir les minutes décalées. **Pourquoi** : la chance de voir un défaut (« 62 % pour 10° ») vient de défauts ajoutés par calcul. À SMARTEOLE, en France, une machine de 2 MW a vraiment été tournée exprès, de 0 à 20°, au milieu de six voisines, pendant 56 jours de 2020 ([données publiques](https://zenodo.org/records/7342466)).

**La mesure** (`scripts/111_steered_machine.py`) : la vraie direction des sept nacelles, minute par minute. On y ajoute les erreurs de lecture de l'outil, celles mesurées face au laser. Puis on lance le verdict de `eolien offsets`, inchangé, comme si un satellite était passé 10, 15 ou 20 jours différents. **Ce n'est pas une image** : le défaut, le vent et les voisines sont vrais, les erreurs de lecture sont tirées au sort.

**Déjà vu** : la durée des périodes décalées, et tout ce qui est mesuré sans décalage : la machine y regarde 1,1° à côté des autres en moyenne.

76. **L'écart aux voisines suit le défaut** : il change de 0,7 à 1,3° par degré imposé.
77. **La machine est signalée** au moins huit fois sur dix avec 15 dates, quand son décalage est de 10° ou plus (15° en moyenne).
78. **Droite, elle ne l'est pas** : signalée une fois sur vingt au plus avec 15 dates, par le même vent.

**Abandonné avant de mesurer** : juger ici le calcul par la puissance. Trois mois ne suffisent pas ; même sans décalage, il hésite de 3 à 15°.

### Essai 35, résultat : l'écart aux voisines voit le vrai défaut, un critère manqué de peu

| Décalage demandé | Minutes | Changement de l'écart aux voisines | Changement de la girouette |
|---|---|---|---|
| 4,7° | 1 360 | 2,8° | 4,8° |
| 9,8° | 1 141 | 7,8° | 9,1° |
| 17,0° | 1 664 | 11,9° | 13,2° |

| Dates | Signalée, décalée de 10° ou plus | Signalée à tort, droite |
|---|---|---|
| 10 | 58 % | 1 % |
| 15 | **79 %** | 1 % |
| 20 | 91 % | 2 % |

- **Critère 76 : tenu, tout juste.** L'écart change de 0,71° par degré demandé, pour 0,7 au moins. La machine n'a pas tourné autant que demandé : sa propre girouette le dit aussi.
- **Critère 77 : manqué de peu.** 79 % avec 15 dates, pour 80 % demandés. Avec 20 dates, 91 %.
- **Critère 78 : tenu.** Droite, elle est signalée une fois sur cent (`results/smarteole_defaut_impose.json`).

**Ce que cela prouve.** Ce que l'image mesure, l'écart aux voisines, trahit une vraie machine de travers, dans un vrai parc, par un vrai vent. **Ce que cela ne prouve pas** : les erreurs de lecture sont tirées au sort, aucune image n'a été lue. Et quand une machine est de travers, l'outil accuse aussi à tort une des six voisines, dans 16 à 34 % des essais.

## Essais 23 et 24, résultat : l'éolienne du Brésil n'est pas confirmée

**Critère 44 : démenti.** Sept dates utiles sur douze, −5° en médiane, trois fois sur sept seulement du côté annoncé. Il fallait +8° et 80 %. Lecture à l'aveugle par Claude dans Chrome, chez le responsable, de septembre 2016 à janvier 2024 (`results/google_earth_bresil_bilan.json`). Cette éolienne (−30,27080 ; −50,79615) n'est donc **pas** un deuxième exemple.

**Critère 45 : manqué, de peu.** Sur les images CBERS-4A relues à l'œil, l'écart passe de 0° avant 2021 (4 dates) à +14,4° depuis (12 dates). Il fallait 15° de plus, et moins de 1 % de hasard : il y en a 2 %. La voisine ne change pas (−3°), comme demandé. Une vignette sur 31, illisible, a été laissée vide (`scripts/95_brazil_change.py`, `results/bresil_bilan.json`).

**Ce que l'œil confirme tout de même** : les lectures. Pour cette machine, il est à 7° au plus de l'outil sur les 14 dates lues par les deux. Les grands écarts, jusqu'à 50°, sont dans l'image.

**Une piste, vue après coup.** L'écart n'est pas durable, il va et vient. Les deux jeux d'images ensemble :

| La machine, face à ses voisines | Avant 2021 | Depuis 2021 |
|---|---|---|
| Quand elles regardent le nord (de 300 à 30°) | +5, +5, −18, −5, 0, −1 | **+55, +23, +40, +41, +51, +22, +17** |
| Le reste du temps | −5, −10, −1, +6 | +60 ou plus, +6, +3, +8, +12, +38 |

Le 6 janvier 2024, par vent de nord-est, elle est à 6° de ses voisines ; le lendemain, par vent du nord, à 22°. Mélangées au sort, les dates donnent un changement aussi net moins d'une fois sur 1 000 ; pour ses quatre voisines, plus de 4 fois sur 10. Cela ressemble à une machine qui suit mal le vent du nord depuis 2021. **Ce n'est pas établi** : le partage entre vent du nord et reste a été choisi en voyant les chiffres, et aucune image ancienne ne reste pour le vérifier. Il faudrait de nouvelles dates par vent du nord, ou un relevé au sol. Le plus grand écart de Google Earth (245° contre 145° le 7 mars 2021) peut aussi être une faute de frappe.

## Essai 23, résultat : l'éolienne du Chili est retrouvée

**Critère 43 : tenu.** Sept dates utiles, −10° en médiane, sept fois sur sept du côté annoncé (`scripts/88_google_earth.py`, `results/google_earth_chili_bilan.json`). Il fallait cinq dates, −8° et 80 %. Lecture à l'aveugle par Claude dans Chrome, chez le responsable : neuf dates, cinq machines, d'avril 2017 à août 2023. Le critère 44 (Brésil) est démenti : résultat juste au-dessus.

| Date (à un mois près) | Les quatre voisines regardent vers | La machine, face à elles |
|---|---|---|
| Septembre 2017 | 65° | −5° |
| Novembre 2017 | 260° | −15° |
| Avril 2020 | 60° | −5° |
| Novembre 2020 | 282° | −12° |
| Février 2021 | 282° | −8° |
| Juin 2022 | 50° | −20° |
| Août 2023 | 55° | −10° |
| Avril 2017 et avril 2018 | pas d'accord entre elles | ne comptent pas |

![Écart de chaque machine à ses quatre voisines, date par date : la suspecte est à −15° avec CBERS-4A et à −10° sur Google Earth](chili_ecarts.png)

**Ce que cela établit.** Une éolienne (−22,88479 ; −68,96099) regarde 10 à 15° à gauche de ses voisines, sur deux jeux d'images qui n'ont ni les mêmes satellites, ni les mêmes années, ni le même lecteur. L'outil l'avait trouvée sur des images de 2025 et 2026 ; elle était déjà ainsi en 2017. C'est notre premier exemple d'éolienne durablement mal tournée **trouvé par l'image et confirmé par d'autres images**.

**Contrôles faits après coup :**

- **Des deux côtés du vent** : −5, −5, −20 et −10° quand le parc regarde l'est ; −15, −12 et −8° quand il regarde l'ouest.
- **Par hasard**, en mélangeant les cinq machines à chaque date, la règle passerait 5 fois sur 100. C'est peu, pas négligeable. Mais la machine et le côté étaient annoncés d'avance.
- **Contre notre idée** : sur Google Earth, une voisine (la n° 10) penche de 12° de l'autre côté, cinq fois sur sept. CBERS-4A ne le voit pas (+2° sur 19 dates). La lecture à l'œil se trompe donc parfois d'autant, et avec 5° d'erreur de plus par lecture, le critère ne serait tenu que trois fois sur quatre.
- **Sur une image seule, cela ne saute pas aux yeux** : 15° est peu, et certains jours la voisine la plus proche regarde comme elle. C'est la répétition qui compte, d'où le graphique.

**Ce que cela n'établit pas.** La cause : personne n'a mesuré au sol. Le relief et les sillages, calculés, ne l'expliquent pas (`docs/solutions.md`, solution 3), mais une cause très locale reste possible. L'écart existait déjà en 2017 : on ne voit donc aucun changement de réglage. Google Earth sur le web donne le mois, pas le jour.

**Ce qui est connu du parc** (recherche du 28 décembre 2026, d'après des résumés de moteur de recherche : ces sites sont fermés à la machine de calcul). C'est Sierra Gorda Este, à Enel : 56 machines Gamesa G114 de 2 MW, en service depuis décembre 2016. [The Wind Power](https://thewindpower.net/windfarm_en_23068.php) le place à 22° 52′ 11,8″ S ; 68° 57′ 44″ O, à moins de 2 km de la machine, et nos positions donnent aussi 56 machines dans ce secteur.
**Aucun document public trouvé ne parle d'une panne ou d'un mauvais réglage de cette machine**, ni ne dit le contraire. Des erreurs fixes de −7° et de +5° ont été mesurées au laser sur deux machines d'autres parcs ([Energies, 2024](https://www.mdpi.com/1996-1073/17/24/6381)) : le phénomène existe, mais 10 à 15° serait un gros cas.
**Parmi les 26 machines du parc lues avec CBERS-4A** (calcul fait après coup, écart au parc) : elle est à −17°, la suivante à +12°, la moitié à 3° ou moins.

## Essai 17, résultat : les États-Unis

**Aucune machine mal alignée n'est établie.** 26 684 machines et 8 718 prises de vue ; 18 900 machines ont assez de dates pour être jugées. Le laser en a mesuré 22 358 (`results/usa_bilan.json`, `results/usa_suspectes.csv`).

| Critère | Résultat | |
|---|---|---|
| 29. Le laser confirme les suspectes des photos | 16 suspectes, 17° d'écart en moyenne ; au laser, **1,9°** du même côté sur les 8 mesurées (−4,4 à 8,1°) | manqué |
| 30. Un exemple établi | une machine remplit les conditions d'origine, dans l'Illinois ; le hasard en ferait passer 0,013 | tenu à la lettre, **mais aucune à hauteur égale**, et celle-là est démentie par l'essai 18 |
| 31. Les photos confirment les candidates du laser | 336 candidates ; 1,3° du même côté (0,8 à 1,8°) ; une seule établie pour cinq demandées | manqué |

- **Une suspecte des photos n'est donc pas, le plus souvent, une machine mal réglée.** Le laser ne la retrouve pas de travers un autre jour.
- **Ce que la recherche pouvait voir** : un défaut ajouté de 15° est signalé 41 fois sur 100 dans le lot 1 et 32 dans le lot 2 ; un défaut de 20°, 64 et 55 fois. Ne rien trouver ne veut donc pas dire qu'il n'y en a aucune.
- **Deux pièges** : le vent tourne avec la hauteur, et il suit le relief. La machine de Californie que les deux sources établissent est en montagne, et ses voisines les plus proches s'écartent aussi du reste du parc. Même chose dans l'État de New York.

## Essais 21 et 22, résultat : trois éoliennes en panne, vues sur une seule image

Mesuré le 28 décembre 2026. Bilans : `results/etats_bilan.json` et `results/une_image_bilan.json`.

| Critère | Mesuré | Verdict |
|---|---|---|
| 38. Deux exemples, avec deux images pendant l'arrêt | aucun | **manqué** |
| 39. Les accidents se voient (machine disparue) | 0 sur 9 jugeables ; il en fallait 10 | **non mesuré** |
| 40. Les arrêts longs se voient | aucun jugeable : jamais deux images utilisables pendant un arrêt | **non mesuré** |
| 41. Deux exemples établis, sur une seule image | **trois éoliennes, dans deux parcs** | **tenu** |
| 42. Plus de machines de travers après un accident | part en hausse dans 15 parcs, en baisse dans 3, sur 29 (p = 0,004) | **tenu, mais fragile** |

**Les trois exemples.** L'œil les a lues à l'aveugle, sans savoir quelles machines étaient en panne.

| Éolienne | Ce que dit l'État | Image | L'outil | L'œil | Ses voisines, à l'œil |
|---|---|---|---|---|---|
| Beaucaire n° 3 (43,7751 ; 4,6381) | arrêtée du 13 février au 23 avril 2024 | 21 mars 2024 | 172° | 179° | 27 à 39° |
| Beaucaire n° 5 (43,7696 ; 4,6317) | pale tombée le 11 février 2024, arrêtée jusqu'au 27 juin | 21 mars 2024 | 303° | 304° | 27 à 39° |
| Framerville E15 (49,8519 ; 2,7383) | nacelle brûlée le 22 mars 2024 | 24 juin 2024 | 289° | 286° | 33 à 56° |

À Beaucaire, cinq éoliennes : les deux que l'État dit arrêtées sont exactement les deux qui regardent ailleurs. Sur les 19 vignettes, 17 étaient lisibles, et les 17 sont à moins de 20° de l'outil (écart médian de 4°).

![Trois éoliennes en panne et leurs voisines, à Beaucaire et à Framerville ; et une machine intacte de travers à Ambon](arretees_france.jpg)

**Pourquoi le critère 42 est fragile** (contrôles faits après coup) :

- compter seulement les parcs où au moins une machine est de travers donne 9 hausses pour 3 baisses, soit p = 0,07 : ce ne serait plus tenu. Dans onze parcs, une ou deux machines seulement sont jugeables après l'accident, ce qui gonfle leur part ;
- avec des dates d'accident décalées de deux ans en arrière, le test passe aussi (9 pour 2, p = 0,03), à tort. Décalées de −3, +2 et +3 ans, il ne passe pas ;
- **ce n'est pas forcément la machine accidentée.** À Ambon, sur la photo d'avion du 22 août 2019, l'éolienne brûlée se reconnaît : nacelle réduite à sa carcasse, débris au sol, et elle disparaît ensuite. Elle est dans l'axe du parc (21°). C'est une autre machine, intacte, qui lui tourne le dos (260°). Aucun document ne dit pourquoi.

**Les lectures, elles, sont justes.** Les 22 machines de travers après un accident et 21 voisines ont été relues à l'œil et à l'aveugle, après coup. Sur les 17 machines de travers lisibles, les 17 sont à moins de 20° de l'outil. Chez les voisines, 18 sur 19 ; la dernière (Derval, machine 1) est lue à l'envers par l'un des deux.

**Ce que ces essais ne montrent pas.** Ce sont des machines **en panne**, pas des machines en marche avec un mauvais réglage. Les trois exemples ont été choisis après avoir vu leurs lectures. Et une machine de travers n'est pas forcément en panne : cela arrive à 4 lectures sur 100 en France (2 992 sur 74 595).

## Essai 20, résultat : une éolienne arrêtée, confirmée par l'État

Mesuré le 28 décembre 2026, après l'envoi de la règle (`scripts/91_stopped.py`, `results/arretees_*`).

| Critère | Obtenu | |
|---|---|---|
| 35. Un nouvel exemple | **Greneville-en-Beauce**, confirmée à l'œil, position officielle à 4 m | **tenu** |
| 36. Les dossiers confirment plus que le hasard | 2 candidates sur 10, contre 2 témoins sur 10 (p = 0,71) | manqué |
| 37. Des accidents vers l'outil | 4 accidents jugeables au lieu de 10 | non mesuré |

**Greneville-en-Beauce (48,177757 ; 2,129489).** L'outil lit 41° le 22 août 2024 et 44° le 18 mars 2025. L'œil, à l'aveugle, lit 43 et 45°. Entre les deux dates, sa voisine passe de 209 à 90°. L'inspection de l'État écrit que ce parc « est constitué d'une seule éolienne », arrêtée définitivement le 7 novembre 2024 et hors tension ([rapport publié](https://www.georisques.gouv.fr/webappReport/ws/installations/inspection/WBAc06R7IuLwjzF6x4r4bFJdfBsoJj5s)).

- **C'est une machine arrêtée, pas un mauvais réglage.**
- La première image date d'avant l'arrêt officiel. Rien ne dit si elle était déjà en panne ce jour-là.
- Après coup : ses deux pales sont aussi à la même place sur les deux images.
- Après coup : en 2026, elle est lue à 58°, soit 14° de plus. Nous ne savons pas pourquoi.

**Le tri seul ne vaut pas mieux que le hasard.**

| Cas | Trouvées, dont nouvelles | Par hasard (95 %) | Confirmées à l'œil | Démenties | Non jugées |
|---|---|---|---|---|---|
| Bloquée | 13, dont 12 | 9 (4 à 15) | 6 | 0 | 6 |
| De travers, puis absente | 15, dont 13 | 43 (33 à 55) | 4 | 6 | 3 |

- Les machines « bloquées » étaient bien tournées autrement que leur parc, l'œil le confirme. La plupart étaient sans doute à l'arrêt ce jour-là, sans panne.
- Un document reste donc nécessaire pour chaque machine. Un seul en désigne une ici.
- L'autre candidate appuyée est à Murat-sur-Vèbre : un parc à côté était en démantèlement. Aucune machine n'est nommée.
- Les témoins appuyés sont à Rehaincourt et à Francheville : là aussi, des machines avaient été arrêtées. **Un parc dont un document parle d'un arrêt n'est donc pas rare.**

**Deux incendies nouveaux, visibles.** Huit accidents absents de notre liste ont été trouvés dans les arrêtés d'urgence (`data/accidents_georisques.csv`). Quatre ont une image avant et une après. Les deux incendies se voient : à Anoux (23 janvier 2025) et à Bazoches-les-Gallerandes (1er décembre 2025), une machine manque, démontée. Les deux pertes de pale, à Plémet et à Saint-Félix-Lauragais, ne se voient pas. Aucune fausse alerte avant.

**Réserves.** Les lectures à l'œil et celles des documents sont faites par une IA. Elle avait vu la liste des candidates, avec les directions de l'outil, avant de lire les vignettes ; seule la rotation au sort protégeait la lecture. Les documents ont été lus sans le nom du groupe, mais certains textes citent la commune. Les 176 documents de la période ont été lus par recherche de mots (arrêt, panne, incendie, pale, démantèlement…), puis les passages en entier. Environ 70 sont des scans relus par un logiciel, qui peut manquer un mot.

## Essai 19, résultat : Hoosier sur les photos de l'Indiana

**Critère 33 : rien n'est tranché, donc pas d'exemple** (`scripts/89_indiana.py`, `results/indiana_bilan.json`). Aucune des trois photos ne donne une date utile.

| Photo | Ce que l'outil lit | Pourquoi elle ne compte pas |
|---|---|---|
| Hiver 2013 | 31° à gauche de son parc | accord du parc de 0,69, sous 0,8 |
| 2018 | presque aucun écart, −2° | accord de 0,74, sous 0,8 |
| 2023 | tournée à 130° des autres | plus de 45° : à l'arrêt, sans doute |

- **Avant ces photos, c'était notre meilleure candidate** : face à ses six plus proches voisines, −11 à −29° sur les sept photos de l'essai 17 (après coup).
- **Mais l'écart n'est pas permanent** : ni le laser du 7 avril 2018 (−3° face aux machines de même hauteur), ni la photo de l'Indiana de 2018 ne le montrent.
- Elle suit peut-être mal le vent par moments. C'est une hypothèse, rien ne la prouve.
- Le critère 34 (Google Earth) n'est pas lu. Il ne pourrait plus faire de Hoosier un exemple : il fallait les deux.

## Essai 18, résultat : la machine de l'Illinois sur Google Earth

**Critère 32 : démenti.** Six dates neuves, toutes utiles. L'écart médian est de −2,5°, alors qu'il fallait −8° (`scripts/88_google_earth.py`, `results/google_earth_illinois_bilan.json`).

| 28 sept. 2012 | 9 mars 2015 | 13 mai 2015 | 6 nov. 2019 | 13 mars 2025 | 20 août 2026 |
|---|---|---|---|---|---|
| +15° | 0° | 0° | −5° | −10° | −5° |

- **La machine de l'Illinois n'a donc pas un réglage faussé en permanence.** Elle n'est pas un exemple de mauvais alignement.
- L'écart lu sur nos photos reste vrai ces jours-là : il a été relu à l'œil, à l'aveugle. Il ne se répète pas à d'autres dates. La cause n'est pas connue.
- Le lecteur arrondit à 5° et peut se tromper de 10°. Un écart constant de 15° se serait vu quand même.
- **Leçon** : sept photos d'accord, toutes prises entre juillet et septembre, ne suffisent pas. Il faut un contrôle par une autre source.

## Regardé en passant : pourquoi rester à 5 m/s de vent

Sur satellite, 1 835 lectures ne sont pas jugées parce que le vent est sous 5 m/s. Descendre à 3 m/s, quand trois voisines regardent bien le vent, semblait raisonnable. **Regardé après coup sur les lectures danoises des essais 34 et 41, sans critère : non.** Par vent de 8 m/s ou plus, la règle signalerait 12 machines sur 1 000 ; entre 3 et 5 m/s, 22 à 29. Et la production du mois tranche (essai 34, machines à 60° ou plus du vent) : 15 sur 22 ne produisaient presque rien quand le vent dépassait 5 m/s, 3 sur 16 seulement entre 3 et 5 m/s. Par vent faible, une machine de travers est surtout une machine qui attend. Le seuil reste à 5 m/s.

## Essai 42 : les machines repêchées en gros plan, avec `eolien stopped`

Écrit le 29 décembre 2026 à 12 h 58 UTC, programme compris (`scripts/117_close_up_stopped.py`), avant toute lecture en gros plan de ces images. **Pourquoi** : sur satellite, 1 538 lectures sur 5 997 sont refusées par l'outil, donc jamais jugées. L'option `--close-up 1.7` en repêche une partie. Elle n'a jamais été essayée avec la recherche des machines à l'arrêt.

**Le lot.** La part « test » de l'archive fMoW, images de l'essai 40, relues avec `--close-up 1.7` quand une machine y est refusée. La part « réglage » est écartée : elle a servi à régler le gros plan. Rien n'est réglé ici : ni l'option, ni les seuils de la commande livrée en 1.8.0. **Le lot n'est pas neuf** pour la commande (essai 40), mais ces machines-là n'y ont jamais eu de direction.

91. **Les lectures repêchées sont justes.** Parmi celles qui ont trois voisines ou plus lues dans l'heure, 95 sur 100 au moins sont à moins de 45° de la direction commune. Il en faut trente au moins.
92. **Les nouvelles alertes sont vraies** : neuf sur dix au moins montrent un rotor à 45° ou plus du vent, à l'œil d'une IA, vignettes mélangées à des témoins. Il en faut dix au moins, sinon l'essai compte comme manqué. Une vignette illisible compte comme fausse.
93. **Le gain en vaut la peine, sans rien perdre** : au moins 10 % de lectures jugées en plus, et 2 % au plus des alertes d'avant perdues.

**S'ils sont tous tenus**, le mode d'emploi conseillera `--close-up 1.7` avant `eolien stopped` sur satellite. Un seul manque : rien ne change, et le résultat est publié ici. **Faiblesse** : une vraie machine à l'arrêt parmi les repêchées compte contre le critère 91.

### Essai 42, résultat : manqué, le gros plan n'est pas conseillé

642 images relues (`results/satellite_gros_plan_verdicts.csv`, `results/satellite_gros_plan_bilan.json`).

- **Critère 91 : manqué, 488 sur 587** (83 %) ; il en fallait 95 %. **Le seuil était mal choisi** : sur les mêmes images, les lectures normales ne font que 84 %. Ces petites machines indiennes ne regardent pas toutes du même côté. Remarqué après coup, donc le verdict reste.
- **Critère 92 : manqué, 8 nouvelles alertes vraies sur 15** ; il en fallait 14. Les 7 autres sont **illisibles** à l'œil d'une IA, donc comptées fausses comme prévu : aucune n'est contredite. Sur les 35 vignettes, 17 ont pu être lues (`results/satellite_gros_plan_a_l_oeil.csv`), et l'outil y donne la même direction, à 27° près au pire. Aucun des 9 témoins lus n'est de travers. **Ordre des faits** : ce critère a d'abord été publié « non jugé », car le 91 suffisait à décider. Les vignettes ont été lues ensuite, le même jour, les totaux des autres critères connus mais la clé des vignettes fermée.
- **Critère 93 : tenu.** 1 951 lectures jugées au lieu de 1 635, soit 19 % de plus. 113 alertes au lieu de 98, aucune perdue.

**Rien ne change dans le mode d'emploi.** Un nouvel essai devra comparer les lectures repêchées aux lectures normales du même lieu, sur des images neuves.

## Essai 43 : une machine à l'arrêt se voit-elle sur Sentinel-2 ?

Écrit le 29 décembre 2026 à 13 h 07 UTC, programme compris (`scripts/118_sentinel_stopped.py`), avant d'ouvrir les machines de jugement. **Pourquoi** : une image fine ne dit pas si un arrêt dure une heure ou six mois (essais 40 et 41). Sentinel-2 est gratuit et repasse tous les 2 à 5 jours. À 10 m, il ne donne pas la direction (essais 1 et 2). **L'idée vient d'un article de 2023** ([Nahrstedt, Gärtner et Wittmann](https://dl.gi.de/bitstreams/3fb4a95e-8c19-4d2c-9652-d51770859c27/download)) : le bleu et le rouge sont pris à une seconde d'écart, donc des pales qui tournent n'y sont pas au même endroit. Ses auteurs n'avaient presque pas de machines arrêtées (110) et aucune production pour vérifier.

**La vérité.** L'État danois publie la production de chaque machine, mois par mois. On prend les machines de 70 m de rotor ou plus qui ont eu un mois sans production (moins de 2 % de l'habitude), d'avril à septembre, de 2023 à 2026 : 52 machines. Chacune est comparée **à elle-même**, dans un mois normal proche dans l'année.

**La mesure.** L'éclat de la machine au-dessus du sol, présent dans les trois couleurs à la fois ; médiane des vues claires du mois. Choisie parmi huit sur 24 machines tirées au sort : 20 sur 22 y sont plus brillantes à l'arrêt, 1,4 fois en médiane. Leurs voisines en marche, aux mêmes dates : 13 sur 24, le hasard.

**Le jugement**, une seule fois, sur les 28 autres machines :

94. **Une machine est plus brillante le mois où elle est arrêtée** : au moins huit fois sur dix, sur vingt machines au moins.
95. **Ce n'est ni la saison, ni le soleil** : entre les deux mois, elle gagne plus d'éclat que sa plus proche voisine en marche, au moins trois fois sur quatre, sur quinze machines au moins.

**Ce que cela prouverait** : un arrêt long laisse une trace sur des images gratuites. **Ce que cela ne prouverait pas** : qu'on sait trouver un arrêt sans connaître les mois, ni ailleurs qu'au Danemark, ni sur une petite machine. Ce serait l'essai suivant. **Explication supposée, pas vérifiée** : à l'arrêt, les pales sont mises en drapeau, donc vues à plat du ciel, et ne bougent pas entre deux couleurs.

### Essai 43, résultat : manqué de peu, mais l'effet est là

557 vues, 27 machines jugées sur 28 : la dernière n'a pas de vue claire dans les deux mois (`results/sentinel_arret_lectures.csv`, `results/sentinel_arret_bilan.json`).

- **Critère 94 : manqué d'une machine.** 21 sur 27 sont plus brillantes le mois où elles sont arrêtées ; il en fallait 22. Le hasard en donnerait autant moins de 3 fois sur 1 000. En médiane, 1,3 fois plus d'éclat.
- **Critère 95 : manqué de deux.** 19 sur 27 gagnent plus que leur voisine en marche ; il en fallait 21. Seules, les voisines sont plus brillantes 16 fois sur 28 : le hasard.

![Trois éoliennes danoises vues par Sentinel-2 : à gauche, un mois sans production, les pales forment un trait blanc net ; à droite, la même machine en marche, une tache plus petite et bleutée](sentinel_arret.jpg)

*Trois machines du réglage, choisies parce qu'elles sont parlantes : 1,4 fois en médiane, pas toujours aussi net. Images : Sentinel-2, données Copernicus modifiées, 2023 à 2026.*

**Regardé après coup.** Les 8 machines qui échappent n'ont rien en commun : ni la taille, ni le nombre de vues. Une vue seule, sans comparer la machine à elle-même, sépare mal (0,62 ; le hasard fait 0,5, la perfection 1). **Ce n'est donc pas un détecteur.** Mais l'éclat est une mesure grossière. L'image montre deux indices qu'elle ignore : la forme allongée du trait, et sa direction. Sur la troisième machine, le trait ne bouge pas du 18 au 31 mai ; sur la deuxième, il tourne. Ce serait un moyen gratuit de reconnaître une machine bloquée.

**La suite** : une mesure qui utilise la forme et la direction, réglée sur ces 52 machines, jugée sur d'autres (rotors de 40 à 70 m, ou mois d'hiver).

## Essai 44 : tourne-t-elle quand Sentinel-2 passe ?

Écrit le 29 décembre 2026 à 13 h 26 UTC, programme, réglages et seuil compris (`scripts/119_sentinel_spinning.py`, `results/sentinel_tourne_modele.json`), avant de télécharger une seule image de Kelmarsh ou de Hill of Towie. Seuls leurs capteurs ont été ouverts, pour compter les cas. **Pourquoi** : l'essai 43 comparait des mois. Ici, les capteurs disent si la machine tournait à la minute du passage.

**La vérité.** Trois parcs britanniques à capteurs publics, relevés de dix minutes. Machine **à l'arrêt** : 5 kW au plus, de 25 minutes avant à 15 minutes après le passage. **En marche** : 3 % de sa puissance au moins pendant tout ce temps. Entre les deux : pas comptée. Un arrêt est **anormal** si le vent, mesuré par la machine, est de 5 m/s ou plus : c'est le seuil de `eolien stopped`.

**La mesure.** Chaque vue est comparée au même lieu, à seize autres dates : le chemin et les champs disparaissent, la machine reste. Vingt et une mesures simples (éclat blanc, accord entre couleurs, forme) sont résumées en une note. Vue écartée si le sol autour ne ressemble pas à son habitude (nuage, brume).

**Le réglage : Penmanshiel seul**, 14 machines, 1 664 vues. Chaque machine y est notée par un calcul qui n'a vu ni elle, ni la saison. Par vent de 5 m/s ou plus : **29 arrêts trouvés sur 39**, 68 fausses alertes sur 1 362 passages en marche (5 %, fixé). Un petit réseau de neurones a été essayé : pas meilleur, écarté.

**Le jugement**, une seule fois, sur Kelmarsh (6 machines) et Hill of Towie (21 machines d'un autre constructeur) réunis :

96. **Un seul passage suffit le plus souvent** : par vent de 5 m/s ou plus, au moins 70 % des arrêts trouvés, et 10 % au plus des machines en marche signalées à tort. Il faut vingt arrêts au moins.
97. **Ce n'est pas la météo du jour** : dans une même image, une machine arrêtée a une note plus haute que ses voisines en marche au moins 85 fois sur 100. Il faut dix images au moins.
98. **Cela tient dans chaque parc** : classement de 0,85 ou plus dans les deux (0,5 : le hasard ; 1 : parfait).

**Ce que cela ne prouverait pas** : que ça marche ailleurs qu'au Royaume-Uni, sur des machines de moins de 80 m de rotor, ou par vent faible, où une machine à l'arrêt tourne souvent encore au ralenti (89 trouvées sur 189 à Penmanshiel).

### Essai 44, résultat : on voit si elle tourne, mais trop de fausses alertes dans un parc

1 718 vues nettes (`results/sentinel_tourne_kel.csv`, `_towie.csv`, `results/sentinel_tourne_bilan.json`).

- **Critère 96 : manqué.** Les arrêts sont bien trouvés, **25 sur 31** (81 %, il en fallait 70). Mais 172 machines en marche sur 1 001 sont signalées à tort : 17 %, pour 10 % permis.
- **Critère 97 : tenu.** Dans une même image, la machine arrêtée a la note la plus haute 87 fois sur 100, sur 20 images. Ce n'est donc pas la météo du jour.
- **Critère 98 : manqué.** Kelmarsh 0,88 ; Hill of Towie 0,81, pour 0,85 demandés.

**Regardé après coup** (rien de ce qui suit n'est prouvé par cet essai) :

- **Les pales comptent plus que l'arrêt.** Les 3 arrêts les plus mal notés de Hill of Towie avaient les pales ouvertes, à 10 à 15° : sans produire, elles tournaient sans doute encore. Pales rentrées, 56 arrêts sur 66 sont trouvés dans les trois parcs réunis, Penmanshiel compris, qui a servi au réglage.
- **Un seuil commun ne convient pas.** Les machines en marche de Hill of Towie ont des notes plus hautes que celles de Penmanshiel. En comparant chaque machine à sa propre habitude, les fausses alertes tombent à 7 %, mais on n'y trouve plus que 12 arrêts sur 24.
- **Une machine arrêtée depuis des mois se cache dans son propre fond**, puisque les autres dates la montrent arrêtée aussi. C'est le cas d'une machine de Hill of Towie, arrêtée depuis plus d'un mois.

## Essai 45 : trouver les mois sans production

Écrit le 29 décembre 2026 à 13 h 34 UTC, programme, réglages et seuil compris (`scripts/120_sentinel_long_stops.py`, `results/sentinel_mois_modele.json`), avant de chercher une seule image des machines de jugement. **Pourquoi** : l'essai 44 lit un instant. Ce qui manque à `eolien stopped` est la durée.

**La note.** Mêmes 21 mesures. Réglées cette fois sur les trois parcs britanniques, donc l'essai 44 ne les juge plus, et sur les vrais arrêts seulement : pales rentrées, 50° ou plus. Un mois est noté par la médiane de ses vues nettes, deux au moins. **Le seuil** laisse passer 10 % des mois normaux des 45 machines danoises de l'essai 43 qui ont repris après leur arrêt : 41 mois nuls trouvés sur 73, classement de 0,82.

**Essayé et écarté pendant le réglage** : ne garder que les passages avec du vent, comparer la machine à sa propre habitude, un fond plus sombre, apprendre aussi sur les mois danois. Rien n'était nettement meilleur.

**Le jugement**, une seule fois : toutes les machines danoises de 50 à 70 m de rotor qui ont eu un mois sans production, d'avril à septembre, puis ont repris. Aucune n'a été regardée. Elles sont **plus petites** que celles du réglage, donc plus difficiles. Tous leurs mois sont jugés, de huit mois avant à huit mois après.

99. **Les arrêts longs se trouvent** : au moins la moitié des mois sans production, sur trente au moins.
100. **Peu de fausses alertes** : au plus 15 % des mois normaux, sur cinquante au moins.
101. **La note classe bien** : 0,80 ou plus.

**Même s'ils sont tenus, ce ne sera pas une alarme.** Un arrêt d'un mois est rare : à 10 % de fausses alertes, presque toutes les alertes d'un pays entier seraient fausses. L'usage visé est la **confirmation** : une machine déjà vue de travers par `eolien stopped`, puis regardée sur Sentinel-2.

### Essai 45, résultat : manqué, les machines moyennes sont trop petites

2 686 vues de 53 machines, dont 36 avec un mois sans production assez vu (`results/sentinel_mois_jugement.csv`, `results/sentinel_mois_bilan.json`).

- **Critère 99 : manqué, 1 mois trouvé sur 75.** Il en fallait la moitié.
- **Critère 100 : tenu, 3 fausses alertes sur 156.** Sans valeur : la règle n'y signale presque rien.
- **Critère 101 : manqué, 0,70** pour 0,80 demandés.

**Pourquoi, vraisemblablement** : une pale de 30 m couvre trois pixels de Sentinel-2. L'éclat gagné à l'arrêt se noie dans le sol, et la note reste sous un seuil réglé sur des machines de 70 m et plus. La note garde un peu de sens (0,70, contre 0,5 au hasard), pas assez pour servir.

**Ce qui reste établi** : sur des machines de 82 à 92 m, l'arrêt se voit en un seul passage, avec trop de fausses alertes pour une alarme (essai 44). **Ce qui n'est pas établi** : la durée d'un arrêt, sur n'importe quelle machine. La règle des mois n'a été jugée que sur des machines moyennes ; pour les grandes, elle n'a que son réglage.

## Essai 46 : la preuve des pannes, sur les grandes éoliennes

Écrit le 29 décembre 2026 à 13 h 58 UTC, programme et seuil compris (`scripts/121_sentinel_neighbours.py`, `results/sentinel_voisines_modele.json`), avant de chercher les images de jugement. **Pourquoi** : `eolien stopped` dit qu'une machine est de travers, pas qu'elle est en panne.

**La règle.** La note de l'essai 45, sans rien changer. Nouveau : dans chaque image, on retire la médiane des notes des **autres machines du même modèle, à moins de 4 km**. Une machine est signalée pour un mois si la médiane de ses écarts, sur deux vues nettes ou plus, dépasse 1,88. Ce seuil laisse passer 5 % des mois où les machines des trois parcs britanniques tournaient. Il a été réglé en notant chaque parc avec les deux autres.

**Pourquoi les voisines** : en marche, la note habituelle va de −5,5 à +1 selon le modèle. Un seuil commun ne pouvait pas convenir, d'où les 17 % de fausses alertes de l'essai 44.

**Le rodage**, sur les machines danoises de l'essai 43 : de 80 à 100 m, 8 mois arrêtés signalés sur 12, et 8 mois normaux sur 151. Plus petites ou plus grandes, c'est mauvais : 27 % trouvés, 10 % de fausses alertes. **La règle n'est donc jugée que de 80 à 100 m**, la taille des parcs de réglage. Essayé sans gain : ramener les machines à la même échelle, un fond pris à plus de trois mois, comparer aux seules voisines les plus basses.

**La vérité, enfin directe.** L'exploitant de Hill of Towie publie la durée d'arrêt de chaque machine, toutes les dix minutes, d'après ses capteurs et son journal ([Zenodo](https://zenodo.org/records/25017004), CC BY 4.0). On y lit de vraies longues pannes, dont une de 173 jours. **Le jugement**, une seule fois :

- **Hill of Towie, de février à novembre, 2017 à août 2024**, dans les seuls mois que l'essai 44 n'avait pas ouverts. Le parc a servi au réglage ; ces dates, non.
- **Des machines danoises jamais regardées**, de 80 à 100 m, pour les fausses alertes. Les arrêts y sont trop rares pour juger le reste.

102. **Les pannes se trouvent** : au moins 60 % des mois où l'exploitant déclare la machine arrêtée à tous les passages, sur huit mois au moins.
103. **Peu de fausses alertes** : au plus 5 % des mois sans arrêt déclaré à aucun passage, sur deux cents au moins.
104. **Les longues pannes ne passent pas inaperçues** : au moins trois sur quatre, parmi celles de quatorze jours ou plus assez vues, sont signalées au moins un mois. Il en faut quatre.
105. **Ailleurs aussi, peu de fausses alertes** : au plus 6 % des mois normaux des machines danoises neuves, sur cent au moins.

**Ce que cela ne prouverait pas** : que la règle trouve les pannes d'un parc absent du réglage. Seul le rodage danois va dans ce sens, sur 12 mois.

### Essai 46, résultat : non prouvé, trop peu de pannes vues et trop de fausses alertes au Danemark

426 passages sur Hill of Towie et 24 groupes de machines danoises (`results/sentinel_voisines_pannes.csv`, `results/sentinel_voisines_jugement.csv`, `results/sentinel_voisines_bilan.json`).

- **Critère 102 : manqué.** Trois mois de panne seulement ont été assez vus, il en fallait huit ; un seul est signalé.
- **Critère 103 : tenu.** 8 fausses alertes sur 218 mois sans arrêt, 3,7 % pour 5 % permis.
- **Critère 104 : manqué.** Trois longues pannes assez vues, il en fallait quatre ; une seule est signalée.
- **Critère 105 : manqué.** 10 fausses alertes sur 94 mois normaux au Danemark, 11 % pour 6 % permis. Il fallait aussi cent mois.

**Notre erreur** : les critères 102 et 104 demandaient plus de cas que les images n'en donnaient. L'Écosse est nuageuse, et un mois y a rarement deux vues nettes. Compter d'abord les vues nettes, sans ouvrir les notes, l'aurait montré.

**Après coup, donc sans valeur de preuve** :

- **Passage par passage**, dans les mêmes mois jamais ouverts : 24 arrêts sur 38 trouvés, 71 fausses alertes sur 847 (8 %), classement de 0,93. Le signal existe bien.
- **Un arrêt pris en entier**, tous passages réunis, plutôt que mois par mois : 9 arrêts d'une semaine ou plus sur 14 dépassent le seuil. Parmi les 5 hors des mois déjà ouverts, 4 le dépassent, de 19 à 173 jours. Le cinquième, 65 jours, reste juste en dessous.
- **Plus on a de passages, moins on se trompe** : 4,4 % de fausses alertes avec deux passages de suite, 2,2 % avec cinq.

**Ce qu'on en retient** : comparer aux voisines ramène les fausses alertes de 17 % à environ 4 % dans un parc qui a servi au réglage, pas ailleurs. **Rien n'est ajouté à l'outil.** Pour une vraie preuve, il faudrait un parc neuf, avec ses arrêts publiés, et juger chaque arrêt en entier.

## Essai 47 : ne plus lire une éolienne à l'envers

Écrit le 29 décembre 2026 à 14 h 21 UTC, pendant que les photos d'apprentissage se téléchargent. Aucun nouveau réseau n'a encore lu une photo danoise. Programme : `scripts/122_nacelle_tail.py`.

**Une erreur à corriger d'abord.** Nous avions écrit que l'idée des chercheurs qui apprennent la proue des bateaux se transposait au « moyeu », jamais essayé. C'est faux : l'outil a depuis longtemps un réseau qui trouve le moyeu (`hub`), et lit l'angle centré dessus. Ce qui n'a pas été essayé, c'est un **second point : l'arrière de la nacelle**.

**D'où viennent les erreurs.** Sur les 442 machines du cinquième essai mesurées à moins de 10 minutes, le réseau de la machine en lit une vingtaine à l'envers. L'ombre en rattrape presque toutes. Si on décale exprès le moyeu de 6 m vers l'arrière, les erreurs doublent : le réseau juge le sens d'après la place du moyeu.

**L'essai.** Un petit réseau à part, parti du réseau livré, dessine deux cartes : où est le moyeu, où est l'arrière de la nacelle. Il ne sert qu'à **choisir entre les deux sens** de l'angle déjà lu : l'angle ne peut pas devenir moins précis. Il apprend sur des photos d'avion et des images SPOT de France, où la direction des voisines sert de vérité, et sur le laser espagnol. Les photos lues à l'envers par le réseau livré comptent six fois plus.

**Le témoin.** Le réseau livré, simplement affiné sur les mêmes images, aussi longtemps, sans les deux points. Sans lui, on ne saurait pas si le gain vient des points ou des images : les réseaux de l'essai précédent (`docs/protocole_reseau.md`) passaient déjà de 22 à 15 lectures à l'envers.

**Le réglage.** Un seul nombre par réseau, le poids de son avis face à celui du réseau livré, ajusté sur un cinquième des lieux gardé de côté et sur le cinquième essai laser, déjà ouvert.

**Le jugement**, une seule fois : 8 856 photos d'avion danoises de 1 780 machines (`results/sens_danemark.csv`). Aucune photo danoise n'a servi à apprendre. La vérité est la direction moyenne de quatre voisines ou plus, bien lues, d'accord à 10° près, au même quart d'heure. « À l'envers » veut dire à plus de 150° des voisines. Quelques machines y sont peut-être vraiment : elles comptent contre toutes les versions de la même façon.

106. **Moins de lectures à l'envers** : au moins un tiers de moins que le réseau livré, et l'intervalle à 95 % de la baisse ne touche pas zéro (tirage des machines au sort).
107. **Grâce aux points** : moins de lectures à l'envers que le témoin, intervalle à 95 % au-dessus de zéro.
108. **Sans abîmer les lectures nettes** : parmi celles dont la confiance est de 0,8 ou plus, pas davantage à l'envers qu'avant.

**Limites connues d'avance** : le Danemark est vu d'avion, pas de satellite. Le jugement porte sur le réseau de la machine seul. Dans l'outil entier, l'ombre corrige déjà la plupart de ces erreurs : le gain y sera plus petit, et il faudra le mesurer avant toute livraison.

### Essai 47, résultat : le second point n'aide pas, un simple réentraînement fait mieux

8 856 photos danoises de 1 780 machines (`results/sens_lectures_*.csv`, `results/sens_reglage.json`, `results/sens_bilan.json`).

| | Lues à l'envers | Dont confiance de 0,8 ou plus |
|---|---|---|
| Réseau livré | 146 | 55 |
| Avec les deux points | 116 | 51 |
| Témoin : même apprentissage, sans les points | 96 | 53 |

- **Critère 106 : manqué.** 30 erreurs de moins, soit 21 % ; il en fallait 33 %. La baisse est réelle (intervalle à 95 % : 17 à 44).
- **Critère 107 : manqué, et à l'envers.** Les points font 20 erreurs **de plus** que le témoin (8 à 33).
- **Critère 108 : tenu.** 51 lectures nettes à l'envers, contre 55.

**Ce qu'on en retient** : l'idée est abandonnée. Après coup, le témoin corrige 58 lectures et en gâte 8, soit un tiers d'erreurs en moins. Mais il n'était pas le candidat, il ne change presque rien aux lectures nettes, et l'ombre rattrape déjà la plupart de ces erreurs dans l'outil entier. Il faudrait le rejuger sur d'autres photos, dans l'outil complet. **Rien n'est livré.**

## Essai 48 : voir un long arrêt, pris en entier

Écrit le 29 décembre 2026 à 14 h 29 UTC, programme et seuil compris (`scripts/123_german_stops.py`), avant de chercher une seule image des machines allemandes. **Pourquoi** : l'essai 46 a manqué de pannes, et l'après-coup montrait qu'un arrêt se voit mieux en entier que mois par mois.

**La vérité.** Le registre officiel allemand des éoliennes note les arrêts provisoires, avec leur date de début et de reprise ([Marktstammdatenregister](https://www.marktstammdatenregister.de/), © Bundesnetzagentur, licence libre avec mention de la source ; [copie du 9 février 2025](https://zenodo.org/records/14843222)). On garde les machines de 70 m de rotor ou plus, arrêtées 21 jours ou plus, avec au moins trois voisines de même taille à moins de 4 km. Il en reste **sept**, dans `data/arrets_allemands.csv`. Une seule de ces sept a un arrêt de moins de trois mois.

**La règle.** Même note que l'essai 46, et même retrait de la médiane des voisines dans la même image. Nouveau : la machine est comparée **à elle-même**, sur tout l'arrêt d'un coup. Le *saut* est la médiane de ses écarts pendant l'arrêt, moins la médiane en dehors. Au-dessus de 2, elle est signalée. Il faut huit vues nettes des deux côtés. Le fond n'est jamais pris pendant l'arrêt, sinon un arrêt de deux ans s'effacerait.

**Le réglage**, sur les machines danoises et écossaises des essais 43 à 46, déjà vues : avec huit vues ou plus, 7 machines arrêtées sur 7 dépassent 2. Parmi des suites de vues de machines en marche, 3,8 % le dépassent avec 8 vues, 0,9 % avec 16. Le fond hors de l'arrêt n'a été essayé que sur quatre arrêts écossais, trop peu vus pour le juger.

**Le témoin.** Les voisines, dans la même période et avec la même règle : elles ne devraient pas sauter.

109. **Les longs arrêts se voient** : au moins 70 % des arrêts assez vus sont signalés. Il en faut cinq.
110. **Les voisines, non** : au plus 5 % des voisines dépassent 2 pendant le même arrêt. Il en faut vingt-cinq.
111. **La machine arrêtée sort du lot** : elle a le plus grand saut de son groupe dans au moins 70 % des cas.

**Limites connues d'avance** : sept arrêts, c'est peu, et deux sont dans le même parc à la même date. Les dates sont déclarées par les exploitants. La règle connaît d'avance la période de l'arrêt : elle confirme une panne, elle ne la découvre pas.

### Essai 48, résultat : pas assez de vues pour conclure, mais les arrêts vus ressortent tous

1 512 passages, dont 290 comptés deux fois car deux machines sont dans le même parc (`results/arrets_allemands_vues.csv`, `results/arrets_allemands_bilan.json`).

- **Critères 109, 110 et 111 : non tenus, faute de cas.** Deux arrêts seulement ont huit vues nettes, il en fallait cinq ; six voisines, il en fallait vingt-cinq.
- **Ces deux arrêts sont trouvés**, avec des sauts de 2,6 et 2,4. Chacun est le plus grand de son groupe, et aucune voisine ne saute (de −1,4 à 0,5). Mais c'est le même parc et la même date.

**Notre erreur, encore** : nous avions compté les vues nettes avant de juger, mais pour le groupe entier, pas pour la machine arrêtée. Le filtre de netteté rejette ici plus de la moitié des vues.

**Après coup, donc sans valeur de preuve** : avec un filtre moins sévère (0,5 au lieu de 0,7), cinq arrêts sont jugeables. **Quatre dépassent le seuil, et ces quatre-là sont chacun premiers de leur groupe** ; une voisine sur 34 le dépasse aussi. La cinquième machine, une V80, ne ressort pas. Une réserve : sur les machines danoises déjà connues, ce filtre plus large n'aide pas, 6 arrêts trouvés sur 9 au lieu de 5 sur 5.

**Corrigé le même jour, en regardant les images** : un de ces quatre cas ne compte pas. La 3.4M104 n'a plus d'ombre de mât pendant son « arrêt » : c'est un chantier, pas un rotor immobile. La 3,2 M 114 montre aussi un chantier à la fin. **La note confond un sol nu très clair avec des pales arrêtées.** Les deux NM72 du verdict officiel, elles, sont bien debout, avec leur ombre, pendant tout l'arrêt.

**Ce qu'on en retient** : un indice, pas une preuve, et une règle à ne jamais utiliser sans vérifier que la machine est encore debout (essai 49). Il faudrait d'autres arrêts : le registre complet de décembre 2026 en contient sans doute, mais son serveur coupe la connexion à notre machine de calcul.

## Essai 49 : cette éolienne est-elle encore debout ?

Écrit le 29 décembre 2026 à 15 h 01 UTC, programme et seuils compris (`scripts/124_final_stops.py`), avant de chercher une seule image des 46 lieux de jugement. **Pourquoi** : l'essai devait montrer des machines arrêtées. En le réglant, nous avons vu que la plupart étaient vite démontées, et que **l'ombre du mât se lit sur Sentinel-2**, gratuit, tous les quelques jours. Savoir si une machine existe encore sert à tout le reste : les registres et les cartes se trompent, et l'essai 36 avait manqué ce but de peu avec des photos d'avion.

**Les machines.** Le registre allemand date les arrêts définitifs. 81 lieux ont une à quatre machines de 70 m de rotor ou plus arrêtées pour toujours, près d'au moins trois voisines semblables qui tournaient encore sept mois après (`data/arrets_definitifs.csv`). 35 lieux tirés au sort ont servi au réglage, 46 servent à juger.

**La règle.** Deux mesures par image, sans réseau ni apprentissage :

- **l'ombre** : la ligne où le soleil doit poser l'ombre du mât est-elle plus sombre que ses deux côtés ?
- **l'éclat** : reste-t-il un point blanc au pied du mât ?

La position du mât est recalée de 40 m au plus sur une vue sur deux d'avant l'arrêt. L'habitude de la machine se mesure sur les autres. Un an après l'arrêt (360 à 560 jours), on prend la médiane des vues, rapportée à l'habitude : deux tiers pour l'ombre, un tiers pour l'éclat. **Sous la moitié, la machine est dite disparue.** Il faut huit vues avant, six après, et une ombre d'au moins 50 m.

**La vérité**, lue au registre **le jour même**, machine par machine. « Démontée » : arrêtée pour toujours 300 jours au moins avant la première image, sans autre machine en service à moins de 150 m. « En service » : toujours en service aujourd'hui, ou arrêtée après la dernière image. Le reste est écarté : le registre donne la date d'arrêt, pas celle du démontage.

**Le réglage** : 35 machines démontées sur 39 dites disparues, 2 en service sur 146. Choisi parmi une cinquantaine de variantes, donc un peu flatteur. Six machines de Dinklage, dites disparues alors que notre copie de février les donnait en service, étaient bien arrêtées pour toujours le 15 juin 2026 d'après le registre du jour.

112. **Les machines démontées se voient** : au moins 85 % sont dites disparues. Il en faut 25, dans 12 lieux.
113. **Les machines en service ne sont pas déclarées disparues** : 3 % au plus. Il en faut 100.
114. **La règle s'applique souvent** : au moins 60 % des machines qui ont des images avant et après sont jugeables.

**Limites connues d'avance** : une machine arrêtée peut rester debout plus d'un an, et comptera comme une erreur. Une remplaçante trop récente pour notre copie du registre aussi. Près de l'équateur, l'ombre de midi est trop courte. Les petites machines ne sont pas jugées : ici, les rotors font 70 m ou plus.

### Essai 49, résultat : la disparition se voit, mais un critère est manqué de deux machines

46 lieux jamais ouverts, 339 machines jugées sur 383 qui avaient des images (`results/mats_jugement.csv`, `results/mats_registre.csv`, `results/mats_bilan.json`).

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 112. Machines démontées dites disparues | 85 % | 47 sur 57, soit 82 % | **manqué** |
| 113. Machines en service dites disparues à tort | 3 % au plus | 5 sur 235, soit 2,1 % | tenu |
| 114. Machines jugeables | 60 % | 339 sur 383, soit 89 % | tenu |

**Après coup, donc sans changer le verdict** : une IA a regardé les 15 erreurs. Sur au moins quatre des dix machines « démontées » mais non signalées, **un mât est bien debout un an après, avec son ombre** : l'ancienne machine, ou une remplaçante que notre copie du registre ne connaît pas. Sur les cinq fausses alertes, une haie, un nuage mal filtré ou une ombre tombée sur un champ sombre cachent le mât.

**Ce qu'on en retient** : avec des images gratuites et mondiales, sans apprentissage, on sait dire si une grande éolienne est encore là, avec environ une fausse alerte sur cinquante. C'est utile pour nettoyer une carte ou un registre. **Ce que cela ne prouve pas** : que cela marche hors d'Allemagne, sur de petites machines ou près de l'équateur. Et une machine disparue n'est ni en panne, ni mal réglée. Rien n'est ajouté à l'outil.

## Essai 50 : ces éoliennes de travers toutes les années le sont-elles vraiment ?

Écrit le 29 décembre 2026, avant d'ouvrir une photo de 2019 de ces machines. Programme : `scripts/125_danish_askew.py`.

**La question.** L'essai 27 avait cherché des défauts au Danemark en partant de la production. Personne n'a fait l'inverse : partir de l'image. Les photos de 2017, 2021, 2023 et 2025 sont déjà lues (essais 27, 34 et 36). En les relisant, sans 2019, 901 machines ont au moins trois années, et **97 s'écartent de leurs voisines du même côté à chaque fois, de 7° ou plus en valeur médiane** (`data/danemark_de_travers.csv`). Sur une première version de cette liste, 2019 comprise, on en comptait 106, quand le hasard en donnait 65 en moyenne et rarement plus de 78. Une partie est donc réelle, mais on ne sait pas laquelle.

**Le contrôle.** Les photos de 2019 de ces 97 machines et de leurs voisines, jamais ouvertes. Une machine dont la photo de 2019 avait déjà été lue est écartée d'avance. L'écart se mesure comme avant : direction de la machine, moins la médiane d'au moins trois voisines photographiées à moins de 15 minutes. Si les écarts étaient du hasard, 2019 tomberait autant d'un côté que de l'autre.

115. **Encore du même côté** : en moyenne, 2,5° ou plus du côté attendu, et l'intervalle à 95 % (parcs tirés au sort) au-dessus de zéro.
116. **Deux fois plus souvent que l'inverse** : les machines à 5° ou plus du côté attendu sont au moins deux fois plus nombreuses que celles à 5° ou plus de l'autre côté.
117. **Au moins cinq machines solides** : quatre années avant 2019, puis 5° ou plus du même côté en 2019, et 8° ou plus en médiane sur le tout. Le hasard, imité en mélangeant les écarts de 2019, doit en donner trois fois moins.

**Ce que cela ne prouvera pas.** Un écart durable peut venir du vent dévié par un bois ou une colline, ou du sillage des voisines, et pas d'un mauvais réglage. **La production ne peut pas trancher ici** : sur ces 97 machines, 23 seulement ont leur propre compteur, et une seule a trois voisines du même modèle comptées à part.

### Essai 50, résultat : un vrai signal, mais aucune machine à nommer

65 des 97 machines ont pu être mesurées en 2019, dans 50 parcs (`results/travers_2019.csv`, `results/travers_bilan.json`).

- **Critère 115 : manqué, d'un centième.** En moyenne, 2,49° du côté attendu, il en fallait 2,5. L'intervalle à 95 % est bien au-dessus de zéro (0,5 à 4,4).
- **Critère 116 : tenu.** 22 machines retombent à 5° ou plus du même côté, 8 de l'autre.
- **Critère 117 : manqué.** Quatre machines « solides », et le hasard en donnerait 2,5.

**Ce que cela établit.** Une partie de ces machines s'écarte durablement de ses voisines : le hasard ne ferait pas 22 contre 8. **Ce que cela n'établit pas** : lesquelles, ni pourquoi. Cinq photos en huit ans, quand le vent du moment fait bouger chaque écart d'une dizaine de degrés, ne suffisent pas à désigner une machine. Les photos danoises refaites chaque printemps le permettraient : elles demandent une autre clé gratuite.

### Pour l'Allemagne, une piste ouverte puis à moitié fermée

Les gestionnaires du réseau allemand publient la production **de chaque éolienne, mois par mois** ([netztransparenz.de](https://www.netztransparenz.de/de-de/Erneuerbare-Energien-und-Umlagen/EEG/EEG-Abrechnungen/EEG-Jahresabrechnungen/EEG-Bewegungsdaten)), reliée au registre officiel par une clé. Sur 13 941 machines qui ont trois voisines identiques, **12 416 portent le chiffre du parc divisé à parts égales** : il ne dit rien d'une machine. Un second calcul, qui accepte des voisines moins nombreuses et repère aussi les partages selon une part fixe, donne environ 2 200 machines vraiment comptées à part, dans tout le pays. **La machine suspecte d'Allemagne n'en est pas** : le chiffre de ses voisines est le même pour toutes, au kilowattheure près. La sienne n'a pas été regardée, elle ne prouverait rien. Les autres restent à essayer.

## Essai 51 : l'image désigne, le compteur juge, en Allemagne

Écrit le 29 décembre 2026, avant de lire une photo des machines jugées et avant de regarder leur production. Programme : `scripts/126_german_askew.py`. **Le but** : une éolienne trouvée de travers par l'image seule, puis confirmée par une mesure au sol.

**Les machines.** Rhénanie-Palatinat et Mecklembourg-Poméranie : ces deux Länder publient leurs photos d'avion année par année, à 20 cm. On juge les éoliennes de 60 m de rotor ou plus, mises en service avant 2019, qui ont **leur propre compteur** (leur production mensuelle n'est pas une part fixe de celle d'une autre) et au moins deux voisines de même taille à moins de 3 km. Il y en a **120**, plus 462 voisines à lire (`data/allemagne_comptees.csv`). Le compteur d'une voisine peut être celui de son parc : c'est alors une moyenne, une bonne référence.

**L'image.** Toutes les séries de 2006 à 2025. L'écart d'une machine est sa direction moins la médiane d'au moins trois voisines dans la même série. *Désignée* : cinq années ou plus, 80 % du même côté, 7° ou plus en médiane.

**Le compteur.** Production de 2024, puis de 2025, face à la médiane des semblables, mois de panne écartés. On en retire la perte de sillage calculée (modèle de Jensen, vent ERA5), avec un seul coefficient réglé sur les machines non désignées. Au Danemark, sur 28 machines non désignées, l'écart ordinaire était de 6 %. Un défaut de 10° coûte 3 à 5 %.

118. **Les désignées produisent moins** : au moins 2 points de moins que les autres, intervalle à 95 % (parcs tirés au sort) au-dessus de zéro, avec dix désignées au moins.
119. **Au moins un cas** : désignée à 8° ou plus, et 4 % de perte ou plus en 2024 **et** en 2025. Le nombre attendu par hasard (désignées à 8° multipliées par la part de toutes les machines en perte) doit être de 0,2 au plus. Le cas est ensuite revu à l'œil sur chaque photo.

**Limites connues d'avance.** 120 machines, c'est peu : si 10 % sont désignées, le groupe suffit à peine, et le hasard peut dépasser 0,2. La direction de l'écart et la perte peuvent aussi venir ensemble d'un bois ou d'une colline. Déjà vu : quatre voisines, pour régler le téléchargement.

### Essai 51, résultat : trop peu de machines mesurées, et un faux cas

3 366 photos lues (`results/allemagne_ecarts.csv`, `results/allemagne_production.csv`, `results/allemagne_bilan.json`).

- **Critère 118 : manqué, faute de machines.** Six machines seulement sur 120 ont cinq années mesurées, cinq avec leur production, et une seule est désignée. Il en fallait dix. Ces photos sont des mosaïques : deux voisines y viennent souvent de deux vols, et leurs directions se contredisent quatre fois sur dix.
- **Critère 119 : tenu sur le papier, mais le cas n'est pas retenu.** La machine désignée (49,8397 ; 6,5451, une E-82 en Rhénanie-Palatinat) est à 12° à gauche de ses voisines en médiane sur cinq années, et perd 12 % puis 24 %. **Sa perte a une autre cause** : sa tour fait 108 m, celle des E-82 voisines 138 m, elle reçoit donc moins de vent. Face aux deux V 90 de même hauteur, à moins de 1 200 m, elle fait jeu égal (19,9 % de sa puissance en 2024 contre 19,0). Et un défaut de 12° coûte environ 5 %, pas 24. Notre règle aurait dû comparer des tours de même hauteur ; et le hasard, estimé sur cinq machines, ne voulait rien dire.

**Ce qu'on en retient.** L'écart ordinaire de production entre machines allemandes semblables est de 13 %, après correction du sillage. Un défaut de 10° en coûte 3 à 5 : **la production d'une seule machine, un an ou deux, ne peut pas prouver un défaut de cette taille.** Il faudrait voir l'écart disparaître sur l'image au moment où la production remonte.

## Essai 52 : un parc au défaut mesuré puis corrigé, relu sur les images

Écrit le 29 décembre 2026 à 17 h 20 UTC, **avant d'ouvrir une seule direction lue sur ce parc**. Déjà regardé : les dates, le nombre de lectures acceptées et la présence des machines. Programme : `scripts/127_corrected_farm.py`.

**Le défaut est public.** En avril 2020, [Vaisala publie](https://www.vaisala.com/en/case/optimizing-wind-farm-performance-windcube-nacelle-mounted-lidar) qu'un laser posé sur les nacelles a trouvé quatre éoliennes de travers, de **−8,8° en moyenne**, dans un parc de l'exploitant Valeco : 12 MW, terrain simple, mis en service depuis peu. Le défaut a été corrigé, puis la correction vérifiée au laser. Ni le nom du parc ni les dates ne sont donnés.

**Le parc, par déduction.** Champs Perdus, à Hangest-en-Santerre (Somme) : quatre Alstom ECO 110 de 3 MW, à Valeco, en service depuis le 20 octobre 2014, dans une plaine. Nous n'avons trouvé aucun autre parc de quatre machines de 3 MW chez cet exploitant avant 2020, mais aucune source ne fait le lien. Ce sont les machines 7, 10, 13 et 14 du parc `1163_1` : absentes le 23 juin 2014, présentes le 10 septembre 2015, et leur centre est à moins de 30 m du point publié.

**La mesure.** Tout est déjà lu (`results/france_lectures.csv.gz`, essai sur la France). Écart du parc : direction médiane des quatre machines, moins celle des machines des autres parcs à moins de 10 km, sur la même prise du satellite SPOT (1,5 m). Au moins trois machines et huit voisines. *Avant* : 2015 et 2016. *Après* : 2020 à 2025. Entre les deux, la date de correction est inconnue : montré, pas jugé. Le sens de « −8,8° » n'est pas défini dans le document : les deux côtés comptent.

**Le hasard.** Le même calcul sur tous les autres groupes de quatre machines voisines de France qui ont ces dates.

120. **Avant, le parc est de travers** : 5° ou plus en moyenne sur 2015 et 2016, du même côté aux deux dates.
121. **Après, il est droit** : 3° au plus en moyenne.
122. **Ce n'est pas le hasard** : le changement fait 5° ou plus, et 5 % au plus des autres groupes (50 au moins) changent autant.

Il faut les trois. **Ce qui peut manquer** : si la correction date d'avant septembre 2015, aucune image ne montre le défaut, et l'essai ne dira rien. Deux dates « avant », c'est peu.

### Essai 52, résultat : manqué, cette comparaison est trop bruyante

Lectures du parc date par date dans `results/parc_corrige.csv`, verdict dans `results/parc_corrige_bilan.json`.

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 120. De travers avant | 5° ou plus en moyenne, même côté | −6,2° puis +8,9°, soit +1,4° | **manqué** |
| 121. Droit après | 3° au plus | −1,9° | tenu |
| 122. Pas le hasard | changement de 5° ou plus, rare ailleurs | 3,2°, et 77 % des 539 autres groupes changent autant | **manqué** |

**Le défaut mesuré au laser ne se voit pas sur nos images.** La raison est simple : d'un groupe de quatre machines à l'autre, le changement ordinaire entre les deux périodes est de 16°, deux fois le défaut cherché. Deux dates « avant » ne suffisent pas, et comparer un parc à ses voisins jusqu'à 10 km ajoute le vent qui change d'un endroit à l'autre. Le nom du parc est aussi notre déduction, pas une information publiée.

**Ce qu'on en retient** : ne plus comparer un parc à un autre. Il faut comparer une machine à ses voisines du même parc, sur beaucoup de dates.

## Essai 53 : Taïwan, l'image désigne et d'autres vols confirment

Écrit le 29 décembre 2026 à 17 h 30 UTC, programme et seuils compris (`scripts/128_taiwan_askew.py`), avant de lire une seule machine jugée. Déjà regardé : une éolienne privée (24,5918 ; 120,7155), pour savoir si les photos se lisent. Elle est écartée. **Le but** : trouver nous-mêmes une éolienne mal alignée, puis la prouver.

**Pourquoi Taïwan.** L'État y publie sans inscription des photos d'avion d'environ 15 cm, refaites tous les deux ou trois ans depuis 2008, avec l'année du vol écrite dans l'image ([NLSC](https://maps.nlsc.gov.tw/)). L'ombre du mât y est nette : elle dit si deux voisines ont été prises au même moment, ce qui manquait en Allemagne. Et la compagnie nationale publie la production de **chacune** de ses éoliennes, mois par mois, de 2016 à 2026 ([data.gov.tw, 29961](https://data.gov.tw/dataset/29961)).

**L'image désigne.** Treize séries annuelles, une même photo reprise ne comptant qu'une fois. L'écart d'une machine est sa direction moins la médiane d'au moins trois voisines à moins de 3 km, dans la même série **et avec la même ombre, à 6° près**. *Désignée* : cinq vols ou plus, 80 % du même côté, 7° ou plus en médiane. Ce sont les seuils de l'essai 51.

**La réserve.** Les fonds de carte au 1/5000 du même service viennent d'autres photos. Ils ne seront ouverts qu'après publication de la liste des désignées.

123. **Plus que le hasard** : cinq désignées ou plus, et au moins deux fois plus que si le côté de chaque écart était tiré au sort.
124. **La réserve va dans le même sens** : 3,5° ou plus en moyenne du côté attendu, sur cinq désignées ou plus, avec un intervalle à 95 % (parcs tirés au sort) au-dessus de zéro.
125. **Au moins une machine solide** : 8° ou plus en médiane, et 5° ou plus du même côté à **chaque** vol de la réserve.

**Ce que cela ne prouvera pas.** Une machine solide sera « de travers sur l'image », rien de plus. Avant de parler de mauvais réglage, il restera à la revoir à l'œil sur chaque photo, à vérifier que l'écart tient par vents différents, sans bois, colline ni sillage pour l'expliquer, et à ouvrir sa production si elle en a une. Une règle à part sera écrite pour cela.

### Essai 53, résultat : deux machines passent la règle, aucune n'est mal réglée

4 281 lignes lues ; 119 machines mesurées sur cinq vols ou plus, 4 désignées (`results/taiwan_designees.csv`, `results/taiwan_bilan.json`).

| Critère | Demandé | Obtenu | |
|---|---|---|---|
| 123. Plus que le hasard | 5 désignées, deux fois le hasard | 4, quand le hasard en donne 3,1 | **manqué** |
| 124. La réserve va dans le même sens | 5 désignées revues, 3,5° ou plus | 3 revues, 9,1° (6,7 à 14,0) | **manqué**, faute de machines |
| 125. Au moins une solide | 8°, puis 5° à chaque vol de réserve | deux | tenu |

**Les deux « solides » sont écartées, par les contrôles annoncés d'avance :**

- **24,0949 ; 120,3809** (côte de Changhua, une V80). À gauche de ses voisines de 9 à 14° sur six vols, dont les deux de la réserve : beau, mais **seulement par vent du nord**. Face aux machines de sa propre rangée, elle est dans l'axe par vent de nord-ouest (2025) et 7° à droite par vent de sud-ouest (2023). Un mauvais réglage resterait du même côté par tous les vents. C'est l'endroit qui dévie le vent : elle est au bout d'une digue.
- **24,6002 ; 120,7315** (collines de Miaoli). Face à ses deux voisines les plus proches, à 144 et 251 m, l'écart change de signe d'un vol à l'autre.

**Ce qu'on en retient.** Les photos de Taïwan sont les meilleures vues jusqu'ici, et l'outil les lit très bien. Mais cinq à huit vols ne suffisent pas à séparer un défaut du relief et des digues. **La règle doit exiger des vents différents dès le départ**, pas seulement en contrôle final.

## Essai 54 : à Taïwan, le compteur désigne et l'image explique

Écrit le 29 décembre 2026 à 18 h 16 UTC, programme et seuils compris (`scripts/129_taiwan_meters.py`), **avant d'ouvrir la production**. Déjà vu : le nom des colonnes, la liste des parcs et des numéros, trois lignes de janvier 2016. **Pourquoi** : partir de l'image désigne surtout du relief. Le compteur, lui, ne voit pas le relief quand on compare une machine à elle-même.

**Le compteur désigne.** Production officielle de chaque éolienne de Taipower, mois par mois, de 2016 à 2026. Chaque machine est divisée par la médiane de ses sœurs (même parc, même modèle, même hauteur), puis par sa propre habitude. Seuls comptent les mois où elle a tourné au moins 80 % des heures de ses sœurs : une panne franche est donc écartée. *Épisode* : six mois utiles de suite ou plus, où chaque fenêtre de six mois perd 7 % ou plus, et au moins quatre fois ce que le bruit de la machine expliquerait. Sur un parc inventé, la règle retrouve les pertes de 12 % ou plus et n'accuse presque personne à tort.

**L'image explique.** La liste des épisodes est publiée d'abord. Ensuite seulement, on relie chaque numéro à une position (ordre géographique, modèle et village donnés par [Taipower](https://data.gov.tw/dataset/17141)), et on mesure l'écart de la machine à ses sœurs sur les photos de l'État et sur les images datées de Google Earth, pendant l'épisode et en dehors.

126. **De quoi juger** : au moins trois épisodes ont deux dates d'image ou plus pendant l'épisode, et trois en dehors.
127. **Un défaut d'alignement** : dans au moins un épisode, la machine est à 10° ou plus de ses sœurs, du même côté, à toutes les dates de l'épisode, et à moins de 6° en médiane en dehors.
128. **Pas le hasard** : la même épreuve, passée à toutes les sœurs aux mêmes dates, n'en désigne pas plus de 5 %.

**Limites connues d'avance.** Une perte de 7 % à heures égales peut venir des pales, d'un bridage pour le bruit ou d'un capteur : c'est l'image qui dira si c'est l'orientation. Un défaut de 10° ne coûte que 3 à 5 % : la règle ne verra que les gros, 15° ou plus. Et une machine de travers depuis 2016 sans changement ne sera pas vue.

### Essai 54, résultat : les pertes de production ne viennent pas de l'orientation

176 machines, 17 271 mois utiles, 123 épisodes désignés (`results/taiwan_episodes.csv`), publiés avant de relier les numéros aux photos. 88 machines sont reliées à une position (`data/taiwan_numeros.csv`). **Seules les photos d'État ont servi** ; les images de Google Earth annoncées n'ont pas été utilisées (essai 55). Une photo d'État n'est datée qu'à l'année.

| Critère | Obtenu | |
|---|---|---|
| 126. De quoi juger : trois épisodes à deux dates ou plus, et trois en dehors | 6 épisodes | tenu |
| 127. Un défaut d'alignement | aucun | **manqué** |
| 128. Pas le hasard | rien à juger ; la même épreuve désigne 10 sœurs sur 150, soit 7 % pour 5 % permis | **manqué** |

**Ce qu'on apprend.** Les machines en perte sont à 10° ou plus de leurs sœurs sur 9,3 % des 43 vols pris pendant une perte, et sur 8,7 % des 299 autres vols : aucune différence. Ces pertes de 10 à 50 % à heures égales viennent donc surtout d'autre chose. Souvent, elles sont plus fortes les mois de grand vent (calcul fait après coup), ce qui ressemble à une machine bridée. **Partir du compteur mensuel ne trouve pas les machines de travers.**

## Essai 55 : les mêmes rangées, vues à des dizaines de dates et par tous les vents

Écrit le 29 décembre 2026 à 18 h 31 UTC, programme et seuils compris (`scripts/130_many_dates.py`), **avant de lire les vues**. Déjà vu : une vue récente de Changgong, pour régler le cadrage, sans calculer d'écart ; les lectures de l'essai 53, prises sur d'autres photos. **Pourquoi** : l'essai 53 a échoué parce que cinq à huit vols ne montrent pas assez de vents. Google Earth montre certaines rangées de Taïwan à plus de trente dates datées au jour près, à 0,5 m.

**La règle.** Chaque machine est comparée à la médiane de ses voisines en marche à moins d'un kilomètre (trois au moins), le même jour ; les jours où les voisines sont en désordre sont écartés. Une machine est *désignée* si, pendant huit dates de suite ou plus étalées sur six mois ou plus, elle est à 8° ou plus de ses voisines en médiane, du même côté 85 fois sur 100, au moins cinq fois ce que son propre bruit expliquerait, **et du même côté par deux vents séparés de 45° ou plus** (5° ou plus, trois dates chacun). Sur des rangées inventées, la règle n'accuse personne à tort et retrouve cinq défauts de 14° sur cinq quand le désordre ordinaire est de 5°, mais presque aucun quand il est de 8°.

129. **De quoi juger** : 40 machines ou plus ont douze dates utiles.
130. **Pas le hasard** : au moins une machine désignée, quand le même calcul sur des écarts redistribués entre voisines en désigne 0,2 ou moins.
131. **Une seconde preuve, indépendante** : pour cette machine et cette période, soit les photos d'État (deux vols ou plus) la montrent du même côté de 5° ou plus en médiane, soit sa production officielle baisse face à ses sœurs (`results/taiwan_mois.csv.gz`), comparée au reste du temps.

Un défaut présenté comme exemple devra tenir les trois. Les images de Google Earth sont regardées dans le navigateur, sans usage commercial ; seules les mesures vont dans le dépôt.

**Essai 55 arrêté avant tout résultat.** Les vues étaient prises une par une dans Google Earth, par un programme. À six rangées et 175 captures, ce n'était plus « une poignée » d'images, ce que les règles de Google permettent, mais une collecte. Les captures sont effacées et rien n'en est tiré : les critères 129 à 131 ne sont pas jugés. Des directions ont été lues sur trois rangées (Changgong et Mailiao) sans calculer d'écart ; à l'œil, aucune machine ne sortait du rang. La méthode reste bonne pour des photos libres (`scripts/130_many_dates.py`).

## Essai 56 : l'éolienne du Chili, sur cinq ans d'images jamais lues

Écrit le 29 décembre 2026 à 18 h 53 UTC, programme et seuils compris (`scripts/131_chile_unread_years.py`), **avant de lire ces images**. **Pourquoi** : Taïwan a montré qu'un écart vu par un seul vent ne prouve rien. L'éolienne du Chili (−22,88479 ; −68,96099) passe déjà ce contrôle, mais sur quatre dates de vent d'ouest seulement. Les images de l'essai 3 venaient d'une copie chez Amazon, qui commence là-bas en février 2025. **L'INPE garde les années d'avant** : 53 passages de janvier 2020 à janvier 2025, à 2 m, en CC BY 4.0, jamais lus.

- **La machine est désignée d'avance**, avec son côté (à gauche) et ses quatre plus proches voisines, celles de l'essai 23.
- **Lecture** : l'outil et la chaîne de l'essai 3, sans rien régler. **Écart** : celui de l'essai 23. Trois voisines ou plus d'accord à 20° près ; un écart de plus de 45° ne compte pas.
- **Déjà vu** : 2025 et 2026 par ce satellite (−14,8°, 18 dates sur 19), et sept dates de 2017 à 2023 sur Google Earth (−10°, 7 sur 7). Aucune image de ce satellite avant 2025.

132. **Toujours là** : 20 dates utiles ou plus, −8° ou au-delà en médiane, du même côté 80 fois sur 100.
133. **Par les deux vents** : cinq dates ou plus quand les voisines regardent l'est (0 à 135°) et cinq quand elles regardent l'ouest (180 à 315°), et −5° ou au-delà en médiane pour chacun.
134. **Pas le hasard** : une chance sur mille ou moins si, à chaque date, l'une quelconque des cinq machines tenait son rôle ; et aucune autre machine du parc, face à ses propres voisines, n'a un écart aussi grand sur dix dates ou plus.
135. **Pas une voisine qui trompe** : face à chacune des quatre, prise seule, −5° ou au-delà en médiane sur dix dates ou plus.

**Si les quatre sont tenus**, on dira : cette éolienne est durablement orientée autrement que ses voisines, depuis 2017 au moins, par vent d'est comme par vent d'ouest ; elle a été trouvée par l'image seule, avec notre outil, puis revue sur des images neuves. On dira aussi ce qui manque : aucune mesure au sol, donc ni la cause ni la perte ne sont mesurées.

### Essai 56, résultat : tenu, l'éolienne du Chili est de travers depuis des années

52 passages lus sur 53, du 9 janvier 2020 au 11 janvier 2025. 872 lectures acceptées sur 884. 40 dates utiles pour la machine désignée (`results/chili_2020_bilan.json`).

| Critère | Obtenu | |
|---|---|---|
| 132. Toujours là : 20 dates, −8°, 80 % du même côté | 40 dates, **−13,5°**, 36 sur 40 à gauche | tenu |
| 133. Par les deux vents : −5° pour chacun | vent d'est −17,0° (20 dates, 16 à gauche) ; vent d'ouest −13,5° (15 dates, 15 à gauche) | tenu |
| 134. Pas le hasard | aucun des tirages au sort n'atteint cet écart ; aucune des 16 autres machines non plus, la suivante est à +8,3° | tenu |
| 135. Face à chaque voisine seule : −5° | −6,4°, −18,3°, −13,6°, −14,1° | tenu |

![L'écart de la suspecte, date par date de 2020 à 2026, et celui des 17 machines du secteur](chili_neuf.png)

**Ce qu'on peut dire**, comme prévu dans la règle : cette éolienne est durablement orientée autrement que ses voisines, depuis 2017 au moins, par vent d'est comme par vent d'ouest. Elle a été trouvée par l'image seule, avec notre outil, puis revue sur des images neuves.

**Contrôles faits après coup** (vent d'ERA5 à 100 m, `results/chili_vent.csv`) :

- **Marge** : −17,5 à −11,2° (95 %, en tirant les dates au sort).
- **Deux lectures séparées** : −14,2° au rotor seul, −13,0° à l'ombre seule.
- **Pas seulement quand le vent est faible**, où une machine peut regarder n'importe où : à 5 m/s ou plus, −13,5°, 19 dates sur 19, en comptant 2025 et 2026.
- **Sans réseau** : les dates superposées, tournées selon le vent des voisines, montrent un trait clair penché. L'œil le voit, mais l'angle mesuré sur cette image change trop d'un tirage à l'autre pour faire preuve.

![Les dates superposées, le vent en haut : le trait de la suspecte penche](chili_superposition.png)

**Ce qu'on ne peut pas dire.** Rien n'a été mesuré au sol : ni la cause, ni l'énergie perdue. On ne peut pas écrire « mal réglée » comme un fait : une girouette mal calée est l'explication la plus simple, mais un vent dévié sur place des deux côtés n'est pas totalement exclu. La taille exacte est mal connue : face à la voisine la plus proche, l'écart n'est que de 6°. Enfin, 2017 à 2019 ne reposent que sur les images de Google Earth de l'essai 23.

## Essai 57 : la commande peut-elle dire si un écart vient de la machine ou du vent local ?

Écrit le 29 décembre 2026, programme et seuils compris (`scripts/132_two_winds.py`), **avant de lancer le calcul**. **Pourquoi** : à Taïwan (essai 53), la plus belle des deux machines retenues ne s'écartait que par un seul vent : c'était le lieu, pas la machine. Au Chili (essai 56), l'écart tient par vent d'est et par vent d'ouest. `eolien offsets` doit le dire tout seul.

- **Ce qui est ajouté** : deux colonnes, `winds` et `offset_by_wind`. Le verdict ne change pas. Les dates d'une machine signalée sont partagées en deux vents opposés, d'après la seule direction du parc : 5 dates ou plus de chaque côté, à 90° ou plus l'un de l'autre. « Tient par deux vents » : même côté, et le plus petit écart vaut au moins la moitié du plus grand. Sinon « change avec le vent », ou « un seul vent » s'il manque des dates.
- **L'essai** : les lectures publiées d'Amérique du Sud, des Pays-Bas et de Flandre. Sur chaque machine non signalée, avec 10 dates utiles et deux vents opposés, 15° sont ajoutés, des deux côtés : par tous les vents, comme un défaut, ou par un seul, comme un vent dévié. Idem avec 10°, pour information.
- **Déjà vu** : la réponse donnée aux vraies alertes de ces parcs, pas ce que donnent les défauts ajoutés. Les seuils de la colonne n'ont pas été réglés dessus.

136. **De quoi juger** : 100 machines ou plus.
137. **Un défaut de la machine est reconnu** : parmi les alertes, « tient par deux vents » 80 fois sur 100 ou plus.
138. **Un vent local est démasqué** : parmi les alertes, « tient par deux vents » 10 fois sur 100 ou moins.

Si 137 ou 138 est manqué, les colonnes ne sont pas proposées.

### Essai 57, résultat : tenu, la commande distingue un gros défaut d'un vent local

227 machines essayées, 109 en Amérique du Sud, 118 aux Pays-Bas et en Flandre (`results/deux_vents_bilan.json`). Chiffres de la règle corrigée ([écarts au protocole](#écarts-au-protocole)).

| Critère | Obtenu | |
|---|---|---|
| 136. 100 machines ou plus | 227 | tenu |
| 137. Un défaut de 15° « tient par deux vents » : 80 % des alertes | 368 sur 438, soit 84 % | tenu |
| 138. Un écart de 15° par un seul vent « tient » : 10 % au plus | 34 sur 452, soit 8 % | tenu |

- **À 10°, c'est moins net** (pour information) : 74 % et 21 %. La colonne trie bien les gros écarts, mal les moyens.
- **Sur les vraies alertes de ces parcs, 57 sur 66 n'ont qu'un seul vent** : la question reste ouverte. 6 tiennent, 3 changent avec le vent. Aucune n'est un défaut prouvé.
- **Au Chili, sur toutes les dates, de 2020 à 2026, la commande ne signale qu'une machine sur les 17 lues : la bonne.** −15,9° sur 49 dates ; −16,1° face à l'est, −14,9° face à l'ouest. Son écart est compté face au parc, non aux quatre voisines, d'où la petite différence avec l'essai 56.
- **Limite** : les défauts sont ajoutés aux lectures, pas vus sur le terrain. Un vent dévié du même côté par les deux vents passerait inaperçu.

## Essai 58 : pourquoi l'éolienne du Chili est-elle de travers ?

Écrit le 29 décembre 2026, avant les calculs.

**Le but.** Personne ne peut aller mesurer. Mais chaque cause laisse une trace différente dans les 59 dates déjà lues. On élimine celles dont la trace manque.

**Déjà connu, donc pas une découverte ici** : l'écart existe par vent d'est et par vent d'ouest, chaque année, et quand le vent tourne dans un sens ou dans l'autre ; un calcul du relief et des sillages ne l'expliquait pas (critère 9). **Pas encore regardé** : si la machine suit le vent degré pour degré, si son écart est plus dispersé que celui des autres, s'il dépend de la direction exacte, de la force du vent ou du temps qui passe.

| Cause possible | Trace attendue |
|---|---|
| Girouette mal calée, ou mauvaise correction enregistrée | écart fixe ; la machine suit le vent comme les autres |
| Orientation bloquée ou paresseuse | elle suit moins que les autres ; écart bien plus dispersé |
| Panne intermittente d'un capteur | écart tantôt nul, tantôt grand ; dispersion bien plus forte |
| Usure ou glissement progressif | l'écart grandit avec les années |
| Relief ou sillage d'une voisine | l'écart dépend de la direction du vent |

Mesures, contre la médiane des quatre plus proches voisines comme à l'essai 56, et les mêmes calculs sur les 16 autres machines pour savoir ce qui est normal :

139. **Elle suit le vent.** Quand les voisines tournent d'un degré, elle tourne de 0,9 à 1,1 degré (marge à 95 % comprise dans 0,8 à 1,2).
140. **Son écart n'est pas plus dispersé que la normale.** L'écart absolu médian autour de sa propre médiane ne dépasse pas celui de la plus dispersée des 16 autres.
141. **Son écart ne change pas avec le temps.** La pente, en degrés par an, a une marge à 95 % qui contient zéro et reste dans ±3° par an.
142. **Son écart ne dépend pas de la direction du vent.** Un écart variable selon la direction n'explique pas mieux les dates qu'un écart fixe : hasard supérieur à 5 % en mélangeant les dates.

Les quatre tenus : un décalage fixe de la mesure du vent par la machine est la seule cause de la liste qui reste. **Ce ne serait pas une preuve** : on ne saurait dire ni quelle pièce, ni quand, ni pourquoi. Un critère manqué est publié, avec la cause qu'il laisse ouverte.

## Essai 58, résultat : seul un décalage fixe explique l'éolienne du Chili

Programme : `scripts/135_chile_causes.py`, résultats : `results/chili_causes_bilan.json`. 59 dates, 2020 à 2026.

| Critère | Résultat | |
|---|---|---|
| 139. Elle suit le vent : 0,9 à 1,1 degré par degré, marge dans 0,8 à 1,2 | 1,04 (0,89 à 1,20) | tenu, de justesse pour la marge |
| 140. Écart pas plus dispersé que la machine la plus dispersée | 6,3°, contre 5,9 à 9,5° pour les 16 autres | tenu |
| 141. Pas de changement avec le temps : marge qui contient zéro, dans ±3° par an | −0,14° par an (−1,44 à +1,11) | tenu |
| 142. La direction du vent n'explique pas mieux les dates : hasard supérieur à 5 % | 39 % | tenu |

**Ce que cela dit.** De la liste écrite d'avance, il ne reste qu'un décalage fixe de la mesure du vent par la machine : capteur posé de travers, ou réglage du zéro faux. **C'est l'explication la plus probable, pas une preuve** : personne n'a mesuré au sol, et un choix de l'exploitant aurait la même trace.

**Contrôles faits après coup :**

- **Les critères savent-ils écarter les autres causes ?** De fausses pannes, de même écart médian ou presque, ont été ajoutées aux 16 autres machines. Aucune ne passe les quatre critères : 0 sur 16 pour une machine à moitié bloquée, une dérive ou un écart par un seul vent, 0 sur 160 pour une panne intermittente. Une panne plus petite, ou mêlée à un décalage fixe, pourrait passer inaperçue.
- **Le critère 139 est trop sévère** : avec un vrai décalage fixe ajouté, 2 machines sur 16 seulement le tiennent, et une seule tient les quatre. Les trois autres sont tenus par 16, 15 et 12 machines sur 16. Qu'il soit tenu ici est donc en partie une chance ; ce sont les critères 140 à 142 qui écartent les autres causes.
- **Le relief.** Le calcul de l'essai 6, avec un sol en pente de 2 % au pied de la machine, donne 1,5° de déviation au plus, et 0,2° au plus face aux quatre voisines, tous vents confondus. Ce calcul ne connaît ni les rafales, ni les vents de vallée.
- **La vallée.** La machine est au bord d'une petite vallée sèche, qui pourrait canaliser le vent. Mais deux de ses voisines y sont aussi, à 692 m à l'est et 852 m à l'ouest, et leur écart propre est de +5,5 et −2,8°. Une vallée qui impose sa direction donnerait aussi une machine qui tourne moins que les autres.


## Écarts au protocole

- **Essais 56 et 57, un argument faux, trouvé pendant l'essai 58.** Nous écrivions qu'une colline ne dévie pas deux vents opposés du même côté. C'est l'inverse sur un relief doux, comme le disait déjà notre calcul de l'essai 6. Les mesures et les critères ne changent pas, mais le critère 133 n'écarte pas le relief ; pour le Chili, c'est la pente du terrain qui l'écarte (essai 58).
- **Essai 57, règle corrigée après le premier calcul.** Un test a montré que la première version pouvait fabriquer un faux second vent, en mêlant deux ou trois dates d'ouest à des dates d'est. Chaque date doit maintenant être à 60° ou moins de la direction de son groupe. Le premier calcul donnait 378 machines, 86 % et 9 % ; le second 227, 84 % et 8 %. Les trois critères sont tenus les deux fois.
- **Essai 57, une phrase corrigée après coup.** Le « Pourquoi » disait que les deux machines de Taïwan ne s'écartaient que par un seul vent. C'est vrai d'une seule ; l'autre changeait de côté d'un vol à l'autre. Ni la règle ni les seuils ne changent.
- **Essai 49, une machine absente du registre du jour.** La lecture du registre s'est arrêtée dessus. Elle est écartée, comme les autres cas douteux. Corrigé avant le premier calcul du jugement.
- **Essai 48, un premier calcul arrêté par une erreur.** Le programme de jugement s'est arrêté sur un arrêt sans aucune vue. Les écarts par trimestre ont donc été affichés avant le verdict. La correction ne touche ni la règle, ni le seuil, ni les critères.
- **Essai 8, photos reprises.** Dans six parcs néerlandais, la photo de 2017 est celle de 2016. Trouvé après les premiers calculs : la seconde ne compte plus. Aucun verdict ne change, et aucun chiffre du tableau ne bouge de plus d'un point.
- **Essai 8, une série relue.** Une panne du serveur sur une série de photos sur 1 680 aurait tout fait perdre à la fin de la lecture. Les 1 679 autres ont été sauvées depuis la mémoire du programme, et la série manquante a été relue avec la même fonction. Le script résiste maintenant aux pannes.
- **Essai 8, comptes.** Une case à la frontière est lue dans les deux pays : 120 parcs pour 119 cases, 1 988 machines pour 2 000 lignes. Le laser couvre 77 des 107 parcs néerlandais.
- **Essai 9, tout regarder.** Le protocole prévoyait 65 vignettes ; les 516 ont été regardées. Au premier passage, une machine à l'envers m'avait échappé : elle a été trouvée en tournant chaque vignette, nez vers le haut.
- **Essai 10** : le protocole dit « 1 438 machines vues au moins sept fois ». C'était avant de retirer les photos reprises : il en reste 1 428, et la n° 9 est toujours la seule dans son cas.

- **Le choix des douze parcs CBERS reposait sur un compte inexact.** Des jours étaient comptés deux fois là où deux cases de l'archive se recouvrent, et le contour d'une case était pris sur une seule scène. Avec le bon compte, six seulement des douze parcs ont 20 jours de prise (c00 à c05). Les douze avaient été fixés avant toute lecture : ils sont tous jugés.
- **Les lectures CBERS ont été faites deux fois** : d'abord par une chaîne d'étude, puis par le script du dépôt, avec le contour exact de chaque scène et quelques dates de plus. Sur 5 819 vues communes, 99,3 % ont le même statut, et 95 % des directions diffèrent de moins de 0,5°. Les chiffres publiés sont ceux de la seconde fois. La première donnait 81 % au critère 4 et 3,4° au critère 5.
- **c00 n'était pas vraiment neuf** : la recherche du décalage entre image et carte a été mise au point dessus. Il échoue, et n'entre pas dans les critères 4 et 5.
- **Positions des éoliennes** : elles viennent d'OpenStreetMap, par Overture Maps, et non de Global Renewables Watch comme écrit plus haut.
- **« Date lisible » n'était pas définie.** Pris ici : au moins 4 machines acceptées ce jour-là.
- **Le protocole ne disait pas que le vent sert au nettoyage du fond**, d'où les points sans éolienne.
- **Critère 6** : une date sur deux seulement (141 sur 282), pour le temps de calcul.
- **« 39 zones » VENµS** : l'archive en compte 236, dont 68 avec des éoliennes et 41 avec au moins huit.
- **Lignes VENµS des fichiers publiés** : elles viennent de la chaîne d'étude. Le script publié, relancé sur un parc (FR-LUS), redonne les mêmes directions. Tout le reste vient des scripts du dépôt.
- Le lecteur de VENµS se trompe parfois de position : sur 3 parcs, certaines machines sont déplacées de plus de 20 m, à la limite de la recherche. Une partie des échecs vient peut-être de là. Pas creusé.
- **Recherche d'un changement** : la première version comparait les médianes avant et après. Elle ne voyait aucun saut ajouté, même de 20°. Elle a été remplacée par le test de Pettitt, choisi sur l'essai 6 avant de lire l'essai 7.
  Les probabilités par tirage au sort hésitaient autour du seuil pour la machine du Ceará, d'où un calcul exact jusqu'à 20 dates. Le verdict est le même.
- **« Jamais lues »** : une partie des cases de l'essai 7 touche un parc de l'essai 6, au Chili. Les machines sont neuves, le site ne l'est pas toujours.

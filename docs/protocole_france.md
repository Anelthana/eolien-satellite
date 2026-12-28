# Toute la France : chercher de vraies machines en défaut

Écrit et publié le 28 décembre 2026 à 0 h 46 UTC, **avant de lire les parcs ci-dessous**. Étude : l'outil livré ne change pas.

## Pourquoi la France

Les essais 1 à 11 ([`protocole_solutions.md`](protocole_solutions.md)) n'ont prouvé aucun défaut : trop peu de machines, trop peu de dates, et une seule sorte d'images. L'IGN publie gratuitement deux sortes d'images indépendantes des mêmes éoliennes, sous Licence Ouverte :

- **Satellite SPOT 6 et 7** (1,5 m) : une mosaïque par an, de 2013 à 2025.
- **Photos d'avion** (20 à 50 cm, lues à 25 cm) : une série tous les trois ans environ, depuis 2008. Et quelques images **Pléiades** (50 cm).

**Le satellite cherche, l'avion confirme.** Une erreur de lecture sur l'un n'a pas de raison de se retrouver sur l'autre.

Les mosaïques SPOT ne disent pas l'heure de prise. Elle est retrouvée : le catalogue public [DINAMIS](https://catalogue-dinamis.data-terra.org/) donne l'heure, le soleil et un aperçu de chaque prise ; l'aperçu qui ressemble à la mosaïque est le bon (corrélation de 0,85 à 0,97, contre 0,76 au plus pour les autres prises de l'année, sur trois parcs d'essai).

## Ce qui est lu

- **Parcs** : `data/ign_turbines.csv`, découpé en groupes de 5 km au plus, à cinq machines ou plus : 993 parcs, 10 131 positions.
- **Hors jugement** : 18 parcs de mise au point, 158 positions (ceux dont le numéro laisse 7 quand on le divise par 50). Les seuils ci-dessous ont été choisis en les regardant.
- Un parc est lu si l'outil voit au moins cinq machines sur la mosaïque de 2017. Toutes ses images sont alors lues. Une photo republiée une autre année ne compte qu'une fois.
- **Lecture** : l'outil livré (1.5.1), réglages d'origine, avec l'heure pour SPOT quand elle est retrouvée, sans l'heure pour les photos d'avion.
- **Dates utiles** : la règle de `eolien offsets`. Machine acceptée, parc d'accord avec lui-même à 80 %, 45° d'écart au plus.
- **Virage du vent** d'un bout à l'autre du parc : retiré quand il est net (règle de `scripts/65_without_operator.py`, inchangée), séparément pour chaque sorte d'images.

Programme : `scripts/74_france.py`.

**Précisé le 28 décembre 2026 à 4 h 40 UTC, avant de regarder le moindre résultat** : le calcul du virage du vent est désormais celui de la commande livrée avec la 1.6.0. Une machine isolée au bord du parc, qui portait à elle seule le virage, n'y entre plus : un relecteur a montré qu'elle pouvait y cacher son propre défaut.

## Trois sortes de défaut cherchées

| | Ce que c'est | Comment ça se voit |
|---|---|---|
| **A. Mal alignée** | la machine suit le vent, mais avec un décalage | toujours tournée du même côté par rapport à son parc |
| **B. Ne suit plus le vent** | nacelle bloquée ou machine à l'arrêt | même direction au sol pendant des années, pendant que ses voisines tournent |
| **C. Réglage changé** | décalage apparu ou corrigé à une date | l'écart au parc saute d'un coup, pas celui des voisines |

## Critères

1. **Les images se lisent.** Dans chaque sorte d'images, au moins 8 lectures acceptées sur 10 à moins de 20° de la direction du parc, aux dates où le parc est d'accord avec lui-même.
2. **L'écart durable est réel, et propre à la machine.** Machines à six dates SPOT et trois dates d'avion ou plus : l'écart moyen vu par le satellite et celui vu d'avion vont ensemble (covariance positive, intervalle à 95 % au-dessus de 0, parcs tirés au sort). La part commune avec la plus proche voisine, qui viendrait du vent local, reste sous la moitié.
3. **L'avion confirme les alertes du satellite.** Machines signalées par `eolien offsets` sur les seules images SPOT, à six dates ou plus, et vues d'avion à trois dates ou plus : au moins 80 % sont décalées du même côté sur les photos d'avion, et l'écart y atteint en médiane au moins la moitié de celui du satellite.
4. **Au moins une machine mal alignée est établie (A).** Elle remplit tout ceci :
   - signalée sur les seules images SPOT, six dates ou plus, 10° ou plus ;
   - décalée du même côté de 7° ou plus sur les photos d'avion, à trois dates ou plus ;
   - toutes images réunies : dix dates ou plus, du même côté à 85 % d'entre elles, 10° de plus que chacune de ses deux plus proches voisines ;
   - encore 10° aux dates où aucune machine n'est en amont (à moins de 1 500 m et à 20° près), sur trois dates au moins ;
   - 7° ou plus, du même côté, par vent d'est comme par vent d'ouest, avec trois dates au moins de chaque côté ;
   - le relief explique moins du quart de l'écart (calcul de l'essai 6) ;
   - l'écart se voit à l'œil sur les photos d'avion : 7° ou plus, du même côté, mesuré sans savoir quelle machine est la suspecte.
5. **Au moins une machine ne suit plus le vent (B).** Elle remplit tout ceci :
   - à trois dates ou plus, elle est à plus de 30° de la direction de son parc, et toutes ces directions tiennent dans ± 10° ;
   - entre la première et la dernière de ces dates, aucune lecture acceptée ne sort de ces ± 10° ;
   - la direction du parc a changé de plus de 40° entre deux de ces dates ;
   - cela se voit à l'œil sur au moins deux photos d'avion ou Pléiades de dates différentes : la machine est debout, dans cette direction, et ses voisines regardent ailleurs.
6. **Au moins une machine change de réglage (C)** : saut de 10° ou plus, avec 5 % de fausses découvertes au plus parmi toutes les machines testées (dix dates ou plus, test de l'essai 8, inchangé). Ses deux plus proches voisines ne changent pas (moins de 7°), et le saut tient sans les dates à machine en amont.

**Combien par hasard ?** Pour A, le même tri est refait en donnant à chaque machine les photos d'avion d'une autre machine du même parc, tirée au sort. Le nombre de machines retenues ainsi est publié à côté du vrai.
**Combien en manque-t-on ?** Un défaut de 5, 10 et 15° est ajouté à de vraies lectures. La part retrouvée est publiée.

**Contrôle à l'œil** : par des assistants (IA) qui reçoivent des vignettes de photos d'avion tournées d'un angle tiré au sort, sans savoir laquelle est suspecte ni ce qu'on attend. La machine, ses deux plus proches voisines, et autant de machines ordinaires.

## Ce que l'étude ne prouvera pas

- Un écart au parc n'est pas une mesure de l'erreur au vent : si tout le parc est décalé, rien ne se voit.
- Une machine arrêtée peut l'être volontairement : entretien, bridage, fin de vie. L'étude dit « ne suit plus le vent », pas « en panne ».
- Les photos d'avion sont des mosaïques : deux machines d'un parc peuvent avoir été vues à des minutes d'écart.
- Les réseaux de l'outil ont été entraînés en partie sur des images SPOT et Pléiades de l'IGN, avec pour réponse leur propre lecture de la machine et de l'ombre. Cela ne peut pas créer un décalage propre à une machine, mais rend la lecture du satellite un peu trop sûre d'elle.

## Suite : trois machines à une condition près

Écrit le 28 décembre 2026 à 6 h 26 UTC. Vu avant d'écrire : le tri du critère 4. Aucune machine ne remplit les six conditions chiffrées. **Trois en remplissent cinq**, et la sixième leur manque faute d'une date, pas parce que des images se contredisent. Pas vu : aucune mesure laser, aucun regard à l'œil, le relief non plus.

| Machine | Satellite SPOT | Photos d'avion | Ce qui manque |
|---|---|---|---|
| 49.901863 ; 1.979168 | +14,6° sur 8 dates | +13,3° sur 2 dates | une date d'avion |
| 44.688044 ; 4.570879 | −12,8° sur 8 dates | −14,0° sur 5 dates | une date par vent d'ouest |
| 48.200607 ; 3.543127 | −13,7° sur 10 dates | −21,4° sur 2 dates | une date d'avion |

Pour trancher, une troisième mesure, sans image et sans réseau : **le laser aérien de l'IGN (LiDAR HD)**, qui a survolé presque toute la France une fois depuis 2021. Le code et les seuils sont ceux des essais laser précédents (`scripts/46_laser_truth.py`, `48_laser_us_data.py`, `49_laser_us_exam.py`), sans aucun réglage.

- **Ce qui est mesuré** : la direction de chaque machine du parc, passage par passage. L'écart de la machine suspecte est pris à la médiane des autres machines du parc mesurées dans l'heure, le même jour, trois au moins.
- **Défaut établi** si le laser donne au moins 7° du même côté (moyenne des jours de vol, s'il y en a plusieurs), si le relief explique moins d'un quart de l'écart, et si le contrôle à l'œil, à l'aveugle, donne au moins 7° du même côté.
- **Infirmé** si le laser donne moins de 3° ou l'autre côté. **Non tranché** entre les deux, ou si le laser ne mesure pas la machine.
- Un seul vol est une seule date : une machine ordinaire peut s'y trouver par hasard à 7° de ses voisines. On publiera donc aussi la part des autres machines des trois parcs qui dépassent 7° ce jour-là, et le nombre de machines « à une condition près » que donne le hasard, photos d'avion échangées entre machines d'un même parc.

## Ajout : les machines qui disparaissent des images

Écrit le 28 décembre 2026 à 6 h 30 UTC, **après** avoir vu une seule histoire, celle qui en donne l'idée, et avant de compter les autres. La machine retenue par le critère 5 (48.154358 ; 1.892672) reste figée d'avril 2020 à avril 2021, puis l'outil ne la voit plus du tout en 2022 et 2023, et la relit normalement en 2024. Une machine sans rotor, ou démontée, est un défaut que l'image montre sans calcul d'angle.

Une machine est **« disparue »** si, dans l'ordre des dates :

- elle a été lue (« ok ») au moins 3 fois ;
- puis l'outil répond « pas d'éolienne » sur au moins 2 dates de suite, espacées d'au moins 6 mois, sans aucune lecture entre les deux ;
- et à chacune de ces dates, au moins 4 autres machines du parc déjà lues auparavant sont jugées, et au moins 80 % d'entre elles sont vues.

Elle est **« revenue »** si elle est relue ensuite, **« partie »** sinon. Contrôle à l'œil, à l'aveugle, comme plus haut : sur les photos d'avion de la période, l'assistant dit seulement s'il voit une éolienne avec ses pales, une éolienne sans pales, un mât seul, ou rien. Il reçoit autant de photos de machines que l'outil voit bien. On publiera le nombre de machines disparues, et la part que l'œil confirme. Ce n'est pas un critère : la règle est née d'un cas déjà vu.

### Vérification par les accidents publics

Écrit le 28 décembre 2026 à 6 h 32 UTC. Vu avant d'écrire : la liste des 13 machines que la règle ci-dessus sort, et, par une recherche sur Internet, que deux d'entre elles sont des accidents connus (Bouin, tombée pendant la tempête Carmen le 1er janvier 2018 ; La Limouzinière, incendie du 3 janvier 2019). Pas vu : l'inventaire officiel des accidents, ni ce que l'outil lit aux autres endroits de cet inventaire.

L'État tient une base publique des accidents industriels (ARIA), reprise dans les études de dangers. Elle donne une vérité indépendante, avec une date. Deux mesures :

1. **Des machines disparues vers les accidents** : pour chacune des 13, un accident ou un démontage public est-il connu dans la commune, entre la dernière lecture et la première absence ?
2. **Des accidents vers l'outil** : on garde, dans l'inventaire, les événements du 1er juillet 2013 au 31 décembre 2024 où une machine est tombée, a brûlé en haut, ou a perdu une pale entière, dans une commune où l'étude suit un parc. Un événement est **« vu »** si, sur au moins une image des 18 mois suivants, une machine déjà lue auparavant est jugée absente, alors qu'au moins 80 % des autres machines du parc déjà lues (quatre au moins) sont vues. Témoin : la même question sur les images des 18 mois **avant** l'accident, dans les mêmes parcs. On publie par type d'accident, sans critère à tenir : l'outil n'a pas été fait pour cela, et une machine brûlée peut garder ses pales des mois.

À l'œil, quand aucune photo d'avion ne couvre la période d'absence, on montre la plus fine des images disponibles (Pléiades, sinon SPOT).

L'inventaire complet ne s'ouvre pas depuis la machine de calcul. La liste utilisée, `data/accidents_eoliennes.csv`, est donc celle des 32 événements de ce type que des recherches sur le site de la base ARIA ont donnés avec leur date et leur commune (deux sans numéro, tirés d'études de dangers qui citent la base) ; elle est écrite avant de regarder ce que l'outil lit à ces endroits, sauf pour les communes des 13 machines. Une pale cassée en morceaux ne compte pas : seulement une pale tombée.

## Résultats

Écrits le 28 décembre 2026. Chiffres : `results/france_bilan.json`, `france_laser.json`, `france_disparues.json`, `france_presence.json`, `france_oeil.json`, `france_accidents.json`, `france_relecture.json`. Lu : 589 parcs, 6 776 machines, 128 057 vues, de 2008 à 2026 pour les photos d'avion et depuis 2013 pour le satellite, dont 70 950 lectures utiles.

**En deux phrases : aucune éolienne mal alignée n'est établie. En revanche, l'outil trouve tout seul des machines cassées ou démontées : les six confirmées à l'œil sont toutes des accidents officiels.**

| Critère | Résultat | Tenu |
|---|---|---|
| 1. Les images se lisent (80 % à moins de 20° du parc, aux dates où il est d'accord avec lui-même) | satellite 89 %, Pléiades 89 %, avion 87 % | **oui** |
| 2. L'écart durable est réel et propre à la machine | covariance 3,1 (intervalle de 1,9 à 4,3) ; part commune avec la voisine : 0 | **oui** |
| 3. L'avion confirme les alertes du satellite (80 % du même côté, moitié de l'écart) | 62 % du même côté, 16 % de l'écart | non |
| 4. Au moins une machine mal alignée | aucune ; trois à une condition près | non |
| 5. Au moins une machine ne suit plus le vent | une, à Santilly, mais sur une seule photo fine au lieu de deux | non |
| 6. Au moins une machine change de réglage | aucune sur 4 311 testées | non |

**Deux réserves sur le critère 1**, ajoutées à la relecture (`scripts/74_france.py relecture`) :

- Il ne compte que les dates où le parc est d'accord avec lui-même : 79 % des lectures satellite acceptées. À toutes les dates où 4 machines sont acceptées, avec la méthode des essais 3, 8 et 14 de [`protocole_solutions.md`](protocole_solutions.md), on trouve **85 % pour le satellite** (2 % à l'envers) et **79,5 % pour l'avion** (4 % à l'envers).
- 5 193 machines sur 6 773 sont dans des zones où les réseaux ont appris. Ailleurs, le satellite donne la même chose : 89 % de 12 877 lectures.

### Mal alignées : rien d'établi

- **L'écart durable existe, mais il est petit** : son écart-type est de 1,8° d'une machine à l'autre. Un défaut de 10° ou plus est donc rare, et 82 machines signalées par le satellite seul sont surtout du hasard : vues d'avion, elles ne gardent que 16 % de leur écart.
- **Le tri est sévère.** Un défaut de 15° ajouté à de vraies lectures n'est retrouvé que 16 fois sur 100, un défaut de 10°, 4 fois sur 100. Ne rien trouver ne prouve donc pas qu'il n'y a rien. Par hasard, le tri retient 0,05 machine.
- **Les trois machines à une condition près ne sont pas tranchées, et le hasard en donnerait une** (1,06, photos d'avion échangées entre machines d'un même parc). Le laser de l'IGN donne +4,1° à la première (49.901863 ; 1.979168) : du même côté que les images, mais sous les 7° demandés, et les machines ordinaires du même parc s'écartent autant ce jour-là (4,6°, médiane). Il ne mesure pas assez de machines dans les deux autres parcs. À la deuxième, sa mesure, trop incertaine pour compter, va même dans l'autre sens.

### Ne suit plus le vent : Santilly

La machine 48.154358 ; 1.892672 (Eure-et-Loir) regarde à 132, 133 et 134° en avril 2020, juin 2020 et avril 2021, pendant que son parc tourne de 122°. À l'œil, à l'aveugle, sur la photo de juin 2020 : 132,8°, quand quatre des cinq autres machines regardées sont entre 39 et 64° ; la cinquième, sa voisine, est à 203°. Le critère demandait deux photos fines : il n'y en a qu'une, il n'est donc pas tenu. **La suite le dit mieux que lui** : en 2022 l'outil ne voit plus la machine, et la photo de mai 2023 montre une fondation neuve, vide. Une machine est de nouveau là en août 2024.

**L'État confirme la panne** (ajouté après coup, le 28 décembre, dès que le site Géorisques a été ouvert) : l'éolienne VBO4 du parc Voie Blériot Ouest a brûlé le 16 décembre 2019 ([arrêté de mesures d'urgence](https://www.georisques.gouv.fr/webappReport/ws/installations/document/8aad4aa76f1ce9e7016f1ed119480016)). La position officielle de cette machine ([arrêté de renouvellement](https://www.georisques.gouv.fr/webappReport/ws/installations/document/8aad4aa772b84f080172b8bb5074001b)) est à **1 m** de celle que l'outil signale. Elle est restée debout au moins 16 mois : même direction sur les trois images, et mêmes pales sur les deux images satellite, prises à un an d'écart, pendant que sa voisine suit le vent. En avril 2022 elle n'est plus là, et des pièces se voient au sol. Le parc entier a ensuite été renouvelé : sa disparition vient de l'incendie ou de ce chantier, les documents ne tranchent pas.

### Machines disparues

![Cinq éoliennes, chacune sur trois photos : debout, puis manquante, puis reconstruite, sauf la dernière.](france_disparues.jpg)

*Images : IGN, ORTHO-SAT et BD ORTHO, Licence Ouverte. De haut en bas : avant, pendant l'absence, dernière photo.*

La règle sort 13 machines sur 6 605. À l'œil, à l'aveugle :

| Verdict | Machines |
|---|---|
| **Six vraiment disparues** | Bouin, La Limouzinière, Froidfond, Ambon, Santilly, Saint-Georges-sur-Arnon |
| Deux probables, vues seulement par satellite (une ombre de mât sans rotor) | Donzère, Portel-des-Corbières |
| Cinq fausses alertes | Barre, Oupia, Semoine : la position du fichier est fausse de 40 à 55 m ; Lannoy-Cuillère, Tuchan : la machine est là |

Quatre des six sont des accidents de la base publique ARIA : Bouin (mât brisé pendant la tempête Carmen, 1er janvier 2018), La Limouzinière (incendie, 3 janvier 2019), Froidfond (incendie, 9 mars 2023) et Ambon (incendie, 25 juin 2019 ; la nacelle brûlée se voit sur la photo d'août 2019, que l'outil lit encore, et la machine manque en 2020).

**Les deux autres aussi sont des accidents officiels**, retrouvés ensuite dans les dossiers de l'État (`data/arretes_georisques.csv`) :

- **Santilly** : incendie, 16 décembre 2019, voir plus haut.
- **Saint-Georges-sur-Arnon** : une pale de l'éolienne E1 du parc des Vignes s'est disloquée le 12 janvier 2021 ([arrêté](https://www.georisques.gouv.fr/webappReport/ws/installations/document/8aad4aa77704fc170177067e12560010)) ; la machine était en cours de démontage le 26 janvier 2022 ([inspection](https://www.georisques.gouv.fr/webappReport/ws/installations/inspection/qqABJVBaArb0DPOwNLOoyVYNOnjrzBp5)). En mai 2021, l'outil l'avait lue à 207°, quand les 18 autres machines déjà là en 2020 étaient entre 74 et 115° : elle ne suivait plus le vent. Les documents ne donnent pas sa position ; c'est la seule des 30 machines à manquer ensuite. La fondation est vide depuis 2022, et toujours en 2026.

Pour les deux « probables » : à Donzère, la machine signalée est l'éolienne 1 (position officielle à 3 m), et un [arrêté de mars 2018](https://www.georisques.gouv.fr/webappReport/ws/installations/document/8ac510ca62cd25ca0162cdd1f33b000b) autorise des travaux d'installation pendant l'absence, sans dire sur quelle machine : compatible, pas prouvé. À Portel-des-Corbières, rien trouvé.

### Des accidents vers l'outil

Sur les 32 accidents de la liste, 27 peuvent être jugés. **L'outil voit une machine manquer après 12 d'entre eux** ; dans les mêmes parcs, sur les 18 mois d'avant, cela n'arrive qu'à 1 sur 26.

| Accident | Vus | Jugés |
|---|---|---|
| Machine tombée | 2 | 2 |
| Rotor ou pales tombés | 3 | 8 |
| Incendie en haut | 7 | 17 |

- Une machine brûlée garde souvent ses pales pendant des mois : un incendie non vu n'est pas une erreur de lecture.
- Sur l'ensemble de l'étude, une machine manque ainsi sur 3,3 % des images. Avec deux images par accident, le hasard en donnerait environ deux sur 27.
- La liste n'est pas l'inventaire complet, et l'idée est née d'un cas déjà vu (Santilly) : c'est un résultat à refaire ailleurs, pas une performance garantie.
- La base donne la commune, pas la machine. Que la machine manquante soit bien celle de l'accident n'est prouvé que là où l'œil l'a vérifié : 4 fois sur 12.

**À retenir pour qui utilise l'outil** : une image gratuite par an suffit à voir qu'une machine manque ; elle ne suffit pas à prouver un décalage de 10°.

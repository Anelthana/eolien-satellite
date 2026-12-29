# Ce qui nous bloque

Diagnostic du 27 décembre 2026. **Il nomme les problèmes. Les solutions aux deux premiers sont dans [`solutions.md`](solutions.md)**, et les lignes « Depuis » ci-dessous disent ce qu'elles changent. Chiffres : `results/blocages.json`, refaits par `scripts/61_blockers.py`, sauf mention contraire.

## En une phrase

Le frein n'est plus le modèle. **Il manque de la vérité** : des machines dont on connaît l'orientation, ou le défaut, au moment exact d'une image satellite, et assez de dates sur un même parc.

## Ce qu'on ne sait pas faire, et le vrai problème

| On ne sait pas… | Le vrai problème | Preuve |
|---|---|---|
| **Trouver une machine mal alignée**, le but du projet | sans aucun défaut, une machine s'écarte déjà de ses voisines plus que le défaut cherché | 9 à 13° d'écart sans défaut, pour un défaut cherché de 5 à 10° |
| **Prouver la précision sur satellite fin** | une éolienne tourne en quelques minutes : la mesure doit être prise presque en même temps que l'image | 5° de rotation en médiane entre deux passages laser à 30 minutes au plus ; l'image fine gratuite la plus proche d'un laser en est à 128 jours ; 18 lectures seulement contre des capteurs, à 1,5 m |
| **Accepter plus de machines** | l'outil ne sait pas quand il a raison | sur 277 refus jugés au laser, 110 lectures justes à 10° près, 91 fausses de plus de 30°, 48 sans lecture |
| **Lire les très petites machines** | des pales d'environ un mètre de large, soit deux pixels | pales de moins de 15 m : 42 % de refus ; autres : 13 % |
| **Se passer de l'heure de la photo** | sans l'ombre, l'avant et l'arrière se ressemblent | [cinquième essai](protocole_laser.md) : 7 lectures à l'envers sur 396, aucune avec l'heure |
| **Faire mieux que 2,5°, ou même le voir** | nos juges ne sont pas plus précis que l'outil | laser contre lui-même 3° ; œil 3 à 4° ; vent d'ERA5 7,4° |
| **Avoir un contrôle indépendant** | tout est annoté par une IA, aucun expert n'a vérifié | plus d'un tiers des cas du dernier examen mondial sont illisibles pour elle |

## Le but : pourquoi une machine mal alignée ne se voit pas

1. **Le bruit vient des machines, pas de la lecture.** Des voisines mesurées au laser à dix minutes près s'écartent de 12,8° (écart-type, 1 345 machines). Sur 580 machines vues des deux façons : 12,4° au laser, 13,2° avec l'outil.
   Une lecture parfaite ferait passer de 55 à 49 dates.
2. **Même en marche, elles bougent.** En France, par vent d'au moins 5,5 m/s, l'écart au parc change de 9,1° d'une date à l'autre, erreur de lecture comprise. Il diminue quand le vent forcit : 10,3° sous 7 m/s, 5,0° à partir de 9 m/s (69 lectures seulement).
3. **Il faut donc beaucoup de dates** : 26 pour voir 5° sur une machine, 57 pour surveiller un parc de 50 machines.
   *Depuis : trop optimiste pour 5°, à cause du point 6. Pour 10 à 15°, une vingtaine de dates suffisent le plus souvent.*
4. **On ne les a pas.** Images gratuites recensées : 1 à 4 dates par machine le plus souvent, 9 au mieux dans l'archive mondiale. Seize machines en ont au moins 26 (Satellogic, 1 m, 2022, un coin du Japon et un du Dakota du Nord), et rien ne dit si l'une est mal alignée.
   *Depuis : un satellite gratuit à 2 m, CBERS-4A, en donne au moins 10 à environ 3 300 machines d'Amérique du Sud, et l'outil le lit. Aux Pays-Bas et en Flandre, les photos d'avion annuelles en donnent au moins 10 d'utiles à 606 machines sur 1 988.*
5. **Le vent ne peut pas servir de référence.** ERA5 s'écarte de 7,4° en médiane de la direction du parc entier. Et si tout le parc a le même défaut, le comparer à lui-même ne montre rien.
6. **Ce qui se répète d'une date à l'autre est petit** : 2,6°, et pas prouvé (au plus 3,9°, à 95 %). Le relief et les sillages y comptent aussi : un écart qui persiste n'est pas une preuve de défaut.
   *Depuis : mesuré sur 140 machines d'Amérique du Sud, 3,9° (1,9 à 5,7) ; en terrain plat, 3,6° au plus ; en France, 1,8°. En Amérique du Sud, c'est cela qui cache un défaut de 5° ; ailleurs, c'est surtout le manque de dates.*
7. **Aucun cas connu pour vérifier.** Aucune donnée publique ne donne une machine dont le défaut est mesuré ([donnees.md](donnees.md)).
   *Depuis : sur environ 37 000 machines, dont 23 000 vues à assez de dates, une seule remplit toutes nos conditions sans avoir été démentie, en Wallonie, une autre, [au Chili](chili.md), est retrouvée sur d'autres images (essais 23 et 56), et une dernière est suspecte, en Allemagne. Celle du Brésil n'est pas confirmée. Aucune mesure au sol n'existe. Un vrai défaut est prouvé à La Haute Borne, sur les quatre machines à la fois, par la puissance ; trois lectures de 2014, sur deux d'entre elles, l'avaient laissé voir ([solutions](solutions.md#un-vrai-défaut-confirmé-sans-image)).*

Taille d'un défaut courant : selon un [fabricant d'appareils de mesure](https://www.nrgsystems.com/assets/resources/White-Paper-Wind-Iris-Operational-Applications.pdf), près de 30 % des campagnes trouvent plus de 6° (lu dans un extrait de recherche, document non ouvert).

## Ce que l'image sait déjà trouver

**Une machine cassée ou démontée se voit bien mieux qu'un mauvais réglage.** Onze disparitions sont confirmées à l'œil en France, en Wallonie et au Mecklembourg ; les six de France sont des accidents officiels. Et 12 accidents publics sur 27 se voient sur les images qui suivent ([solutions](solutions.md#les-autres-défauts--pales-arrachées-machines-disparues)).

## Une fausse piste corrigée

**« À 1,5 m, la moitié des machines sont refusées » : non.** Le chiffre (898 acceptées sur 1 869 positions) vient d'images de 2014 à 2017 et d'une liste de positions récente. La plupart des « absentes » n'étaient pas encore construites. Même liste, année d'image différente (version 1.2.0, 1 004 positions) :

| Images SPOT de | Acceptées | Déclarées absentes |
|---|---|---|
| 2014 à 2016 | 39 % | 56 % |
| 2017 à 2019 | 50 % | 40 % |
| 2020 à 2022 | 60 % | 28 % |
| 2023 à 2025 | **80 %** | 10 % |

Une machine déjà lue une fois est acceptée de nouveau dans 95 % des cas (version 1.3.0, 403 dates suivantes ; chiffre un peu flatteur, ces machines étant les plus lisibles).

## Pas bloqué, seulement pas fait

- Apprendre sur les données déjà trouvées : 1 179 vues satellite à annoter ([donnees.md](donnees.md)). Un essai d'apprentissage sur de vraies orientations mesurées au laser est décrit dans [`protocole_reseau.md`](protocole_reseau.md).
- Refaire les marges de `--close-up` et de `models/monde/`.

## Ce qui reste incertain ici

- Depuis, deux images à 0,5 m ont pu être comparées aux capteurs d'un parc : six lectures, 8,4° de médiane, critère manqué. Par vent faible, une moyenne de dix minutes n'est pas une vérité assez précise ([`solutions.md`](solutions.md)).
- L'écart naturel au laser compte aussi des machines arrêtées : une image fixe ne dit pas si une machine tourne.
- Les chiffres français de cette page viennent des versions 1.2.0 et 1.3.0. Depuis, toute la France a été relue avec la 1.6.0, et chaque lecture est publiée ([étude](protocole_france.md)).
- En Californie, photo et laser ont 1 h 30 d'écart : la part de refus « justes » y est sous-estimée.

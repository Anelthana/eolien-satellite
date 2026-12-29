# Solutions aux points 1 et 2

Recherche des 27 et 28 décembre 2026, sur les deux premiers blocages de [`blocages.md`](blocages.md). **Le meilleur résultat : [l'éolienne du Chili](chili.md).** Deux idées servent à l'outil : depuis la 1.6.0, `eolien offsets` retire le virage du vent ; depuis la 1.9.0, elle dit si un écart tient par des vents opposés ([essai 57](protocole_solutions.md#essai-57-résultat--tenu-la-commande-distingue-un-gros-défaut-dun-vent-local)). Critères écrits avant de mesurer, puis résultats un par un, échecs compris : [`protocole_solutions.md`](protocole_solutions.md).

## En bref

| Question | Réponse | Ce qui manque encore |
|---|---|---|
| **1. Trouver une machine mal alignée** | **Possible pour un gros défaut (10 à 15°)**, en revoyant le même parc 10 à 20 fois. L'outil livré et sa commande `eolien offsets` le font déjà, avec des images gratuites : un satellite à 2 m en Amérique du Sud, des photos d'avion annuelles aux Pays-Bas et en Flandre. Même résultat sur les deux continents. Un défaut de 5° reste le plus souvent caché. **Une alerte n'est pas un défaut** : les deux contrôles indépendants sont manqués (en France, 62 % des machines signalées par satellite sont du même côté vues d'avion, pour 50 % par hasard ; aux États-Unis, le laser ne retrouve pas les suspectes des photos) | **une vérification au sol.** Sur environ 37 000 machines, dont 23 000 vues à assez de dates, [une seule](#la-machine-qui-remplit-toutes-les-conditions), en Wallonie, remplit toutes les conditions écrites d'avance (celle de l'Illinois aussi, puis elle a été démentie) ; **une autre, au Chili, est confirmée sur d'autres images** (10 à 15°, cause inconnue) ; une est suspecte en Allemagne ; celle du Brésil n'est pas confirmée. Un vrai défaut est prouvé à La Haute Borne, mais avec l'aide des capteurs du parc (ci-dessous) |
| **Trouver une machine à l'arrêt** (autre défaut) | **Oui** : [48 alertes sur 48 vraies au Danemark, 18 sur 22 confirmées par la production publique ; 18 sur 19 sur satellite](#les-autres-défauts--pales-arrachées-machines-disparues) | la moitié des machines en panne reste face au vent et échappe à l'image ; la cause n'est jamais connue |
| **2. Prouver la précision sur satellite fin** | **Oui pour l'essentiel** : deux images de la même machine, prises à moins de 5 minutes, sont lues à 2,2° près en médiane (214 paires), jamais à l'envers | une erreur commune aux deux images ne se verrait pas. Les deux essais possibles contre des capteurs sont manqués : 8,4° sur six lectures, 18,1° sur quatre, mais la vérité elle-même y était floue |

# Point 1 : trouver une machine mal alignée

## L'idée

Une seule image ne dit rien : sans défaut, une machine s'écarte déjà de ses voisines de 9 à 13°. Mais cet écart change d'une date à l'autre, alors qu'un défaut reste. **Il faut donc revoir la même machine de nombreuses fois**, et regarder son écart durable à son parc.

## La machine qui remplit toutes les conditions

Une éolienne près de Ciney, en Wallonie (50,281731 ; 5,058271), sur des photos d'avion gratuites de 2016 à 2026 :

- **Elle est tournée de 13° par rapport à son parc**, toujours du même côté, sur 10 dates.
- L'écart reste quand aucune machine n'est en amont, et par vent d'est comme par vent d'ouest. Le relief n'expliquerait que 0,1° (0,9° au plus).
- **À l'œil et à l'aveugle, sur 48 vignettes mélangées, on le retrouve : 10°.** L'œil et l'outil sont d'accord à 1,5° près.
- Le hasard ferait retenir 0,01 machine dans cette recherche.

**C'est une suspecte, pas une preuve :**

- **Sa plus proche voisine, à 510 m, penche de l'autre côté** : −11° sur 12 dates. Le parc proche n'a que cinq machines : chacune des deux grossit l'écart de l'autre. Face aux trois autres seulement, il reste 10°.
- L'écart est plus petit depuis 2024 : 3, 10 et 3° sur les trois dernières photos.
- Un relevé laser, un seul jour de mars 2022, ne le montre pas (+1°).
- Relue à l'aveugle sur Google Earth, elle penche du même côté aux deux seules dates utilisables (+10 et +20°). Il en fallait quatre : [rien n'est tranché](protocole_solutions.md#essai-16-résultat--la-machine-de-wallonie-sur-google-earth).
- Personne n'a contrôlé cette machine au sol.

Toutes les conditions et leurs mesures : [essai 14](protocole_solutions.md#essai-14-résultat--la-wallonie-et-le-mecklembourg-poméranie).

## Les autres défauts : pales arrachées, machines disparues

Ceux-là se voient bien mieux qu'un mauvais réglage.

**Les machines à l'arrêt : c'est là que l'outil détecte le mieux un problème.** Une machine qui marche regarde le vent. Une machine arrêtée reste souvent bloquée de travers. La règle : lecture nette, vent de 5 m/s ou plus, machine à 60° ou plus du vent. Quatre essais, critères écrits d'avance, sur des machines que les réseaux n'avaient jamais vues :

| Essai | Alertes | Vraiment de travers, à l'œil et à l'aveugle | Confirmation indépendante |
|---|---|---|---|
| Danemark, 2 971 machines, photos d'avion réduites à 50 cm ([essai 34](protocole_solutions.md#essai-34-résultat--les-machines-à-larrêt-sont-trouvées-la-liste-des-disparues-est-fausse-à-moitié)) | 51 | **48 sur 48**, aucun des 48 témoins | **production publiée par l'État : 18 sur 22 perdent au moins 20 % ce mois-là**, contre 8 % des autres machines |
| Danemark encore, autres photos (2019, 2023, 2025), par la commande `eolien stopped` ([essai 39](protocole_solutions.md#essai-39-résultat--tenu-avec-la-correction)) ; sa première version avait 4 fausses alertes sur 33 | 20 | **20 sur 20**, aucun des 20 témoins | production connue pour 2 machines, normale ce mois-là |
| Satellite, 50 pays, images de 0,3 à 1 m ([essai 37](protocole_solutions.md#essai-37-résultat--la-règle-tient-sur-de-vraies-images-satellite)) | 40 | **18 sur 19** jamais annotées | 14 sont aussi à 45° ou plus de leurs voisines ; 6 ont sans doute un vent mal donné par le modèle ; le reste n'est pas vérifiable |
| Satellite, autres images, avec une seconde météo pour les machines isolées ([essai 40](protocole_solutions.md#essai-40-résultat--les-machines-isolées-tiennent-la-preuve-manque-pour-les-machines-bloquées)) | 106, dont 9 isolées | **68 sur 70**, 2 témoins sur 74 | 98 machines jugées comme si elles étaient seules : 95 confirmées par leurs voisines |

![Six éoliennes danoises à l'arrêt, la flèche bleue montre où la machine devrait regarder, la flèche orange où elle regarde ; la première a une pale posée au sol](arretees_danemark.jpg)

*Six des machines signalées. Flèche bleue : où la machine devrait regarder, c'est-à-dire du côté d'où vient le vent. Flèche orange : où elle regarde. En marche normale, les deux flèches pointent du même côté. Dessous : sa production ce mois-là, d'après l'État. Illustration faite par `scripts/110_danish_alerts.py image`. Photos : Klimadatastyrelsen, Skråfoto, 2023 et 2025.*

**Les limites.** Une machine en panne peut rester face au vent : l'image ne repère que 12 des 25 machines danoises sans aucune production ce mois-là. L'image ne dit ni la cause, ni si l'arrêt est voulu. Et la preuve par la production vient de photos d'avion réduites, pas d'un satellite.

**Les machines disparues.** Au Danemark, la règle « vue en 2017, absente en 2021 » donne 101 alertes, dont **90 radiées du registre de l'État** : il en fallait 91, le critère est manqué d'une seule. Elle trouve 85 des 100 machines démontées, il en fallait 90 ([essai 36](protocole_solutions.md#essai-36-résultat--les-deux-critères-manqués-de-peu)). La plupart des écarts viennent du registre, en retard sur la photo.

Ailleurs, en France, en Wallonie et au Mecklembourg, la règle est plus ancienne et moins sûre. Une machine lue plusieurs fois, puis plus vue sur deux images à six mois d'écart, est signalée :

| Région | Machines suivies | Signalées | Confirmées à l'œil, à l'aveugle |
|---|---|---|---|
| France | 6 605 | 13 | **6**, et 2 probables |
| Wallonie et Mecklembourg | 1 235 | 14 | **5**, et 1 probable |

- **En France, les six sont des accidents officiels** : Bouin (tombée en 2018), La Limouzinière, Froidfond et Ambon (incendies), Saint-Georges-sur-Arnon (pale disloquée en 2021), Santilly (incendie en décembre 2019).
- **À Santilly, la panne se voit avant la disparition** : la machine brûlée regarde dans la même direction sur trois images, d'avril 2020 à avril 2021, pendant que le parc tourne. Sa position officielle est à 1 m de celle que l'outil signale. C'est la première machine à l'arrêt trouvée par les images seules, puis confirmée par un document. Réserve : la règle écrite d'avance demandait deux photos fines, il n'y en a qu'une.
- **À Greneville-en-Beauce, une éolienne arrêtée** : même direction en août 2024 et en mars 2025, alors que sa voisine a tourné de 119°. L'État la déclare arrêtée définitivement depuis le 7 novembre 2024. Règle écrite d'avance, tenue ([essai 20](protocole_solutions.md#essai-20-résultat--une-éolienne-arrêtée-confirmée-par-létat)). La plupart des machines que ce tri propose ne sont pas en panne : il faut un document pour chacune.
- **Trois éoliennes en panne, vues sur une seule image** : les n° 3 et 5 de Beaucaire le 21 mars 2024, et l'E15 de Framerville le 24 juin 2024. Elles regardent à plus de 80° de leurs voisines ; l'État les nomme, avec leurs dates d'arrêt ou d'incendie ; l'œil, à l'aveugle, lit comme l'outil. Règle écrite avant d'ouvrir les images, mais cas choisis après avoir vu les lectures ([essais 21 et 22](protocole_solutions.md#essais-21-et-22-résultat--trois-éoliennes-en-panne-vues-sur-une-seule-image)).
- **Dans l'autre sens**, sur 27 accidents publics vérifiables en France, 12 se voient sur les images qui suivent. Les mêmes images d'avant l'accident ne donnent qu'une alerte sur 26.
- **Une alerte sur deux est fausse** : position mal relevée, bord de photo, ou rotor effacé par le traitement de l'image. Il faut donc regarder chaque machine signalée.

![Trois éoliennes en panne et leurs voisines, à Beaucaire et à Framerville ; et une machine intacte de travers à Ambon](arretees_france.jpg)

![L'éolienne de Greneville-en-Beauce lue à 41 puis 44° à sept mois d'intervalle, et sa voisine à 209 puis 90°](france_arretee.jpg)

![Deux éoliennes avant et après leur incendie, à Anoux et à Bazoches-les-Gallerandes : elles sont démontées, les morceaux au sol](france_incendies.jpg)

*Illustrations faites par `scripts/93_one_image.py montrer` et `scripts/91_stopped.py images`. Images : IGN – ORTHO-SAT, BD ORTHO et ORTHO-EXPRESS, Licence Ouverte.*

Détails : [étude sur la France](protocole_france.md), [essai 14](protocole_solutions.md#essai-14-résultat--la-wallonie-et-le-mecklembourg-poméranie).

## Ce que la commande livrée retrouve

Essai sur de vraies images de 138 parcs. On ajoute un défaut connu à une machine à la fois, puis on lance `eolien offsets`, écrite bien avant ces images (`results/sans_exploitant_bilan.json`, `results/annuel_bilan.json`) :

| Images | Dates utiles par machine | Machines | Défaut de 5° signalé | de 10° | de 15° |
|---|---|---|---|---|---|
| Satellite à 2 m, Amérique du Sud (18 parcs) | 3 à 9 | 100 | 10 % | 37 % | 68 % |
| | **10 à 19** | 198 | 29 % | **65 %** | **91 %** |
| | 20 ou plus | 83 | 24 % | 67 % | 96 % |
| Photos d'avion, Pays-Bas et Flandre (120 parcs) | 3 à 9 | 1 236 | 9 % | 35 % | 66 % |
| | **10 à 19** | 606 | 19 % | **64 %** | **95 %** |

- **Même résultat dans deux autres régions**, Wallonie et Mecklembourg : 8, 32 et 63 % de 3 à 9 dates (798 machines) ; 21, 63 et 92 % à 10 dates ou plus (19 machines).
- **Depuis la 1.6.0**, le virage du vent est retiré (solution 3) : avec 10 à 19 dates, 23, 62 et 92 % en Amérique du Sud, 18, 63 et 94 % en Europe, pour 19 alertes au lieu de 32, et 38 au lieu de 42. Les chiffres de ce tableau et des lignes suivantes sont ceux de la 1.5.1.
- **Date utile** : machine acceptée, et parc bien d'accord ce jour-là. Les 83 machines qui en ont 20 ou plus sont toutes dans le désert d'Atacama, où le vent est souvent faible à l'heure du satellite : elles ne font donc guère mieux.
- **Sans défaut ajouté**, la commande signale 32 machines sur 381 en Amérique du Sud. La moitié sont dans un seul parc, au Pérou, où c'est le vent qui tourne (solution 3). En Europe, où le terrain est plat, elle n'en signale que 42 sur 1 842.
- **Pourquoi 5° restent cachés** : sans défaut connu, une machine d'Amérique du Sud s'écarte déjà durablement de son parc de 3,9° (1,9 à 5,7 à 95 %, 140 machines), et de 3,6° dans une seconde série de parcs (185 machines). Ajouter des dates n'y change pas grand-chose. En terrain plat, cet écart est plus petit (3,6° au plus, 1 012 machines ; 1,8° en France) : c'est le manque de dates qui limite.
- **Un gros défaut est aussi celui qui coûte** : voir le tableau suivant.
- **Réserve** : cet essai a été ajouté au protocole après coup. La règle de la commande, elle, n'a pas été touchée.

### Sur une vraie machine mise de travers exprès

À SMARTEOLE, dans la Somme, une machine de 2 MW a été tournée exprès au milieu de six voisines, au printemps 2020. On prend les vraies directions des sept nacelles, on y ajoute les erreurs de lecture de l'outil mesurées au laser, et on lance la commande (`scripts/111_steered_machine.py`, règle écrite avant) :

| Dates | Machine tournée de 10° ou plus : signalée | La même, droite : signalée à tort |
|---|---|---|
| 10 | 58 % | 1 % |
| 15 | **79 %** | 1 % |
| 20 | **91 %** | 2 % |

- **Le défaut est vrai, le vent et les voisines aussi.** Seules les erreurs de lecture sont tirées au sort : aucune image n'existe de ces jours-là.
- **Le critère demandait 80 % avec 15 dates : manqué de peu.** Demandée à 15,5° en moyenne, la machine n'a tourné que de 11 à 12°.
- **À savoir** : quand une machine est de travers, une de ses six voisines est aussi accusée à tort dans 16 à 34 % des essais. Avec peu de voisines, une alerte désigne donc un parc à regarder, pas toujours la bonne machine.

## Ce que rapporte une machine réalignée

La puissance baisse comme le cosinus de l'angle, élevé à un exposant qui vaut 1,3 à 5,1 selon les mesures publiées, le plus souvent 1,4 à 3 ([Tamaro et al., 2024](https://wes.copernicus.org/articles/9/1547/2024/)). Calcul pour une éolienne type de 3 MW et 100 m de diamètre, avec un vent moyen de 6 à 8 m/s (`scripts/68_yield_loss.py`) :

| Défaut | Puissance perdue, sous la pleine puissance | Production perdue sur un an | Soit |
|---|---|---|---|
| 5° | 0,5 à 1,1 % | 0,3 à 0,8 % | 25 à 64 MWh |
| **10°** | 2 à 4,5 % | **1,1 à 3,3 %** | 100 à 255 MWh |
| **15°** | 5 à 10 % | **2,4 à 7,4 %** | 230 à 580 MWh |

La perte sur un an est plus petite, car une machine à pleine puissance compense. **C'est une estimation, pas une mesure** : l'article rappelle que cette loi est approximative, et aucune machine réalignée n'a été suivie ici.

## Les solutions, de la meilleure à la moins bonne

### 1. CBERS-4A, satellite gratuit à 2 m : ça marche aujourd'hui, en Amérique du Sud

Un satellite brésilien et chinois, libre et sans compte. L'outil livré le lit, en portant seulement sa limite de finesse de 1,6 à 2,5 m (`scripts/63_cbers.py`).

- **Dates** : environ 3 300 machines en ont au moins 10 sans nuage (3 330 ± 750, d'après 240 tirées au sort), 1 300 au moins 15. Dans le désert d'Atacama, sept parcs ou parties de parc en ont plus de 40.
- **Lecture** : douze parcs jamais lus, puis dix-huit cases de plus. Sur les douze premiers, neuf ont au moins 10 dates lisibles ; 81 % de leurs lectures sont à moins de 20° de la direction du parc (critère : 80 %, tenu).
- **Contrôle par le vent d'ERA5, que l'outil n'a pas vu** : à partir de 5 m/s, les parcs regardent à 10° du vent en médiane (74 dates).
- **Écart durable** : retrouvé à 3,4° près d'une moitié des dates à l'autre. **Critère manqué** : 3° demandés.
- **Où ça échoue** : les petites machines des dunes du Ceará (49 lectures acceptées sur 560), et les matins sans vent. Sous 3 m/s, chaque machine regarde où elle veut : un parc du Chili presque toujours dans ce cas n'a que 57 % de lectures à moins de 20°.

**Deux machines suspectes sur 342.** Elles remplissent toutes les conditions d'une règle bien plus stricte que celle de la commande. Toutes deux sont dans les 157 premières, où le hasard en donnerait 0,04 ; les 185 suivantes n'en ont donné aucune :

| | Désert d'Atacama, Chili | Rio Grande do Sul, Brésil |
|---|---|---|
| Position | −22,88479 ; −68,96099 | −30,27080 ; −50,79615 |
| Écart durable au parc | **−15,5°** | **+12,2°** |
| Plus grand écart des autres machines | 8,0° | 6,2° |
| Dates du même côté | 19 sur 20 | 15 sur 16 |
| Par vent d'est, par vent d'ouest | −15,3° et −17,8° | +12,3° et +10,6° |
| Vu au rotor, vu à l'ombre | −16,0° et −15,5° | +12,1° et +14,7° |

**Celle du Chili est confirmée par d'autres images** ([essai 23](protocole_solutions.md#essai-23-résultat--léolienne-du-chili-est-retrouvée)) : sur Google Earth, avec d'autres satellites, de 2017 à 2023 et à l'aveugle, elle est à −10° de ses voisines, sept dates sur sept. Règle écrite d'avance.

![Écart de chaque machine à ses quatre voisines, date par date : la suspecte est à −15° avec CBERS-4A et à −10° sur Google Earth](chili_ecarts.png)

**Le dossier complet tient en une page : [l'éolienne du Chili](chili.md).** Elle est aussi retrouvée sur cinq ans d'images neuves ([essai 56](protocole_solutions.md#essai-56-résultat--tenu-léolienne-du-chili-est-de-travers-depuis-des-années)), règle écrite d'avance, quatre critères tenus sur quatre : de 2020 à 2025, −13,5°, 36 dates sur 40 du même côté, par vent d'est comme par vent d'ouest. Avec un vent de 5 m/s ou plus : 19 dates sur 19.

![L'écart de la suspecte, date par date de 2020 à 2026, et celui des 17 machines du secteur](chili_neuf.png)

**La cause reste inconnue** : rien n'a été mesuré au sol. **Celle du Brésil n'est pas confirmée** ([essais 23 et 24](protocole_solutions.md#essais-23-et-24-résultat--léolienne-du-brésil-nest-pas-confirmée)) : −5° sur Google Earth au lieu de +8°. Son écart n'est pas durable, il va et vient. Cette règle stricte a été écrite après avoir vu les lectures ; celle de `eolien offsets`, qui trouve les deux mêmes machines, non.

### 2. Des photos d'avion refaites chaque année : ça marche en Europe, sans défaut prouvé pour l'instant

Essayé aux Pays-Bas et en Flandre, sur 1 988 machines et 30 séries de photos (`scripts/67_yearly_photos.py`). L'outil livré les lit sans aucun réglage.

- **Lecture** : 85 % des directions sont à moins de 20° de celle du parc (critère : 80 %, tenu).
- **Écart durable** : retrouvé à 3,2° près d'une moitié des dates à l'autre. **Critère manqué de peu** : 3° demandés.
- **Aucun défaut établi.** Quatre machines examinées, aucune ne remplit toutes les conditions écrites d'avance. Sur 606 machines à 10 dates ou plus, aucune n'a d'écart durable de 15° : un défaut permanent aussi gros y touche moins d'une machine sur cent. **Il faut donc regarder beaucoup de machines pour en trouver une.**
- **Contrôle par un second appareil** : le laser retrouve environ un tiers de l'écart durable lu en photo (pente de 0,31 ; le hasard des photos en laissait attendre 0,37). C'est le bon sens, mais l'intervalle touche zéro (−0,05 à 0,63 ; 205 machines). **Critère manqué de peu** : c'est un indice, pas une preuve.
- **Une troisième suspecte**, en Allemagne juste après la frontière (50,93105 ; 6,27254). Elle est tournée de +20° par rapport à ses deux voisines, en moyenne sur 9 photos. Vérifié à l'œil par l'IA, à l'aveugle : ce n'est pas une erreur de lecture. Mais son écart varie de −8 à +54°, ce qui ne ressemble pas à un simple défaut de réglage.

| Où | Images | Dates par machine | Éoliennes du pays | État |
|---|---|---|---|---|
| **Pays-Bas** | [photos d'avion annuelles](https://data.overheid.nl/en/dataset/84304-luchtfoto-beeldmateriaal-2024-25cm-rgb-open-data), 25 cm ou mieux | jusqu'à 15 séries, de 2016 à 2026 | 4 355 | **essayé** |
| **Flandre** | [photos d'avion annuelles](https://www.vlaanderen.be/datavindplaats/catalogus/orthofotomozaiek-middenschalig-winteropnamen), 25 cm puis 15 cm | 15 séries, de 2012 à 2026 | 1 200 | **essayé** |
| **France** | [IGN](https://cartes.gouv.fr/) : satellite SPOT à 1,5 m, une image par an ; Pléiades ; photos d'avion à 0,2 m tous les 3 ou 4 ans | 10 dates utiles en moyenne par machine : 7 satellite, 3 avion | 11 005 | **essayé** : 589 parcs, 6 776 machines, [aucun défaut établi](protocole_france.md) |
| **Wallonie** | [photos d'avion](https://geoservices.wallonie.be/), 17 séries de 2006 à 2026 | 12 utiles au plus | 292 dans les parcs d'au moins 8 | **essayé** : une machine remplit toutes les conditions |
| **Mecklembourg-Poméranie, Allemagne** | [photos d'avion](https://www.geodaten-mv.de/), une série par an, chacune sur une partie du pays | 8 à 10 séries par parc | 1 573 dans les parcs d'au moins 8 | **essayé** |
| **États-Unis** | [NAIP](https://naip-usdaonline.hub.arcgis.com/), 0,6 m, tous les 2 ou 3 ans, heure exacte | 5 à 7 ; en Indiana, 3 de plus sur 1 676 machines ([photos de l'État](https://registry.opendata.aws/in-imagery/), comptées) | 77 689 | [fait](protocole_solutions.md#essai-17-résultat--les-états-unis) sur 26 684 machines : aucune établie |
| **Rhénanie-du-Nord, Allemagne** | [photos d'avion depuis 1970](https://ckan.open.nrw.de/dataset/83e1e09a-d42e-4fe8-95c7-0ea2b6822957), 10 cm depuis 2014 | à compter | à compter | le serveur ne répond pas à la machine de calcul |

Aux États-Unis, avec six ou sept dates utiles, un défaut ajouté de 15° est signalé une fois sur trois environ, et un de 20° six fois sur dix. C'est moins qu'attendu d'après le premier tableau.

### 3. Se passer d'un exploitant : écarter les fausses pistes, puis chercher un changement

Un écart durable n'est pas toujours un défaut. Quatre causes se contrôlent avec des données gratuites, ici sur les 342 machines qui ont au moins 10 dates (`scripts/65_without_operator.py`, `results/sans_exploitant_bilan.json`) :

| Cause possible | Contrôle | Résultat |
|---|---|---|
| **Le terrain** dévie le vent | relief [Copernicus](https://registry.opendata.aws/copernicus-dem/) à 30 m, calcul d'écoulement | compte peu : 0,8°, pour des écarts de 4 à 6° d'une machine à l'autre |
| **Une voisine** perturbe le vent | dates sans machine en amont à moins de 1 500 m | les deux suspectes gardent leur écart |
| **Le vent tourne** d'un bout à l'autre du parc | les écarts suivent-ils une pente régulière ? | oui au Pérou : 27° sur 6 km. À retirer, voir plus bas |
| **Le réglage** de la machine change | l'écart saute-t-il à une date, chez elle et pas chez ses voisines ? | aucun saut assez net |

**Les deux suspectes passent ces contrôles.** Le relief ne leur donne aucun écart. Sans sillage, elles gardent −15,3° et +12,2°. Celle du Brésil est décalée du même côté par vent du nord (+12,7°) et par vent d'est (+10,8°), alors que le relief dévierait ces deux vents en sens contraires.
Il reste un défaut de réglage, ou une cause trop locale pour nos cartes.

**Un changement brusque prouverait un défaut à lui seul** : le terrain ne change pas d'un coup, et l'image dit si une nouvelle machine est apparue à côté. Aucun n'est assez net sur ces 342 machines. La meilleure piste, au Ceará, saute de 11,5° en juin 2023, mais avec 7 % de risque d'être un hasard, pour 5 % permis.
La recherche voit mal : avec 20 dates ou plus, elle trouve un saut de 20° une fois sur deux ; avec moins de dates, presque jamais. N'avoir rien trouvé ne dit donc pas qu'il n'y a rien.

**Deux garde-fous pour `eolien offsets`.** Au Pérou, le même jour, les machines regardent 134° au sud du parc et 186° au nord-est, et leurs voisines aussi : c'est le vent qui tourne. La commande en signale pourtant 16 sur 38. Essai sur les 18 parcs :

| `eolien offsets` | Machines signalées, sur 381 | Défaut ajouté de 10° retrouvé, avec 10 à 19 dates | de 15° |
|---|---|---|---|
| telle que livrée | 32 | 65 % | 91 % |
| virage du vent retiré, quand il est net | 19 | 62 % | 92 % |
| et rotor et ombre d'accord, lus séparément | **15** | 61 % | 90 % |

Moitié moins d'alertes, presque autant de défauts retrouvés, mais réglé après coup sur ces mêmes parcs. **Rejugé en Europe, sur 120 parcs jamais lus : le premier garde-fou ne nuit pas** (38 alertes au lieu de 42, un point perdu sur les défauts de 10 et 15°). Il sert surtout en terrain accidenté. Le second n'a pas pu être rejugé : l'heure de ces photos n'est pas publiée, donc l'ombre n'est pas lue.
**Le premier garde-fou est dans l'outil depuis la 1.6.0** (colonne `wind_turn_deg`). Le second n'y est pas.

**Comparer chaque machine à ses voisines du même jour, plutôt qu'au parc : essayé, abandonné.** Prometteur en Amérique du Sud (20 points de mieux sur un défaut de 10°), sans aucun gain en Europe (`scripts/70_neighbours.py`).

**Pour trancher sur les deux suspectes d'Amérique du Sud** : Google Earth Pro, gratuit, garde d'anciennes images plus fines. Une personne peut y regarder, à l'écran, si la machine est tournée autrement que ses voisines. Si oui, ce n'est pas une erreur de lecture. Si l'écart n'existe pas avant une certaine date, le réglage a changé : c'est la preuve cherchée.
**Fait pour le Chili** (essai 23) : l'écart y est, dès 2017, donc sans changement visible. **Fait pour le Brésil** (essais 23 et 24) : l'écart durable n'y est pas. Depuis 2021, la machine s'écarte de 17 à 55° par vent du nord ; ce n'est qu'une piste, vue après coup.
**Pour celle d'Allemagne** : le Land publie ses photos d'avion depuis 1970, prises par un autre service. La règle de jugement est déjà écrite (essai 10 du protocole). Leur serveur ne répond pas à la machine de calcul : à refaire depuis un autre réseau.

**Le seul désalignement public connu n'a pas d'image** : à [SMARTEOLE](https://zenodo.org/records/7342466), en France, une machine a été tournée exprès, jusqu'à 20°, par périodes. Vérifié le 29 décembre 2026 sur tout le catalogue : aucune des images prises pendant ces essais, toutes à 1,5 m, ne tombe pendant qu'elle était tournée. Ses capteurs, eux, ont servi à juger `eolien offsets` ([essai 35](#sur-une-vraie-machine-mise-de-travers-exprès)).

**Images fines sur les parcs à capteurs publics, cherchées le 29 décembre 2026.** Le catalogue public du CNES en signale 42 avec 20 % de nuages au plus, sur quatre parcs (`scripts/108_fine_images.py`). Encore faut-il que la nacelle soit restée immobile : sinon on ne sait pas où elle pointait à la seconde de la prise.

| Parc | Images | Machines en marche, au total | Dont nacelle immobile (10° au plus en une vingtaine de minutes) |
|---|---|---|---|
| Penmanshiel | 10 | 99 | **37** |
| Hill of Towie | 18 | 286 | 20 |
| Kelmarsh | 7 | 25 | 5 |
| La Haute Borne | 7 | 12 | 3 |

- **Les meilleures : Penmanshiel, 15 juin 2023 et 11 octobre 2019**, neuf nacelles immobiles chacune. La seconde est déjà lue par Google Earth.
- **La Haute Borne est épuisée** : trois lectures sûres en sept images. Le vent y était faible à chaque passage.
- **Aucune n'est gratuite pour un particulier.** Le CNES les donne aux membres d'un organisme adhérent de DINAMIS. L'ESA a suspendu l'accès aux siennes. La mosaïque européenne Copernicus (2 à 4 m) ne donne pas la date de chaque endroit et son serveur refuse la machine de calcul. OpenAerialMap n'a rien. Le service anglais n'a plus que du laser. Des revendeurs les vendent, environ 20 $ le parc : **écarté, le responsable ne paie rien.**
- **Ce qu'elles apporteraient** : la précision de lecture à 0,5 m face à des capteurs. Pas la preuve qu'un parc est mal réglé : à Penmanshiel, le défaut de 3 à 4° touche toutes les machines, et le vent n'est pas connu à ce niveau.

### 4. Sentinel-2 (10 m) et VENµS (5 m) : non, pas en l'état

Ils repassent tous les 2 à 5 jours. Un lecteur à part a été écrit pour eux (`scripts/64_coarse_shadow.py`).

- **En Oklahoma, ça marche** : direction du parc à 7 ou 8° du vent ; huit défauts de 10°, simulés dans de vraies images, dépassent tous les seize machines sans défaut (141 dates).
- **Ailleurs, non** : un seul parc sur sept passe avec VENµS. Contre les capteurs de La Haute Borne, Sentinel-2 ne fait pas mieux que le hasard.
- **Pourquoi** : ces satellites passent toujours à la même heure. Là où le vent change peu, l'ombre du rotor tombe toujours au même endroit et se confond avec le sol.
- **Piège découvert** : des points **sans éolienne** donnent aussi des lectures d'accord entre elles. « Les machines sont d'accord avec leur parc » ne prouve donc rien pour ce lecteur.

Aucune publication trouvée sur la lecture de l'orientation avec ces deux satellites.

**En revanche, un arrêt long y laisse une trace** ([essai 43](protocole_solutions.md#essai-43-résultat--manqué-de-peu-mais-leffet-est-là)). Des machines danoises sont comparées à elles-mêmes, un mois sans production contre un mois normal : 21 sur 27 sont plus brillantes à l'arrêt. Critère manqué d'une machine.

**Face aux capteurs, un seul passage dit souvent si une grande éolienne tourne** ([essai 44](protocole_solutions.md#essai-44-résultat--on-voit-si-elle-tourne-mais-trop-de-fausses-alertes-dans-un-parc)). Kelmarsh et Hill of Towie, machines de 82 à 92 m, jamais vues par le réglage : 25 arrêts sur 31 trouvés par vent de 5 m/s ou plus. Mais 17 % des machines en marche sont signalées à tort, pour 10 % permis : pas livré. **Sur des machines de 50 à 70 m, rien** : 1 mois d'arrêt trouvé sur 75 ([essai 45](protocole_solutions.md#essai-45-résultat--manqué-les-machines-moyennes-sont-trop-petites)). La durée d'un arrêt reste donc sans réponse.

**Comparer chaque machine à ses voisines dans la même image n'a pas suffi** ([essai 46](protocole_solutions.md#essai-46-résultat--non-prouvé-trop-peu-de-pannes-vues-et-trop-de-fausses-alertes-au-danemark)). À Hill of Towie, 8 mois sans arrêt sur 218 sont signalés à tort, ce qui est bon. Au Danemark, 10 sur 94, ce qui est trop. Et trois mois de panne seulement ont été assez vus, dont un signalé : la panne n'est pas prouvée. Rien n'est ajouté à l'outil.

**Un long arrêt, pris en entier, ressort mieux** ([essai 48](protocole_solutions.md#essai-48-résultat--pas-assez-de-vues-pour-conclure-mais-les-arrêts-vus-ressortent-tous)). Le registre officiel allemand donne les dates d'arrêt de grandes éoliennes. Les deux arrêts assez vus sont trouvés, sans fausse alerte chez leurs voisines ; il en fallait cinq pour conclure. Avec un filtre moins sévère, choisi après coup, quatre sur cinq ressortent, mais l'un des quatre est un chantier, pas une machine immobile.

**Une éolienne est-elle encore debout ? Sentinel-2 le dit souvent** ([essai 49](protocole_solutions.md#essai-49-résultat--la-disparition-se-voit-mais-un-critère-est-manqué-de-deux-machines)). L'ombre du mât s'efface quand la machine est démontée. Dans 46 lieux d'Allemagne jamais regardés, 47 machines démontées sur 57 sont trouvées (il en fallait 85 %), avec 5 fausses alertes sur 235. Le critère principal est manqué de deux machines. Rien n'est ajouté à l'outil.

## Un vrai défaut, confirmé sans image

À La Haute Borne, un parc de quatre machines dont les capteurs sont publics, trois lectures de 2014, sur deux machines à l'arrêt, les montraient tournées 7° à gauche du vent. Celles de 2016 et 2017 ne montraient presque plus rien (−2,0 et +0,6°). Était-ce un vrai défaut, ou une erreur de lecture ?

**La puissance tranche, sans aucune image.** Une machine produit le plus face au vent. En comparant les quatre machines deux à deux, on trouve pour chacune l'angle de girouette où elle produit le plus. En 2014, il tombe à côté de l'angle où elle travaille : elles regardaient **4,3° à gauche du vent** (2,9 à 6,3). Règle écrite avant le calcul, tenue ([essai 13](protocole_solutions.md#essai-13-résultat--les-machines-de-la-haute-borne-étaient-mal-alignées-en-2014)).

- Le défaut est là de 2013 à septembre 2014, sur les quatre machines, et disparaît entre octobre et novembre 2014. L'explication la plus simple est une correction du réglage ; aucun document public ne le dit.
- Un outil public, OpenOA, trouve la même chose avec une autre méthode : −9,5° avant, +3,1° après.
- La taille reste incertaine : 4 à 10° selon la méthode.

![Le défaut des quatre éoliennes de deux mois en deux mois : environ 4° à gauche du vent jusqu'à l'automne 2014, presque rien ensuite](haute_borne_correction.png)

![Deux des machines vues par satellite en juillet 2014 et en mars 2016 : l'écart entre la direction lue et celle des capteurs passe de 7 et 6° à gauche à 2 et 1°](haute_borne_images.jpg)

*Ces deux illustrations sont faites par `scripts/90_haute_borne_example.py`. Les images montrent les deux machines immobiles le 2 juillet 2014 ; les deux autres tournaient et ne disent rien. Images : IGN – ORTHO-SAT, Licence Ouverte.*

Ce que coûte un tel défaut, en ordre de grandeur, tant que la machine n'est pas à pleine puissance : moins de 1 % de production pour 4°, 4 à 5 % pour 10° (d'après la courbure mesurée dans l'essai 13 ; calculé après coup).

**La limite** : les quatre machines étaient décalées ensemble. `eolien offsets`, qui compare une machine à son parc, n'aurait rien signalé. L'image donne la vraie direction de la nacelle ; il faut encore connaître celle du vent, ici grâce aux capteurs.

# Point 2 : prouver la précision sur satellite fin

## La solution : deux images presque au même instant

Une mesure au sol au moment d'une image fine gratuite est rarissime (un seul parc trouvé, voir plus bas). On s'en passe : quand deux satellites photographient la même machine à quelques secondes ou minutes, elle n'a presque pas bougé. La différence entre les deux lectures est l'erreur de l'outil.

1 309 lectures de vraies images, avec l'outil livré, sans rien changer (`scripts/62_same_moment.py`, `results/moment_bilan.json`) :

| Images | Temps entre les deux | Paires | Écart médian | Erreur d'une lecture (95 %) |
|---|---|---|---|---|
| Maxar, 0,3 m | moins de 1,5 minute | 21 | 2,1° | **1,5°** (0,2 à 3,6) |
| Satellogic, 1 m, zones jamais apprises | 1,5 à 5 minutes | 28, sur 7 machines | 2,3° | **1,8°** (1,2 à 3,6) |
| Satellogic, 1 m, zones apprises | moins de 1,5 minute | 135 | 2,3° | 2,2° (1,7 à 3,0) |
| Satellogic, 1 m, zones jamais apprises | 15 à 65 minutes | 198 | 6,7° | la machine a eu le temps de tourner |

**Au total, 214 paires à moins de 5 minutes, sur 99 machines : 2,2° en médiane, aucune à l'envers, aucune à plus de 30°.** C'est le même ordre que sur les photos d'avion comparées au laser (2,5°).

L'outil voit même une machine tourner : quatre fois, en 25 secondes, le rotor et l'ombre ont bougé ensemble de 5 à 15°.

## Ce que ça ne prouve pas

- **Une erreur commune aux deux images.** Le rotor et l'ombre, lus séparément, diffèrent de 3,1 à 4,6° : une telle erreur serait donc petite, mais elle n'est pas exclue.
- **Les autres satellites** : six lectures seulement sur Pléiades, rien sur WorldView à 0,5 m par temps brumeux ni sur les petites machines. Vingt et une paires Maxar, c'est peu.
- **Les machines refusées** : seules les paires acceptées deux fois sont comptées (706 sur 896).
- **Pas de critère écrit d'avance** : l'idée est venue pendant la recherche. L'outil, lui, n'a pas été retouché.

## Contre des capteurs : manqué

L'IGN publie deux mosaïques Pléiades, de 2013 et 2014, sans date. Le [catalogue DINAMIS](https://catalogue-dinamis.data-terra.org/) donne l'heure et l'angle de visée de chaque prise : en les comparant à l'inclinaison des mâts, on retrouve la bonne à la seconde. À La Haute Borne, des capteurs notaient alors la direction des nacelles toutes les dix minutes (`scripts/72_pleiades_sensors.py`).

- **Les règles étaient publiées avant d'ouvrir les capteurs, et le résultat est mauvais** : 8,4° de médiane.
- **La vérité y était floue**, ce qu'on ne pouvait pas savoir d'avance : quatre nacelles sur six balayaient 21 à 57° pendant les vingt minutes autour de l'image, par vent faible. Les quatre lectures tombent dans l'arc balayé. Le pire écart vient d'une machine arrêtée, dont le capteur était décalé de 20°.
- **L'écart de 7,8° sans explication, sur une nacelle immobile, en a maintenant une** : ce jour-là, les quatre machines regardaient 4 à 10° à gauche du vent ([essai 13](protocole_solutions.md#essai-13-résultat--les-machines-de-la-haute-borne-étaient-mal-alignées-en-2014)).
- **Deuxième essai, sur des photos d'avion de 2014 : manqué aussi**, et pour la même raison. L'heure de vol, qui n'est pas publiée, a été retrouvée à quelques minutes près par l'ombre des mâts. Mais les quatre nacelles venaient de tourner de 25 à 52° par vent faible : 18,1° d'écart médian ([essai 12](protocole_solutions.md#essai-12-résultat--photos-davion-de-2014-face-aux-capteurs)).
- **Ce que ça change** : ces essais ne confirment pas la précision de 2,2°, et ne la contredisent pas non plus. Il faudrait davantage d'images, par vent plus fort.

## Les autres voies

| Voie | Verdict |
|---|---|
| Comparer trois mesures entre elles (rotor, ombre, voisines) sans vérité | essayé : se trompe de 1,3° face au laser, plus que le degré permis. Pas utilisé |
| Capteurs de nacelle et image datée | **essayé, manqué** : deux images Pléiades à 0,5 m sur La Haute Borne, six lectures, 8,4° de médiane et 17,8° au pire, pour 5° et 15° demandés. L'image de 2014 est bonne (3,2°), celle de 2013 non (9,9°) |
| Archives Pléiades du CNES ([PWH](https://dinamis.data-terra.org/pleiades-world-heritage-pwh/)) : 4 millions d'images à 0,5 m, avec l'heure | **la meilleure piste, mais fermée aux particuliers** : il faut qu'un organisme (université, laboratoire, service public, association d'intérêt public) adhère à DINAMIS. Cinq jours de plus à La Haute Borne avec des capteurs, et beaucoup de dates sur les parcs français |
| Acheter une image à une date où des capteurs mesuraient | **écarté** : rien de payant (responsable, 29 décembre 2026). Les dates utiles sont connues, voir plus haut |
| Images [Planet](https://planet.com/markets/education-and-research/) quotidiennes à 3 m | compte universitaire obligatoire ; trop grossier pour ce point, à essayer pour le point 1 |

## Un parc entier de travers, retrouvé sur cinq années neuves

À Penmanshiel, en Écosse, 14 éoliennes dont les capteurs sont publics. **Elles regardent 3 à 4° à gauche du vent, toutes, chaque année depuis 2017.** À Kelmarsh, le parc témoin du même constructeur, la même méthode donne presque zéro.

![Défaut par la puissance, de 2016 à 2024 : Penmanshiel reste 3 à 4° à gauche du vent, Kelmarsh reste autour de zéro](penmanshiel_defaut.png)

- **Découvert par hasard, puis vérifié.** Vu d'abord sur trois années. La règle a été écrite et envoyée, puis cinq années fermées ont été ouvertes : 70 valeurs sur 70 du même côté. Le critère est manqué de peu à cause de 2016, l'année de la mise en service (−1,7° au lieu de −2°).
- **L'image va dans le même sens**, sur quatre dates : −9° en moyenne face aux nacelles. Une partie de cet écart, 4° environ, vient de la référence et non des machines.
- **Mais l'image seule ne l'aurait pas trouvé** : quand tout un parc est tourné pareil, rien ne dépasse. Il a fallu les capteurs.
- **L'exploitant n'a publié aucune raison.** Il a même donné ces données pour un concours public sur les défauts d'alignement. La cause la plus probable est une girouette mal compensée ([détail](protocole_solutions.md#essai-30-la-cause--pas-de-raison-publique)). La perte est petite, moins de 1 % de la production.
- **La taille dépend du calcul** : de 2 à 5,6° selon les voisines comparées. Le côté, lui, ne change jamais.

Détails : [essai 30](protocole_solutions.md#essai-30-résultat--oui-3-à-4-à-gauche-du-vent-depuis-2017).

## Ce que les cas étudiés valent aujourd'hui

| Où | Écart | Comment | Preuve |
|---|---|---|---|
| **La Haute Borne**, France, 4 machines, 2013 à 2014 | 4° à gauche du vent | puissance ; un autre outil trouve pareil ; disparaît à l'automne 2014 | **prouvé**, par les capteurs |
| **Penmanshiel**, Écosse, 14 machines, depuis 2017 | 3 à 4° à gauche du vent | puissance, cinq années neuves, parc témoin à zéro | **prouvé**, par les capteurs |
| **Allemagne**, 50,93105 ; 6,27254 | 17,5° à droite de ses voisines, 11 à 12° face aux deux plus régulières | trouvée par l'image ; revue sur Google Earth, 9 dates sur 9 du même côté | **solide, mais sans mesure au sol** |
| **Chili** (essais 23 et 56), −22,88479 ; −68,96099 | 13,5° à gauche de ses voisines, depuis 2017 au moins | trouvée par l'image ; revue sur Google Earth, puis sur 40 dates neuves, par les deux vents | **la plus solide trouvée par l'image, mais sans mesure au sol** ; cause la plus probable : [un capteur de vent décalé](chili.md#pourquoi-elle-est-de-travers) |
| **Chine, un parc de 134 machines**, lieu secret : neuf machines (essai 31) | 4 à 13° et plus, face au vent | puissance, six trimestres de suite du même côté ; le hasard en donnerait 0,07 | **indice fort, pas une preuve** : règle choisie après coup, critère principal manqué. Aucune image possible |
| **Grèce (10 machines) et Irlande du Nord (6 machines)** : aucune (essai 32) | rien de lisible | puissance, girouette ou laser au sol, six mois | **impossible à juger** : un défaut de 5° y pèse 1 à 2 % de la puissance, l'écart ordinaire entre machines environ 30 % |
| Wallonie | 13° | dix dates d'avion ; le laser d'un jour ne la voit pas | non tranchée |
| Taïwan, 2 machines ([essai 53](protocole_solutions.md#essai-53-résultat--deux-machines-passent-la-règle-aucune-nest-mal-réglée)) | variable | photos d'État de 15 cm, 119 machines mesurées | **écartées** : l'une ne s'écarte que par vent du nord, l'autre change de côté |
| Pays-Bas, 17 machines | 5 à 18° | photo et laser du même côté | **ne prouve rien** : on en attend 14 sans aucun défaut |
| Illinois, Indiana, Brésil | variable | photos d'avion ou satellite | démenties ou pas confirmées |

**La réserve sur les deux cas prouvés.** Leur taille n'a jamais été vérifiée sur un défaut connu. Le seul essai possible, une petite éolienne suisse décalée exprès de 4 puis 6°, est manqué : le calcul ne retrouve ni l'un ni l'autre ([essai 33](protocole_solutions.md#essai-33-résultat--manqué-les-décalages-imposés-ne-se-voient-pas)). Elle est seule, sans voisine, alors que les deux cas prouvés comparent des machines entre elles : l'échec ne les dément pas, il ne les confirme pas non plus.

**Cherché encore le 29 décembre 2026, sans succès** ([essais 50](protocole_solutions.md#essai-50-résultat--un-vrai-signal-mais-aucune-machine-à-nommer) [et 51](protocole_solutions.md#essai-51-résultat--trop-peu-de-machines-mesurées-et-un-faux-cas)). Au Danemark, des machines s'écartent bien du même côté d'une année à l'autre, 22 contre 8 sur des photos neuves, mais on ne peut en nommer aucune. En Allemagne, la production publique de la suspecte est celle de son parc, divisée à parts égales : elle ne prouve rien.

**L'Allemagne et le Chili sont les deux exemples à montrer pour l'image. La Haute Borne et Penmanshiel sont les deux défauts prouvés.** Aucun cas ne réunit encore les deux : trouvé par l'image seule, puis prouvé par une mesure au sol. Le Chili passe devant depuis l'essai 56 : l'écart y tient par vent d'est et par vent d'ouest, alors que l'Allemagne n'est vue presque que par vent d'est. Un vent dévié sur place reste possible en Allemagne, et peu probable sans être exclu au Chili : à Hill of Towie, il suffisait à expliquer des écarts de 6 à 14°.

**Quarante et une machines, l'image face aux capteurs** (essai 29) : sur huit suspectes désignées par l'image avec 4 à 7 dates, une seule est confirmée. Sur une colline, le vent change d'un bout à l'autre du parc : une machine bien réglée peut regarder à 15° de ses voisines.

**À quel point est-ce rare ?** Aux Pays-Bas, pays plat, 0,5 % des machines au plus s'écartent durablement de plus de 10° de leurs voisines ([essai 28](protocole_solutions.md#essai-28-résultat)).

# La suite

**Rien ici ne dépend d'un exploitant.** Deux choses dépendent du responsable :

1. ~~Regarder les suspectes dans Google Earth~~ : fait pour la Wallonie, le Chili, le Brésil et l'Allemagne.
2. **S'il a un lien avec une école, une université ou un service public** : demander si l'organisme adhère à DINAMIS. Aucun prix n'est annoncé, et cela ouvre toutes les archives Pléiades.

Le reste de CBERS-4A est fait pour les parcs vus au moins 14 jours : 869 machines jugées, aucune suspecte (essai 25). La France, la Wallonie, le Mecklembourg, les États-Unis et les Pays-Bas sont faits. **Aux États-Unis, 26 684 machines n'ont donné aucun exemple établi** : les suspectes des photos ne se retrouvent pas au laser. Chercher plus de machines avec peu de dates ne suffit donc pas : il faut plus de dates par machine, et deux sources. Le défaut à chercher est rare : moins d'une machine sur cent à 15°.

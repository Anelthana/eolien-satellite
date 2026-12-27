# Solutions aux points 1 et 2

Recherche du 27 décembre 2026, sur les deux premiers blocages de [`blocages.md`](blocages.md). **L'outil livré n'a pas changé.** Critères écrits avant de mesurer, puis résultats un par un, échecs compris : [`protocole_solutions.md`](protocole_solutions.md).

## En bref

| Question | Réponse | Ce qui manque encore |
|---|---|---|
| **1. Trouver une machine mal alignée** | **Possible pour un gros défaut (10 à 15°)**, en revoyant le même parc 10 à 20 fois. L'outil livré et sa commande `eolien offsets` le font déjà, avec un satellite gratuit à 2 m. Deux garde-fous, trouvés ici, divisent ses alertes par deux. Un défaut de 5° reste le plus souvent caché | un défaut prouvé : deux machines sont suspectes, aucune n'est confirmée. En Europe, des images à ouvrir |
| **2. Prouver la précision sur satellite fin** | **Oui pour l'essentiel** : deux images de la même machine, prises à moins de 5 minutes, sont lues à 2,2° près en médiane (214 paires), jamais à l'envers | une erreur commune aux deux images ne se verrait pas |

# Point 1 : trouver une machine mal alignée

## L'idée

Une seule image ne dit rien : sans défaut, une machine s'écarte déjà de ses voisines de 9 à 13°. Mais cet écart change d'une date à l'autre, alors qu'un défaut reste. **Il faut donc revoir la même machine de nombreuses fois**, et regarder son écart durable à son parc.

## Ce que la commande livrée retrouve

Essai sur de vraies images de 18 parcs (517 machines), à 2 m. On ajoute un défaut connu à une machine à la fois, puis on lance `eolien offsets`, écrite bien avant ces images (`results/sans_exploitant_bilan.json`) :

| Dates utiles par machine | Machines | Défaut de 5° signalé | de 10° | de 15° |
|---|---|---|---|---|
| 3 à 9 | 100 | 10 % | 37 % | 68 % |
| **10 à 19** | 198 | 29 % | **65 %** | **91 %** |
| 20 ou plus | 83 | 24 % | 67 % | 96 % |

- **Date utile** : machine acceptée, et parc bien d'accord ce jour-là. Les 83 machines qui en ont 20 ou plus sont toutes dans le désert d'Atacama, où le vent est souvent faible à l'heure du satellite : elles ne font donc guère mieux.
- **Sans défaut ajouté**, la commande signale 32 machines sur 381. La moitié sont dans un seul parc, au Pérou, où c'est le vent qui tourne (solution 3). Deux des autres sont décrites plus bas.
- **Pourquoi 5° restent cachés** : sans défaut connu, une machine s'écarte déjà durablement de son parc de 3,9° (1,9 à 5,7 à 95 %, 140 machines), et de 3,6° dans une seconde série de parcs (185 machines). Ajouter des dates n'y change pas grand-chose.
- **Un gros défaut est aussi celui qui coûte** : voir le tableau suivant.
- **Réserve** : cet essai a été ajouté au protocole après coup. La règle de la commande, elle, n'a pas été touchée.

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

**Ce sont des défauts probables, pas des défauts prouvés** : voir la solution 3. Cette règle stricte a été écrite après avoir vu les lectures ; celle de `eolien offsets`, qui trouve les deux mêmes machines, non.

### 2. Des photos refaites chaque année : la meilleure voie en Europe, pas encore essayée

L'outil livré lit déjà ces images. Les sites sont fermés à la machine de calcul : c'est la première chose à ouvrir.

| Où | Images | Dates par machine | Éoliennes du pays |
|---|---|---|---|
| **France** | [IGN](https://cartes.gouv.fr/) : satellite SPOT à 1,5 m, une image par an ; photos d'avion à 0,2 m tous les 3 ou 4 ans | environ 7 lectures acceptées sur SPOT en 12 ans (estimation), plus 3 ou 4 photos d'avion | 11 005 |
| **Pays-Bas** | [photos d'avion annuelles](https://data.overheid.nl/en/dataset/54436-luchtfoto-beeldmateriaal-2024-25cm-rgb-open-data), 25 cm ou mieux | une par an, depuis 2016 semble-t-il | 4 355 |
| **Flandre** | [photos d'avion annuelles](https://www.vlaanderen.be/datavindplaats/catalogus/orthofotomozaiek-middenschalig-winteropnamen), 25 cm puis 15 cm, jour de vol fourni | une par an, au moins depuis 2015 | 1 200 |
| **États-Unis** | [NAIP](https://naip-usdaonline.hub.arcgis.com/), 0,6 m, tous les 2 ou 3 ans, heure exacte | 5 à 7 ; en Indiana, 3 de plus sur 1 676 machines ([photos de l'État](https://registry.opendata.aws/in-imagery/), comptées) | 77 689 |

Attendu, d'après le premier tableau : avec une dizaine de dates, un défaut de 15° serait signalé dans 68 à 91 % des cas, un défaut de 10° dans 37 à 65 %. Ces photos sont plus fines que CBERS-4A, mais c'est surtout le vent, pas la finesse, qui limite.
Estimation SPOT : trois années par tranche, acceptées à 39, 50, 60 et 80 % ([`blocages.md`](blocages.md)).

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

Moitié moins d'alertes, presque autant de défauts retrouvés. **Réglé après coup, sur ces mêmes parcs : à rejuger ailleurs.** Ce n'est pas dans l'outil livré : il faut une nouvelle version, donc l'accord du responsable.

**Pour trancher sur les deux suspectes** : Google Earth Pro, gratuit, garde d'anciennes images plus fines. Une personne peut y regarder, à l'écran, si la machine est tournée autrement que ses voisines. Si oui, ce n'est pas une erreur de lecture. Si l'écart n'existe pas avant une certaine date, le réglage a changé : c'est la preuve cherchée.
Rien ne dit que de bonnes images y existent à ces deux endroits.

**Le seul désalignement public connu ne nous sert pas** : à [SMARTEOLE](https://zenodo.org/records/7342466), en France, une machine a été tournée exprès, par périodes. Sur la seule image repérée pendant ces essais, le 25 avril 2020, elle suivait son parc.

### 4. Sentinel-2 (10 m) et VENµS (5 m) : non, pas en l'état

Ils repassent tous les 2 à 5 jours. Un lecteur à part a été écrit pour eux (`scripts/64_coarse_shadow.py`).

- **En Oklahoma, ça marche** : direction du parc à 7 ou 8° du vent ; huit défauts de 10°, simulés dans de vraies images, dépassent tous les seize machines sans défaut (141 dates).
- **Ailleurs, non** : un seul parc sur sept passe avec VENµS. Contre les capteurs de La Haute Borne, Sentinel-2 ne fait pas mieux que le hasard.
- **Pourquoi** : ces satellites passent toujours à la même heure. Là où le vent change peu, l'ombre du rotor tombe toujours au même endroit et se confond avec le sol.
- **Piège découvert** : des points **sans éolienne** donnent aussi des lectures d'accord entre elles. « Les machines sont d'accord avec leur parc » ne prouve donc rien pour ce lecteur.

Aucune publication trouvée sur la lecture de l'orientation avec ces deux satellites.

# Point 2 : prouver la précision sur satellite fin

## La solution : deux images presque au même instant

Il n'existe pas de mesure au sol au moment d'une image fine gratuite. On s'en passe : quand deux satellites photographient la même machine à quelques secondes ou minutes, elle n'a presque pas bougé. La différence entre les deux lectures est l'erreur de l'outil.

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
- **Les autres satellites** : rien sur Pléiades, WorldView à 0,5 m par temps brumeux, ou les petites machines. Vingt et une paires Maxar, c'est peu.
- **Les machines refusées** : seules les paires acceptées deux fois sont comptées (706 sur 896).
- **Pas de critère écrit d'avance** : l'idée est venue pendant la recherche. L'outil, lui, n'a pas été retouché.

## Les autres voies

| Voie | Verdict |
|---|---|
| Comparer trois mesures entre elles (rotor, ombre, voisines) sans vérité | essayé : se trompe de 1,3° face au laser, plus que le degré permis. Pas utilisé |
| Capteurs de nacelle et image datée | possible en France, avec les images de l'IGN. Sites à ouvrir |
| Acheter une image à une date où des capteurs mesuraient | trois images repérées ([`etude.md`](etude.md)). Utile seulement si un jury exige une mesure au sol |
| Images [Planet](https://planet.com/markets/education-and-research/) quotidiennes à 3 m | compte universitaire obligatoire ; trop grossier pour ce point, à essayer pour le point 1 |

# La suite

**Rien ici ne dépend d'un exploitant.** Trois choses dépendent du responsable :

1. **Accepter une nouvelle version** de `eolien offsets`, avec les deux garde-fous, une fois rejugée sur des parcs jamais lus. Environ 3 000 autres machines d'Amérique du Sud ont assez de dates pour cela, sans rien ouvrir.
2. **Regarder les deux suspectes** dans Google Earth Pro.
3. **Ouvrir les sites d'images** à la machine de calcul : `data.geopf.fr` (France), `service.pdok.nl` (Pays-Bas), `geo.api.vlaanderen.be` (Flandre), `planetarycomputer.microsoft.com` et `naipeuwest.blob.core.windows.net` (États-Unis). Même outil, même commande.

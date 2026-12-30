# Eolien

**Trouver vers où sont tournées les éoliennes, à partir d'images satellite.** Pour des milliers de machines à la fois, sur un ordinateur ordinaire, sans GPU.

[![Tests](https://github.com/Anelthana/eolien-satellite/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Anelthana/eolien-satellite/actions/workflows/tests.yml)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

![Huit éoliennes vues du ciel, avec une flèche dans la direction lue par le programme](docs/exemples.jpg)

*Direction lue par la version 1.3.0, en degrés depuis le nord, sur des exemples choisis. Photos aériennes : [LINZ](https://www.linz.govt.nz/), CC-BY-4.0, recadrées et annotées.*

Chaque éolienne est lue deux fois, **sur elle-même et dans son ombre**. Si les deux lectures se contredisent et qu'aucune ne l'emporte nettement, la machine est signalée « à vérifier ».

## Résultats

| Essai des réseaux actuels (les mêmes depuis la 1.5.0) | Résultat |
|---|---|
| **50 pays**, 2 344 photos de 1 101 lieux, images de 0,3 à 0,6 m | **85 %** des machines lues et acceptées (72 % en Inde, 87 % ailleurs) ; environ 2 % d'erreurs franches (0,6 à 7,0 %) parmi les lectures que l'œil peut juger ; environ une lecture tirée au sort sur cinq était trop floue pour être jugée |
| **Laser, Estonie**, photos aériennes ramenées à 0,5 m | 189 lectures acceptées sur 226 ; écart médian de **2,7°** ; 2 désaccords de plus de 30° |
| **Laser, Espagne, Canaries, Flandre, Luxembourg et Japon**, machines jamais vues, photos aériennes ramenées à 0,5 m | 405 lectures acceptées sur 458 ; écart médian de **2,5°** ; 3 désaccords de plus de 30°, où la photo donne raison à l'outil |
| **Face à la météo seule**, 594 lectures des deux essais laser ci-dessus | l'outil est à **2,7°** du laser, la direction du vent au même moment (modèle ERA5) à 16,2° ([détail](docs/etude.md#limage-fait-elle-mieux-que-la-météo-)) |
| **Laser, Californie**, 586 machines, dont beaucoup de petites | 454 acceptées ; écart médian de 7,3° ; 51 à plus de 30° du laser, dont 14 désaccords de sens. La photo et le laser sont à 1 h 30 l'un de l'autre : la machine a pu tourner |
| **Toute la France**, 589 parcs, 6 776 machines, images satellite de 1,5 m et photos aériennes de l'IGN | aux dates où le parc est d'accord avec lui-même, 89 % des 50 453 lectures satellite sont à moins de 20° de sa direction, 1 % à l'envers ; à toutes les dates où 4 machines sont lues, 85 et 2 %. **Aucune machine mal alignée n'est établie** : quatre critères manqués sur six ([détail](docs/protocole_france.md)) |
| **Lieux sans éolienne**, 877 points | aucune machine inventée : les 3 lectures acceptées montrent, à l'œil, de vraies machines absentes de la liste ; 15 % partent « à vérifier » au lieu de « aucune éolienne » |
| **Capteurs des machines**, deux parcs français, images satellite | 18 lectures à 1,5 m : écart médian de 2,6° et de 3,5°. 10 lectures à 0,5 m, satellite et avion : 8,4 et 18,1°, **critères manqués**. Huit nacelles tournaient, mais les deux immobiles sont à 7,8 et 17,8° ([détail](docs/solutions.md#contre-des-capteurs--manqué)) |
| **Une éolienne de travers depuis des années, trouvée par l'image seule**, SGE-39, désert d'Atacama, Chili | **13,5° à gauche de ses voisines sur 40 dates neuves, de 2020 à 2025**, 36 fois du même côté, par vent d'est comme par vent d'ouest. Règle écrite avant d'ouvrir les images : quatre critères tenus sur quatre. Vue aussi sur sept dates d'autres satellites, depuis 2017. **Cause la plus probable : un capteur de vent décalé**, seule explication testée qui résiste ; rien n'a été mesuré au sol ([le dossier](docs/chili.md#pourquoi-elle-est-de-travers)) |
| **Un parc entier mal aligné**, Penmanshiel, Écosse, 14 machines | elles regardent **3 à 4° à gauche du vent, chaque année depuis 2017** : 70 valeurs sur 70 du même côté, sur cinq années ouvertes après avoir écrit la règle. Un parc témoin est à zéro. Prouvé par la puissance et la girouette, **pas par l'image** : elle va dans le même sens, mais ne l'aurait pas trouvé seule. Selon les voisines comparées, la taille va de 2 à 5,6°. L'exploitant n'a publié aucune raison ([graphique](docs/penmanshiel_defaut.png), [détail](docs/protocole_solutions.md#essai-30-la-cause--pas-de-raison-publique)) |
| **Un vrai défaut d'alignement**, La Haute Borne, quatre machines | trois lectures de 2014, sur deux des machines, les montraient 7° à gauche du vent. La puissance le confirme sans image, pour les quatre : 4 à 10° selon la méthode, disparu à l'automne 2014 ([détail](docs/protocole_solutions.md#essai-13-résultat--les-machines-de-la-haute-borne-étaient-mal-alignées-en-2014)) |
| **Une machine suspecte trouvée par l'image seule**, photos d'avion de Wallonie, 2016 à 2026 | la seule à remplir toutes les conditions écrites d'avance : tournée de 10 à 13° par rapport à ses voisines, selon celles que l'on compte, sur 10 dates, et retrouvée à l'œil, à l'aveugle. **Ce n'est pas une preuve** : la plus proche penche de l'autre côté, l'écart est plus petit depuis 2024, le laser d'un seul jour ne le montre pas (+1°), et personne ne l'a contrôlée au sol ([détail](docs/protocole_solutions.md#essai-14-résultat--la-wallonie-et-le-mecklembourg-poméranie)) |
| **Machines à l'arrêt**, Danemark, 2 971 machines jamais vues, photos d'avion réduites à 0,5 m | 51 alertes : une machine nettement de travers du vent. **48 sur 48 confirmées à l'œil par une IA, à l'aveugle ; 18 sur 22 ont perdu au moins 20 % de production ce mois-là d'après l'État**, contre 8 % des autres machines. La moitié des machines sans aucune production échappe à l'image : elles restent face au vent ([images, détail](docs/solutions.md#les-autres-défauts--pales-arrachées-machines-disparues)) |
| **La même règle sur de vraies images satellite**, 50 pays | 18 alertes neuves sur 19 confirmées à l'œil. Sans production publique en face, et avec un vent venu d'un modèle : 14 des 40 alertes sont aussi contredites par les machines voisines, 6 viennent sans doute d'un vent faux ([détail](docs/protocole_solutions.md#essai-37-résultat--la-règle-tient-sur-de-vraies-images-satellite)) |
| **Machines démontées**, Danemark, photos de 2017 et de 2021 | 101 machines vues puis absentes, dont **90 radiées du registre de l'État** ; 85 des 100 machines démontées sont trouvées. Les deux critères, à neuf sur dix, sont **manqués de peu** ([détail](docs/protocole_solutions.md#essai-36-résultat--les-deux-critères-manqués-de-peu)) |
| **Machines cassées ou démontées**, France | 13 machines signalées comme disparues, 6 confirmées à l'œil ; les six sont des accidents officiels. À Santilly, l'outil avait aussi vu la machine brûlée rester bloquée dans la même direction pendant un an. À Greneville-en-Beauce, il voit immobile une éolienne que l'État déclare arrêtée. **À Beaucaire et à Framerville, trois éoliennes que l'État dit en panne regardent à plus de 80° de leurs voisines** ([images](docs/solutions.md#les-autres-défauts--pales-arrachées-machines-disparues)). La même règle, écrite d'avance pour la Wallonie et le Mecklembourg, y est **manquée** : 5 sur 14, la moitié demandée. Après 12 accidents publics sur 27, une machine manque dans la commune, contre 1 fois sur 26 avant l'accident ; que ce soit la bonne n'est vérifié que pour 4 ([détail](docs/protocole_france.md)) |
| **Une machine seule dans l'image, sans l'heure**, 587 machines de France tirées au sort | 514 lectures acceptées, dont 4 fausses à l'œil (0,8 % ; 0,3 à 2,0 %) : trois à l'envers, une sur des traces de tracteur |
| **Deux images satellite à moins de 5 minutes**, 99 machines | 214 paires de lectures ; elles diffèrent de **2,2°** en médiane, jamais de plus de 30° (2,1° sur les 50 paires prises loin des images d'apprentissage) |
| **Défaut d'alignement ajouté** à de vraies lectures, 138 parcs : satellite à 2 m en Amérique du Sud, photos d'avion annuelles aux Pays-Bas et en Flandre | avec 10 à 19 dates, `eolien offsets` (1.6.0) signale un défaut de 10° dans 62 et 63 % des cas, de 15° dans 92 et 94 %. Sans défaut ajouté, elle en signale 12 sur 198 et 19 sur 606 avec autant de dates. **Une alerte n'est pas un défaut** : en France, les machines signalées par satellite ne sont du même côté vues d'avion que 62 fois sur 100, pour 50 par hasard |

Ces essais avaient des règles écrites d'avance, sauf la comparaison à la météo, les deux images à moins de 5 minutes, les défauts ajoutés en Amérique du Sud, les 7° lus à La Haute Borne, et les machines disparues de France, dont la règle est née d'un cas déjà vu. Protocoles, résultats et réserves : [images libres](docs/protocole_libre.md), [laser](docs/protocole_laser.md), [France](docs/protocole_france.md), [solutions](docs/protocole_solutions.md). Les essais de la 1.3.0, refaits avec la 1.6.0 sur les mêmes photos :

| Essai | 1.3.0 | 1.6.0 |
|---|---|---|
| **40 pays**, 2 664 photos de 1 235 machines (79 % en Inde et en Chine), images de 0,3 à 0,6 m : machines acceptées | 68 % | **75 %** |
| Erreurs franches parmi les lectures jugées | aucune sur 256 (taux réel : moins de 1,3 %) | **une sur 322**, une machine lue à l'envers (taux réel : moins de 1,2 %) |
| Lectures jugées à moins de 10° de la référence ; écart médian | 96 % ; 3,5° | 95 % ; 3,3° |
| **99 images Maxar** prises après des catastrophes : lectures acceptées ; à moins de 10° | 80 ; 95 % | 79 ; 92 % |
| Mêmes images : la marge annoncée à 90 % contient la référence | 80 % des cas | **95 %** |
| **Vitesse** sur 4 cœurs, mêmes 1 098 machines | 20 éoliennes par seconde | **25** |

Erreur franche : plus de 30° d'écart, ou pas d'éolienne à cet endroit. Les taux réels sont des maximums, à 95 % de confiance. Aucune image de ce second tableau n'a servi à l'apprentissage. Dans le premier, si, en partie : 77 % des machines de France sont dans des zones où les réseaux ont appris (ailleurs, même résultat : 89 % de 12 877 lectures), comme 164 des 214 paires à moins de 5 minutes. Les règles des grands essais ont été écrites avant de les lire, et leurs taux se recalculent depuis les fichiers de ce dépôt.

## Démarrer

```bash
git clone https://github.com/Anelthana/eolien-satellite.git && cd eolien
pip install .
eolien selftest          # vérifie l'installation, en quelques secondes
eolien run scene.tif --positions parc.csv --acquired 2024-03-07T17:32:00Z --out resultats/
```

- **Il faut** une image GeoTIFF orthorectifiée, à 0,8 m par pixel ou mieux (1,5 m possible), la liste des éoliennes (`id,lon,lat`) et l'heure de prise en UTC. L'heure est lue toute seule si les métadonnées Airbus, Maxar, Planet ou STAC sont à côté de l'image.
- **On obtient** un GeoJSON, un CSV et un rapport : direction, marge d'erreur, et statut de chaque machine (acceptée, à vérifier, absente).

| Commande | Usage |
|---|---|
| `eolien run` | lire une image ou tout un lot |
| `eolien sheet` | planche des machines à vérifier à l'œil |
| `eolien offsets` | repérer les machines mal alignées, à partir de plusieurs dates |
| `eolien stopped` | repérer les machines de travers du vent, donc sans doute à l'arrêt : une image suffit (20 alertes vraies sur 20 au Danemark, 68 sur 70 sur satellite, [mode d'emploi](docs/exploitation.md#chercher-les-machines-à-larrêt)) |
| `eolien find` | chercher les éoliennes sans liste de positions (à l'essai) |

**[Un exemple complet, avec de vraies images](docs/exemple.md)** : 73 éoliennes trouvées puis lues sur une image satellite, sans aucune liste, puis une machine suspecte repérée sur neuf ans de photos.

Avec Docker : `docker build -t eolien . && docker run --rm -v "$PWD:/data" eolien run /data/scene.tif --positions /data/parc.csv --out /data/resultats`

## Comment ça marche

1. L'inclinaison des mâts est mesurée sur l'image, pour savoir où chercher les machines.
2. Deux petits réseaux trouvent l'éolienne, puis lisent sa direction.
3. Deux autres font de même sur l'ombre, redressée comme si l'on regardait depuis le soleil.
4. Les deux lectures sont réunies. Le reste du parc et le vent ne servent qu'à départager l'avant de l'arrière.

Les réseaux ont appris sur des scènes simulées en 3D, puis sur de vraies machines étiquetées sans intervention humaine : satellites en France et dans le monde, photos aériennes de Nouvelle-Zélande et des États-Unis. Toutes ces images sont sous licence ouverte ou du domaine public.

## Limites

- **Précision mesurée contre une vérité sur photos aériennes, peu sur satellite.** Contre un laser pris à quelques minutes de la photo, avec l'heure et l'ombre : écart médian de 2,7° en Estonie (189 lectures), de 2,5° en Espagne, en Flandre, au Luxembourg et au Japon, sur des machines jamais vues (405 lectures) ([détail](docs/etude.md#des-machines-jamais-vues--espagne-canaries-flandre-luxembourg-japon)). Sur de vraies images satellite, il n'y a que 24 lectures comparées à des capteurs, dans deux parcs : 18 bonnes à 1,5 m, et 6 à 0,5 m où l'écart médian est de 8,4° ; le mouvement des nacelles ne l'explique pas entièrement, les deux immobiles sont à 7,8 et 17,8°. Autre preuve : la même machine, sur deux images satellite prises à moins de 5 minutes, est lue à 2,2° près en médiane (214 paires) ; une erreur commune aux deux images ne s'y verrait pas ([détail](docs/solutions.md)). Les autres références ont été annotées par une IA (Claude), sans voir les résultats, et non par un expert. À compléter avant tout usage contractuel.
- **Une partie des machines reste à vérifier à la main**, surtout les petites à mât en treillis et les images floues, fréquentes en Inde. L'option `--close-up 1.7` en repêche une partie ([mode d'emploi](docs/exploitation.md)).
- **Les petites éoliennes (pales de moins de 16 m) demandent l'heure de la photo.** Sans elle, l'outil peut accepter une lecture à l'envers : 21 désaccords de sens pour 400 lectures dans un grand parc californien, contre 14 pour 454 avec l'heure, qui lui permet de contrôler l'ombre. Le grand gain de la 1.5.0 sur ces machines n'est vu qu'en Californie, région où elle a aussi appris ; en Espagne et aux Canaries, la 1.4.0 les lisait déjà presque aussi bien. Donnez toujours `--acquired` ([détail](docs/etude.md#un-parc-jamais-vu-de-toutes-tailles--tehachapi)).
- **Les nuages** : une machine sous un nuage épais est signalée « à vérifier », pas absente. Un voile partiel peut encore tromper le programme.
- **L'ombre compte** : sans heure de prise, ou avec un soleil bas, de la neige ou de la forêt, moins de machines sont acceptées, et quelques-unes sont lues à l'envers.
- **La marge d'erreur annoncée à 90 % est juste, un peu large, et vérifiée surtout sur photos aériennes.** Refaite en décembre 2026 : 9,5 à 11,4°. Contre le laser, elle contient l'azimut dans 95 à 96 % des cas en Estonie, 93 à 94 % au cinquième essai, fait surtout en Espagne. En Flandre, au Luxembourg et au Japon réunis, 22 lectures sur 28 seulement (79 %) : trop peu pour conclure. Sur des photos satellite du monde, 92 % (85 à 96) une fois retiré le bruit de l'annotation à l'œil, 87 % sans le retirer ([détail](docs/protocole_marges.md)). Sur un autre capteur, contrôlez-la.
- **`eolien find`** retrouve 89 % des machines que `run` lit avec leur position, mais au moins 4 % de celles qu'il annonce n'existent pas (26 sur 712 ; celles proches d'une position connue n'ont pas été regardées une à une), presque toujours dans des parcs serrés d'Inde ([détail](docs/protocole_corrections.md)).
- **Une seule image ne révèle pas un défaut d'alignement** : il en faut 10 à 20. Un défaut de 10 à 15° ressort alors le plus souvent ; un défaut de 5° reste le plus souvent caché, faute de dates, et parce qu'en Amérique du Sud une machine sans défaut s'écarte déjà d'environ 4° de son parc ([détail](docs/solutions.md)). Une alerte est une machine à regarder, pas un défaut : les deux contrôles indépendants, en France et aux États-Unis, sont manqués. Sur environ 37 000 machines, dont 23 000 vues à assez de dates, une machine de travers est confirmée par d'autres images, [au Chili](docs/chili.md), et deux restent suspectes, en Wallonie et en Allemagne. Une autre, au Brésil, [ne l'est pas](docs/protocole_solutions.md#essais-23-et-24-résultat--léolienne-du-brésil-nest-pas-confirmée). Aucune n'a été contrôlée au sol, donc aucune cause n'est connue.

## Aller plus loin

| | |
|---|---|
| [**Un exemple complet**](docs/exemple.md) | d'une image satellite à une machine à inspecter, commande par commande |
| [**L'éolienne du Chili**](docs/chili.md) | une machine de travers trouvée depuis l'espace : les preuves, les réserves, les leçons |
| [Mode d'emploi](docs/exploitation.md) | toutes les options, les champs de sortie, les bonnes pratiques |
| [Étude](docs/etude.md) | approches comparées (dont JEPA), résultats détaillés, coûts |
| [Refaire les mesures](docs/reproduire.md) | données, apprentissage et essais, commande par commande |
| [Données](docs/donnees.md) | où trouver des images, des positions et de vraies orientations, gratuitement, et ce qui manque |
| [Ce qui bloque](docs/blocages.md) | ce que l'outil ne sait pas encore faire, et pourquoi |
| [Solutions](docs/solutions.md) | trouver une machine mal alignée, prouver la précision sur satellite : ce qui marche, ce qui échoue |
| [Essai mondial](docs/protocole_monde.md), [essai France](docs/protocole_vent.md), [gros plan](docs/protocole_gros_plan.md), [images libres](docs/protocole_libre.md), [laser](docs/protocole_laser.md), [marge d'erreur](docs/protocole_marges.md), [solutions](docs/protocole_solutions.md) | règles fixées d'avance et résultats complets |
| [Journal des versions](CHANGELOG.md) | ce qui a changé |

Le code est dans `src/eolien/`, les scripts d'étude dans `scripts/`, les annotations dans `data/`, les mesures dans `results/`.

## Licence

**[MIT](LICENSE)** pour le code, la documentation, les annotations et les réseaux livrés avec le programme. Exceptions :

- **`models/monde/`** : des réseaux en option (`--models models/monde`), qui acceptent 77 % des machines dans l'essai mondial. Ils ont en partie appris sur des images réservées à un usage non commercial ([fMoW](https://github.com/fMoW/dataset)) : réservez-les à cet usage.
- **Les données de tiers** reprises dans `data/` et `results/` gardent la licence de leur source.

| Source | Usage | Licence |
|---|---|---|
| [LINZ](https://www.linz.govt.nz/), photos aériennes | apprentissage, illustration | CC-BY-4.0 |
| [Satellogic EarthView](https://registry.opendata.aws/satellogic-earthview/), © Satellogic, images satellite | apprentissage, essais, illustration | CC-BY-4.0 |
| [SpaceEye-T](https://registry.opendata.aws/st-open-data), images satellite | contrôle | CC-BY-4.0 |
| **IGN – ORTHO-SAT Pléiades et SPOT**, [Géoplateforme](https://cartes.gouv.fr/) | apprentissage, essais | Licence Ouverte |
| **IGN – BD ORTHO et LiDAR HD**, photos aériennes et laser, Géoplateforme | essai de la France, illustration | Licence Ouverte |
| [Photos aériennes et altitudes de Wallonie](https://geoservices.wallonie.be/), Service public de Wallonie | essai des défauts d'alignement | CC-BY-4.0 |
| [Photos aériennes du Mecklembourg-Poméranie](https://www.geodaten-mv.de/), © GeoBasis-DE/M-V | essai des défauts d'alignement | libre, source à citer |
| [ARIA](https://www.aria.developpement-durable.gouv.fr/), base publique des accidents industriels | dates et communes de 32 accidents | voir la source |
| [Functional Map of the World](https://github.com/fMoW/dataset), images Maxar | essai mondial, réglage des marges d'erreur, réseaux de `models/monde/` | images : usage non commercial |
| [Maxar Open Data](https://www.maxar.com/open-data) | essais, réglage des marges d'erreur | CC-BY-NC-4.0 |
| [CBERS-4A](https://registry.opendata.aws/cbers/), © INPE, images satellite à 2 m | essai des défauts d'alignement | CC BY-SA 3.0 |
| [CBERS-4A, catalogue de l'INPE](https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L4-DN-1), images de 2020 à 2025 | l'éolienne du Chili, illustration | CC BY 4.0 |
| [Beeldmateriaal Nederland](https://data.overheid.nl/en/dataset/84304-luchtfoto-beeldmateriaal-2024-25cm-rgb-open-data), par PDOK, photos aériennes annuelles (Pays-Bas) | essai des défauts d'alignement, illustration | CC-BY-4.0 |
| [Orthofotomozaïek](https://www.vlaanderen.be/datavindplaats/catalogus/orthofotomozaiek-middenschalig-winteropnamen), Digitaal Vlaanderen, photos aériennes annuelles (Flandre) | essai des défauts d'alignement | données ouvertes de Flandre, source à citer |
| AHN4, laser aérien (Pays-Bas, 2020-2022), par le [miroir de Flai](https://github.com/flai-ai/open-lidar-data) | contrôle | sans restriction |
| [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/) GLO-30, © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH 2014-2018, fourni par l'Union européenne et l'ESA | relief autour des parcs | libre, source à citer |
| [VENµS](https://registry.opendata.aws/venus-l2a-cogs/), © CNES et ISA, et [Sentinel-2](https://registry.opendata.aws/sentinel-2-l2a-cogs/), Copernicus | étude, illustration | CC BY-NC 4.0 ; libre, source à citer |
| [Global Renewables Watch](https://github.com/microsoft/global-renewables-watch) | positions, pour la liste des vues satellite | MIT |
| Overture Maps, © contributeurs OpenStreetMap | positions des éoliennes | ODbL |
| [Marktstammdatenregister](https://www.marktstammdatenregister.de/), © Bundesnetzagentur, par les copies d'[open-MaStR](https://zenodo.org/records/14843222) et de [goal100](https://zenodo.org/records/18697247) | étude des longs arrêts (Allemagne) | Datenlizenz Deutschland, Namensnennung 2.0 ; CC BY 4.0 pour la seconde |
| [Environment Agency](https://environment.data.gov.uk/survey), photos et laser aériens | contrôle | Open Government Licence v3 |
| [Maa- ja Ruumiamet](https://geoportaal.maaruum.ee/), photos aériennes et laser (Estonie, 2026) | contrôle | données ouvertes, source à citer |
| [PNOA-LiDAR](https://pnoa.ign.es/), © IGN-CNIG, laser et photos aériennes (Espagne, 2023-2024), par le [miroir de Flai](https://github.com/flai-ai/open-lidar-data) | contrôle | CC-BY-4.0 |
| [DHMV II](https://www.vlaanderen.be/DataCatalogRecord/242ddabc-3cbc-44f0-9623-bee874b29549), Digitaal Vlaanderen (Flandre), et LiDAR 2019 (Luxembourg), même miroir | contrôle | données ouvertes de Flandre, source à citer ; CC0 |
| [Virtual Shizuoka](https://registry.opendata.aws/virtual_shizuoka/), laser et photos aériennes (Japon) | contrôle | CC-BY-4.0 |
| [USGS 3DEP](https://www.usgs.gov/3d-elevation-program), relevés laser, et [NAIP](https://naip-usdaonline.hub.arcgis.com/), photos aériennes (États-Unis) | contrôle ; NAIP aussi pour l'apprentissage | domaine public |
| [SMARTEOLE](https://zenodo.org/records/7342466), La Haute Borne (Engie) | mesures de nacelles | Licence Ouverte pour SMARTEOLE ; voir la source pour l'autre |
| [Skråfoto](https://dataforsyningen.dk/), Klimadatastyrelsen, photos aériennes, et [registre des éoliennes](https://ens.dk/analyser-og-statistik/data-oversigt-over-energisektoren), Energistyrelsen (Danemark) | essai des machines à l'arrêt et démontées, illustration | données ouvertes, source à citer |
| [Kelmarsh](https://zenodo.org/records/16807551) et [Penmanshiel](https://zenodo.org/records/16807304), capteurs | défaut de Penmanshiel, parc témoin | CC BY 4.0 |
| [Production des éoliennes de Taipower](https://data.gov.tw/dataset/29961) et photos aériennes du [NLSC](https://maps.nlsc.gov.tw/) (Taïwan) | essai des défauts d'alignement | Open Government Data License 1.0 pour la production ; photos consultées, non redistribuées |
| [Géorisques](https://www.georisques.gouv.fr/), arrêtés et inspections des parcs français | dates et machines accidentées | voir la source |
| [Registre du réseau électrique](https://api-infotecnica.coordinador.cl/v1/unidades-generadoras/1969/documentos/) et [registre environnemental](https://snifa.sma.gob.cl/UnidadFiscalizable/Ficha/11655) du Chili | nom et position officielle de la machine SGE-39 | voir la source, non redistribués |
| Google Earth | directions lues à l'œil sur quelques machines suspectes | images consultées, non redistribuées |
| ERA5 (Copernicus/ECMWF) | vent | licence Copernicus |
| [MERRA-2, par NASA POWER](https://power.larc.nasa.gov/) | second avis sur le vent | données ouvertes, source à citer |

Photos redistribuées ici : l'illustration du haut et celles de [l'exemple](docs/exemple.md), en CC-BY-4.0, celles des [machines disparues ou en panne](docs/solutions.md#les-autres-défauts--pales-arrachées-machines-disparues) de France, IGN, Licence Ouverte, celles des machines danoises à l'arrêt, Klimadatastyrelsen, Skråfoto, celles d'un [parc des Pays-Bas](docs/protocole_solutions.md), Beeldmateriaal Nederland, CC BY 4.0, trois machines vues par [Sentinel-2](docs/protocole_solutions.md#essai-43-résultat--manqué-de-peu-mais-leffet-est-là), données Copernicus modifiées, et l'[image superposée du Chili](docs/chili.md), CBERS-4A, INPE, CC BY 4.0, modifiée. Aucune autre.

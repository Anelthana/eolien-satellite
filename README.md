# Eolien

**Trouver vers où sont tournées les éoliennes, à partir d'images satellite.** Pour des milliers de machines à la fois, sur un ordinateur ordinaire, sans GPU.

[![Tests](https://github.com/Anelthana/eolien/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Anelthana/eolien/actions/workflows/tests.yml)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

![Huit éoliennes vues du ciel, avec une flèche dans la direction lue par le programme](docs/exemples.jpg)

*Direction lue par la version 1.3.0, en degrés depuis le nord, sur des exemples choisis. Photos aériennes : [LINZ](https://www.linz.govt.nz/), CC-BY-4.0, recadrées et annotées.*

Chaque éolienne est lue deux fois, **sur elle-même et dans son ombre**. Si les deux lectures se contredisent et qu'aucune ne l'emporte nettement, la machine est signalée « à vérifier ».

## Résultats

| Essai | Version 1.3.0 |
|---|---|
| **40 pays**, 2 664 photos de 1 235 machines (79 % en Inde et en Chine), images de 0,3 à 0,6 m | 68 % lues et acceptées ; **aucune erreur franche** sur 256 lectures vérifiées (taux réel : moins de 1,3 %) |
| | **96 %** des lectures vérifiées à moins de 10° de la référence ; écart médian de 3,5° |
| **France**, machines en marche, images de 1,5 m | **aucune erreur franche trouvée** parmi 892 lectures acceptées, sur 508 machines et 35 images (taux réel : moins de 0,7 %) |
| **Capteurs des machines**, 15 lectures dans deux parcs français | écart médian de 1,7° et de 3,6° |
| **99 images Maxar** prises après des catastrophes | 92 % des lectures à moins de 10° |
| **Vitesse** | environ 19 éoliennes par seconde sur 4 cœurs |

Erreur franche : plus de 30° d'écart, ou pas d'éolienne à cet endroit. Les taux réels sont des maximums, à 95 % de confiance. En France, la plupart des lectures ont été contrôlées par le vent : seules celles qui s'en écartaient, et un échantillon des autres, ont été regardées à l'œil (45 sur 892). Aucune de ces images n'a servi à l'apprentissage. Les règles des deux grands essais ont été écrites avant de les lire, et leurs taux se recalculent depuis les fichiers de ce dépôt.

## Démarrer

```bash
git clone https://github.com/Anelthana/eolien.git && cd eolien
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
| `eolien find` | chercher les éoliennes sans liste de positions (à l'essai) |

Avec Docker : `docker build -t eolien . && docker run --rm -v "$PWD:/data" eolien run /data/scene.tif --positions /data/parc.csv --out /data/resultats`

## Comment ça marche

1. L'inclinaison des mâts est mesurée sur l'image, pour savoir où chercher les machines.
2. Deux petits réseaux trouvent l'éolienne, puis lisent sa direction.
3. Deux autres font de même sur l'ombre, redressée comme si l'on regardait depuis le soleil.
4. Les deux lectures sont réunies. Le reste du parc et le vent ne servent qu'à départager l'avant de l'arrière.

Les réseaux ont appris sur des scènes simulées en 3D, puis sur de vraies machines étiquetées sans intervention humaine.

## Limites

- **Précision mesurée sur photos aériennes, peu sur satellite.** En Estonie, contre un laser pris à quelques minutes de la photo : 192 lectures acceptées, écart médian de 2,1°, 3 désaccords de plus de 30° dont 2 vraies inversions ; aucune inversion sur 185 avec l'heure et l'ombre ([détail](docs/etude.md#la-précision-en-degrés-enfin--lestonie)). Sur de vraies images satellite, il n'y a que 15 lectures comparées à des capteurs, dans deux parcs. Les autres références ont été annotées par une IA (Claude), sans voir les résultats, et non par un expert. À compléter avant tout usage contractuel.
- **Une partie des machines reste à vérifier à la main**, surtout les petites à mât en treillis et les images floues : 48 % sont acceptées en Inde, 81 % ailleurs. L'option `--close-up 1.7` en repêche une partie ([mode d'emploi](docs/exploitation.md)).
- **Les petites éoliennes (pales de moins de 16 m) demandent l'heure de la photo.** Sans elle, l'outil peut accepter une lecture à l'envers : 19 désaccords de sens pour 319 lectures dans un grand parc californien, contre 7 pour 303 avec l'heure, qui lui permet de contrôler l'ombre. Donnez toujours `--acquired` ([détail](docs/etude.md#un-parc-jamais-vu-de-toutes-tailles--tehachapi)).
- **Les nuages** : une machine sous un nuage épais est signalée « à vérifier », pas absente. Un voile partiel peut encore tromper le programme.
- **L'ombre compte** : sans heure de prise, ou avec un soleil bas, de la neige ou de la forêt, moins de machines sont acceptées.
- **La marge d'erreur annoncée à 90 %** a été élargie en 1.4.0. Elle contient l'azimut dans 94 % des cas de l'essai mondial, et 89 % sur des prises Maxar laissées de côté pendant le réglage (82 % avant). Sur un autre capteur, contrôlez-la.
- **`eolien find`** ne retrouve que 77 % des machines.
- **Une seule image ne révèle pas un défaut d'alignement** : il en faut une vingtaine pour voir 5° d'écart sur une machine.

## Aller plus loin

| | |
|---|---|
| [Mode d'emploi](docs/exploitation.md) | toutes les options, les champs de sortie, les bonnes pratiques |
| [Étude](docs/etude.md) | approches comparées (dont JEPA), résultats détaillés, coûts |
| [Refaire les mesures](docs/reproduire.md) | données, apprentissage et essais, commande par commande |
| [Essai mondial](docs/protocole_monde.md), [essai France](docs/protocole_vent.md), [gros plan](docs/protocole_gros_plan.md) | règles fixées d'avance et résultats complets |
| [Journal des versions](CHANGELOG.md) | ce qui a changé |

Le code est dans `src/eolien/`, les scripts d'étude dans `scripts/`, les annotations dans `data/`, les mesures dans `results/`.

## Licence

**[MIT](LICENSE)** pour le code, la documentation, les annotations et les réseaux livrés avec le programme. Exceptions :

- **`models/monde/`** : des réseaux en option (`--models models/monde`), qui acceptent 77 % des machines dans l'essai mondial. Ils ont en partie appris sur des images réservées à un usage non commercial ([fMoW](https://github.com/fMoW/dataset)) : réservez-les à cet usage.
- **Les données de tiers** reprises dans `data/` et `results/` gardent la licence de leur source.

| Source | Usage | Licence |
|---|---|---|
| [LINZ](https://www.linz.govt.nz/), photos aériennes | apprentissage, illustration | CC-BY-4.0 |
| **IGN – ORTHO-SAT Pléiades et SPOT**, [Géoplateforme](https://cartes.gouv.fr/) | apprentissage, essais | Licence Ouverte |
| [Functional Map of the World](https://github.com/fMoW/dataset), images Maxar | essai mondial, réseaux de `models/monde/` | images : usage non commercial |
| [Maxar Open Data](https://www.maxar.com/open-data) | essais, réglage des marges d'erreur | CC-BY-NC-4.0 |
| Overture Maps, © contributeurs OpenStreetMap | positions des éoliennes | ODbL |
| [Environment Agency](https://environment.data.gov.uk/survey), photos et laser aériens | contrôle | Open Government Licence v3 |
| [Maa- ja Ruumiamet](https://geoportaal.maaruum.ee/), photos aériennes et laser (Estonie, 2026) | contrôle | données ouvertes, source à citer |
| [USGS 3DEP](https://www.usgs.gov/3d-elevation-program), relevés laser, et [NAIP](https://naip-usdaonline.hub.arcgis.com/), photos aériennes (États-Unis) | contrôle | domaine public |
| [SMARTEOLE](https://zenodo.org/records/7342466), La Haute Borne (Engie) | mesures de nacelles | Licence Ouverte pour SMARTEOLE ; voir la source pour l'autre |
| ERA5 (Copernicus/ECMWF) | vent | licence Copernicus |

Hors de l'illustration ci-dessus, aucune photo n'est redistribuée ici.

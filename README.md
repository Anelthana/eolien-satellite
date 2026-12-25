# Eolien

Estimer l'**orientation du rotor des éoliennes** (azimut, 0-360°, nord vrai) à partir d'images satellite, à l'échelle de milliers de machines, sans GPU. Chaque machine est lue deux fois : **sur elle-même et dans son ombre**.

## Quelle version utiliser

Cette branche contient la **1.3.0rc2, candidate**. La version **livrée reste la 1.2.0**, au commit `ab8704e`, tant que le responsable du projet n'a pas tranché.

| | 1.2.0 | 1.3.0rc2 |
|---|---|---|
| **Erreurs franches parmi les lectures acceptées** | | |
| monde entier, 41 pays, 0,3-0,6 m | 4,0 % (2,0 à 7,4) | **0 %** (moins de 1,1) |
| France, machines en marche, 1,5 m | 1,6 % (0,9 à 2,6) | **0,1 %** (0,02 à 0,6) |
| **Machines lues et acceptées**, monde entier | 61 % | **77 %** |
| **Précision** | | |
| photos neuves où elles diffèrent de 8 à 30° : la plus proche de l'annotation | 7 fois sur 57 | **50 fois sur 57** |
| 99 images Maxar : lectures à moins de 10° | **95** | 89 |
| capteurs de nacelle, La Haute Borne : écart médian, 8 lectures | 2,7° | **1,9°** |
| capteurs de nacelle, SMARTEOLE : écart médian, 7 lectures | **1,8°** | 3,7° |
| **Angle de visée du satellite** | à fournir | inutile, mesuré sur l'image |

Erreur franche : plus de 30° d'écart, ou pas de machine à cet endroit. Entre parenthèses, l'intervalle à 95 %. Aucune image de ce tableau n'a servi à l'apprentissage.

- **Pourquoi la candidate n'est pas livrée.** Huit critères étaient écrits avant de lire les tests. Elle en manque deux : les lignes Maxar et SMARTEOLE. Un contrôle fait ensuite sur des photos neuves (les 57 du tableau) montre qu'elle est pourtant la plus précise des deux.
- **Un point de droit à régler.** Ses réseaux ont aussi appris sur l'archive [fMoW](https://github.com/fMoW/dataset), dont les images ne peuvent être copiées que pour un usage non commercial. La [licence](https://github.com/fMoW/dataset/blob/master/LICENSE) précise que les algorithmes appris dessus ne sont pas des « matériaux dérivés ». Faites confirmer ce point par un juriste avant un usage commercial. La 1.2.0 n'a rien appris de cette archive.

Règles et résultats complets : [docs/protocole_monde.md](docs/protocole_monde.md) et [docs/protocole_vent.md](docs/protocole_vent.md).

## À savoir avant de s'en servir

- **Une erreur franche acceptée reste possible**, dans les deux versions. Le « 1 cas sur 499 » annoncé avec la 1.2.0 était trop flatteur : il ne comptait que les images lisibles à l'œil.
- **Les azimuts de référence ont été annotés par Claude, à l'aveugle**, pas par un expert. Les capteurs de nacelle ne couvrent que deux parcs français et 15 lectures : il faut étendre ce contrôle avant tout usage contractuel.
- **L'intervalle à 90 % est un peu étroit** dans la candidate : il contient l'azimut annoté dans 87 % des cas sur l'examen mondial, 80 % sur les 99 images Maxar, erreur d'annotation comprise.
- **L'azimut du rotor n'est pas le désalignement au vent.** Une seule image ne suffit pas pour dire qu'une machine est mal réglée : voir `eolien offsets`.

Détails, échecs et comparaison des approches (dont JEPA) : [docs/etude.md](docs/etude.md).

## Utiliser

```bash
pip install .                                   # dépendances légères, sans PyTorch
eolien selftest                                 # contrôle l'installation, sans réseau
eolien run scene.tif --positions parc.csv --acquired 2024-03-07T17:32:00Z --out resultats/
eolien sheet resultats/scene.report.json        # planche des machines à vérifier à l'œil
eolien offsets resultats/2024-*.csv --out ecarts.csv    # défauts d'alignement, sur plusieurs dates
eolien find scene.tif --out positions.csv       # à l'essai : chercher les machines sans liste
eolien chip --gsd 0.5 vignette.png              # vignette nord en haut, centrée sur une machine
```

En conteneur : `docker build -t eolien . && docker run --rm -v "$PWD:/data" eolien run /data/scene.tif --positions /data/parc.csv --out /data/resultats`

- **Entrée** : GeoTIFF orthorectifié, 8 ou 16 bits, toute projection, et positions des éoliennes. Pas de 0,8 m ou mieux conseillé, 1,5 m possible.
- **Donnez toujours l'heure de prise** (`--acquired`, en UTC). Elle donne la position du soleil, donc l'ombre. Elle est lue toute seule si les métadonnées du fournisseur (Airbus, Maxar, Planet, STAC) sont à côté de l'image.
- **Sortie** : GeoJSON, CSV et rapport ; azimut, intervalle à 90 %, probabilité du bon sens, statut, écart au parc.
- **`eolien find` est à l'essai** : la commande retrouve 78 % des machines que `run` lit avec leur position (90 % attendus), avec une fausse machine sur 30 km².

Le mode d'emploi complet : **[docs/exploitation.md](docs/exploitation.md)**.

## Fonctionnement

1. L'inclinaison commune des mâts est mesurée sur l'image : la chaîne sait où chercher les moyeux.
2. Un premier réseau (0,9 M de paramètres) trouve le moyeu, ou répond qu'il n'y a pas d'éolienne. Un second (2,2 M) lit l'azimut dans une vue à 0,4 m centrée sur lui.
3. Deux autres réseaux, de même taille, font le même travail sur l'ombre, redressée comme si l'on regardait depuis le soleil.
4. Les deux lectures sont réunies, chacune selon sa netteté. Si elles se contredisent et qu'aucune ne l'emporte nettement, la machine part en vérification.
5. Le parc et le vent départagent l'avant de l'arrière si l'image hésite. **Ils ne modifient jamais l'angle.**

Les réseaux apprennent d'abord sur des scènes simulées en 3D, dont on connaît l'azimut exact, puis sur des machines réelles vues par satellite, en France et dans une cinquantaine de pays. Ces dernières sont **étiquetées sans annotation** : la machine et son ombre, ou le parc et le vent, doivent concorder.

## Reproduire

Toutes les données sont ouvertes, sans compte ni clé, et aucun GPU n'est nécessaire. Les commandes, dans l'ordre : **[docs/reproduire.md](docs/reproduire.md)**.

## Organisation

| Chemin | Contenu |
|---|---|
| `src/eolien/pipeline.py`, `cli.py`, `monitor.py` | chaîne de production, ligne de commande, surveillance |
| `src/eolien/engine.py`, `fusion.py` | inférence ONNX ; réunion des lectures, parc, vent et intervalles |
| `src/eolien/lean.py`, `shadow.py`, `sun.py` | inclinaison des mâts, vue depuis le soleil, position du soleil |
| `src/eolien/metadata.py`, `selftest.py` | métadonnées des fournisseurs ; contrôle d'installation |
| `src/eolien/sheet.py`, `offsets.py`, `search.py` | planches à vérifier, défauts d'alignement, recherche sans positions |
| `src/eolien/weights/` | réseaux (25 Mo) et calibration |
| `src/eolien/satsim.py`, `simulator.py` | simulateur d'images satellite d'éoliennes et d'ombres |
| `requirements.lock`, `CHANGELOG.md` | versions figées ; journal des versions |
| `scripts/` | données, entraînement, comparaisons, évaluations (numérotés dans l'ordre) |
| `data/monde_*.csv`, `data/vent_jugements.csv` | annotations à l'aveugle de l'examen mondial, des duels et du banc français |
| `data/spot_dates.csv` | heure de prise et vent des vues SPOT utilisées |
| `data/real_labels_*.csv`, `data/ign_*.csv` | azimuts annotés, éoliennes et parcs français |
| `models/*.pt` | poids PyTorch de la 1.2.0, pour poursuivre l'apprentissage |
| `results/` | métriques brutes citées |

## Sources et licences

| Usage | Source | Licence |
|---|---|---|
| apprentissage | photos aériennes [LINZ](https://www.linz.govt.nz/) | CC-BY-4.0 |
| apprentissage et test | **IGN – ORTHO-SAT Pléiades et SPOT**, [Géoplateforme](https://cartes.gouv.fr/) | Licence Ouverte |
| apprentissage de la candidate, examen mondial | [Functional Map of the World](https://github.com/fMoW/dataset) (images Maxar) | images : usage non commercial ; voir plus haut |
| test seulement, jamais l'apprentissage | [Maxar Open Data](https://www.maxar.com/open-data) | **CC-BY-NC-4.0** |
| positions | Overture Maps / © contributeurs OpenStreetMap | ODbL |
| vent | ERA5 (Copernicus/ECMWF), miroir ARCO | |

Aucune image n'est redistribuée ici.

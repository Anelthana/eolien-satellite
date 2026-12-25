# Eolien

Estimer l'**orientation du rotor des éoliennes** (azimut, 0-360°, nord vrai) à partir d'images satellite, à l'échelle de milliers de machines, sans GPU. Chaque machine est lue deux fois : **sur elle-même et dans son ombre**.

## Quelle version utiliser

La version livrée est la **1.3.0**. La 1.2.0 reste disponible au commit `ab8704e`.

| | 1.2.0 | **1.3.0** | 1.3.0, réseaux « monde » |
|---|---|---|---|
| **Erreurs franches parmi les lectures acceptées** | | | |
| monde entier, 40 pays, 0,3-0,6 m | 4,0 % (2,0 à 7,4) | **0 %** (moins de 1,3) | **0 %** (moins de 1,1) |
| France, machines en marche, 1,5 m | 1,6 % (0,9 à 2,6) | **0 %** (moins de 0,5) | 0,1 % (0,02 à 0,6) |
| **Machines lues et acceptées**, monde entier | 61 % | 68 % | **77 %** |
| **Précision** | | | |
| monde entier : lectures à moins de 10° de l'annotation | 87 % | **96 %** | **95 %** |
| 99 images Maxar : idem | **96 %** | 92 % | 90 % |
| capteurs de nacelle, La Haute Borne : écart médian, 8 lectures | 2,7° | **1,7°** | **1,9°** |
| capteurs de nacelle, SMARTEOLE : écart médian, 7 lectures | **1,9°** | 3,6° | 3,7° |
| **Intervalle annoncé à 90 %** : part qui contient l'azimut annoté | 90 % | 93 % | 87 % |
| **Angle de visée du satellite** | à fournir | facultatif | facultatif |
| **Licence des images d'apprentissage** | ouverte | ouverte | en partie **usage non commercial** |

Erreur franche : plus de 30° d'écart, ou pas de machine à cet endroit. Entre parenthèses, l'intervalle à 95 %. Aucune image de ce tableau n'a servi à l'apprentissage des réseaux.

- **Deux jeux de réseaux, un seul code.** Le paquet contient ceux de la colonne du milieu. Les réseaux « monde » s'emploient avec `--models models/monde` : ils acceptent 9 points de machines en plus, surtout en Inde.
- **Un point de droit avant d'employer les réseaux « monde ».** Ils ont aussi appris sur l'archive [fMoW](https://github.com/fMoW/dataset), dont les images ne peuvent être copiées que pour un usage non commercial. La [licence](https://github.com/fMoW/dataset/blob/master/LICENSE) précise que les algorithmes appris dessus ne sont pas des « matériaux dérivés ». Faites confirmer ce point par un juriste avant un usage commercial.
- **Version adoptée par décision du responsable du projet, malgré trois critères manqués.** Huit étaient écrits avant de lire les tests. Manqués : les images Maxar, SMARTEOLE, et le gain de machines acceptées (6 points au lieu de 10). Les réseaux « monde » manquent les deux premiers. Un contrôle fait ensuite sur des photos neuves, où les versions se contredisent de 8 à 30°, montre pourtant la 1.3.0 plus proche de l'annotation que la 1.2.0 : 47 fois sur 51, et 50 fois sur 57 avec les réseaux « monde ».

Règles et résultats complets : [docs/protocole_monde.md](docs/protocole_monde.md) et [docs/protocole_vent.md](docs/protocole_vent.md). Les taux se recalculent depuis les lectures publiées, sans image.

## À savoir avant de s'en servir

- **Une erreur franche acceptée reste possible**, dans toutes les versions. Le « 1 cas sur 499 » annoncé avec la 1.2.0 était trop flatteur : il ne comptait que les images lisibles à l'œil.
- **Les azimuts de référence ont été annotés par Claude, à l'aveugle**, pas par un expert. Les capteurs de nacelle ne couvrent que deux parcs français et 15 lectures : il faut étendre ce contrôle avant tout usage contractuel.
- **L'intervalle à 90 % ne tient pas partout** : sur les 99 images Maxar, il ne contient l'azimut annoté que dans 80 % des cas, erreur d'annotation comprise.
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
- **`eolien find` est à l'essai** : la commande retrouve 77 % des machines que `run` lit avec leur position (90 % attendus), avec une fausse machine sur 30 km².

Le mode d'emploi complet : **[docs/exploitation.md](docs/exploitation.md)**.

## Fonctionnement

1. L'inclinaison commune des mâts est mesurée sur l'image : la chaîne sait où chercher les moyeux.
2. Un premier réseau (0,9 M de paramètres) trouve le moyeu, ou répond qu'il n'y a pas d'éolienne. Un second (2,2 M) lit l'azimut dans une vue à 0,4 m centrée sur lui.
3. Deux autres réseaux, de même taille, font le même travail sur l'ombre, redressée comme si l'on regardait depuis le soleil.
4. Les deux lectures sont réunies, chacune selon sa netteté. Si elles se contredisent et qu'aucune ne l'emporte nettement, la machine part en vérification.
5. Le parc et le vent départagent l'avant de l'arrière si l'image hésite. **Ils ne modifient jamais l'angle.**

Les réseaux apprennent d'abord sur des scènes simulées en 3D, dont on connaît l'azimut exact, puis sur des machines réelles vues par satellite : en France pour ceux du paquet, dans une cinquantaine d'autres pays aussi pour les réseaux « monde ». Ces dernières sont **étiquetées sans annotation** : la machine et son ombre, ou le parc et le vent, doivent concorder.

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
| `src/eolien/weights/` | réseaux du paquet (25 Mo) et calibration |
| `models/monde/` | réseaux « monde » et leur calibration, pour `--models` |
| `src/eolien/satsim.py`, `simulator.py` | simulateur d'images satellite d'éoliennes et d'ombres |
| `requirements.lock`, `CHANGELOG.md` | versions figées ; journal des versions |
| `scripts/` | données, entraînement, comparaisons, évaluations (numérotés dans l'ordre) |
| `data/monde_*.csv`, `data/vent_jugements.csv` | annotations à l'aveugle de l'examen mondial, des duels et du banc français |
| `data/spot_dates.csv` | heure de prise et vent des vues SPOT utilisées |
| `data/real_labels_*.csv`, `data/ign_*.csv` | azimuts annotés, éoliennes et parcs français |
| `models/*.pt`, `models/monde/*.pt` | poids PyTorch des deux jeux, pour poursuivre l'apprentissage |
| `results/` | métriques brutes citées ; lectures des trois versions sur les deux bancs d'essai |

## Licence

Projet sous licence **[MIT](LICENSE)** : le code, la documentation, les annotations et les réseaux du paquet. Deux exceptions :

- **les réseaux « monde »** (`models/monde/`), à réserver à un usage non commercial tant qu'un juriste n'a pas confirmé le reste ;
- **les données de tiers** reprises dans `data/` et `results/`, qui gardent la licence de leur source : positions d'éoliennes (OpenStreetMap, ODbL), vent ERA5, mesures de nacelles, références des photos.

Citez les sources ci-dessous si vous redistribuez le projet ou ses réseaux : plusieurs de ces licences l'exigent.

## Sources des données

| Usage | Source | Licence |
|---|---|---|
| apprentissage | photos aériennes [LINZ](https://www.linz.govt.nz/) | CC-BY-4.0 |
| apprentissage et test | **IGN – ORTHO-SAT Pléiades et SPOT**, [Géoplateforme](https://cartes.gouv.fr/) | Licence Ouverte |
| apprentissage des réseaux « monde » seulement ; examen mondial | [Functional Map of the World](https://github.com/fMoW/dataset) (images Maxar) | images : usage non commercial ; voir plus haut |
| test et réglage des intervalles, jamais l'apprentissage | [Maxar Open Data](https://www.maxar.com/open-data) | **CC-BY-NC-4.0** |
| positions | Overture Maps / © contributeurs OpenStreetMap | ODbL |
| vent | ERA5 (Copernicus/ECMWF), miroir ARCO | |

Aucune image n'est redistribuée ici. Les tables de l'examen mondial (`data/monde_*.csv`, `results/monde_lectures.csv`) ne reprennent des photos fMoW que leur nom, leur heure, leur résolution et leur angle de visée.

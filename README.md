# Eolien

Estimer l'**orientation du rotor des éoliennes** (azimut, 0-360°, nord vrai) à partir d'images satellite, à l'échelle de milliers de machines, sans GPU : 26 machines par seconde sur 4 cœurs, chacune lue deux fois, **sur elle-même puis dans son ombre**.

## Résultats sur images satellite réelles

Images Maxar à 0,3-0,7 m, six pays. **Aucune image satellite n'a servi à l'apprentissage.**

| Jeu | Images | Erreur médiane | ≤ 10° | Inversions avant/arrière |
|---|---|---|---|---|
| Test principal, ouvert une seule fois après gel | 54 | **3,5°** | 94 % | 2 % |
| dont lectures acceptées par le modèle (89 %) | 48 | 3,3° | 98 % | 0 % |
| Visée très oblique (27-39°), angle de visée fourni | 45 | **3,5°** | 96 % | 0 % |
| Même jeu, *sans* l'angle de visée | 45 | 7,8° | 58 % | 22 % |

Contrôles indépendants de toute annotation :

- **Capteurs des machines (SCADA)** : sur une image SPOT 7 à 1,5 m du parc SMARTEOLE, 6 lectures sur 7 tombent à moins de 4° de la nacelle mesurée (heure de prise estimée à quelques minutes près) et **une est fausse d'environ 135°**. L'ombre la dénonce, même sans machine voisine, et la chaîne la renvoie en vérification.
- **Ombre au sol**, lue par des réseaux distincts : sur les 99 images de test, lisible une fois sur deux, 2° d'écart médian, aucune erreur au-delà de 20°, aucune fausse ombre sur 446 essais d'emplacements vides.
- **Vent ERA5 à l'heure de la prise** : la direction estimée du parc tombe à 2° du vent par 6,8 m/s, et à 9° par 6,0 m/s.
- **Répétabilité** : la même éolienne vue à 25 s d'intervalle sous deux angles donne 2,4° d'écart médian (13 paires acceptées sur 14).

**Défaut connu : sur un emplacement vide, la version 1.1.0 croit voir une éolienne dans 14 % des cas à 0,5 m et 6 % à 1,5 m** (1 045 lieux tirés au hasard en France). La liste des positions doit donc être fiable.

Un successeur, appris sur 7 300 machines réelles vues par Pléiades et SPOT, corrige l'essentiel de ce défaut (2 % et 1 %) et accepte bien plus de lectures à 1,5 m. Il a échoué à un des critères fixés d'avance, puis réussi un second test plus grand : il est archivé dans `models/candidat/`, **non livré**. Chiffres et règles : [docs/protocole_images_reelles.md](docs/protocole_images_reelles.md).

Les azimuts de référence du tableau ont été annotés à l'aveugle par Claude, pas par un expert. **La validation sur capteurs ne porte que sur une scène de sept machines : il faut l'étendre avant tout usage contractuel.** Détails et échecs dans [docs/etude.md](docs/etude.md).

## Utiliser

```bash
pip install .                                   # dépendances légères, sans PyTorch
eolien run scene.tif --positions parc.csv --off-nadir 24.8 --view-azimuth 238 \
    --acquired 2024-03-07T17:32:00Z --out resultats/
eolien chip --gsd 0.5 vignette.png              # vignette nord en haut, centrée sur une machine
eolien selftest                                 # contrôle l'installation, sans réseau
```

En conteneur : `docker build -t eolien . && docker run --rm -v "$PWD:/data" eolien run /data/scene.tif --positions /data/parc.csv --out /data/resultats`

- **Entrée** : GeoTIFF orthorectifié, 8 ou 16 bits, toute projection, pas ≤ 0,8 m conseillé (1,5 m possible avec plus de rejets), et positions des éoliennes.
- **Sortie** : GeoJSON, CSV et rapport ; azimut, intervalle à 90 %, probabilité du bon sens, statut, écart au parc.
- **Donnez toujours l'angle de visée** (`--off-nadir`, `--view-azimuth`) **et l'heure de prise** (`--acquired`), fournis dans les métadonnées de toute image commerciale. L'heure donne la position du soleil, donc l'ombre.

Le mode d'emploi complet : **[docs/exploitation.md](docs/exploitation.md)**. L'étude des approches (dont JEPA), les coûts et les limites : **[docs/etude.md](docs/etude.md)**.

## Fonctionnement

1. Un premier réseau (0,9 M de paramètres) trouve le moyeu, ou répond qu'il n'y a pas d'éolienne.
2. Un second (2,2 M) lit l'azimut dans une vue à 0,4 m centrée sur le moyeu.
3. Deux autres réseaux, de même taille, lisent l'azimut dans l'ombre au sol. S'ils contredisent la lecture directe, elle part en vérification.
4. Le parc et le vent départagent l'avant de l'arrière si l'image hésite. **Ni eux ni l'ombre ne modifient l'angle.**

Les réseaux apprennent sur 24 000 scènes simulées en 3D, dont on connaît l'azimut exact, puis, pour la lecture directe, sur 91 vraies images aériennes. Pour l'ombre, la machine visible reçoit un azimut sans rapport avec celui de son ombre : le réseau ne peut lire que l'ombre.

## Reproduire

Toutes les données sont ouvertes, sans compte ni clé.

```bash
pip install -e ".[train,vent,dev]"
python scripts/00_index_sources.py                       # positions (Overture/OSM) + index LINZ
C="--turbines data/nz_turbines.csv --collections data/linz_collections.json"
python scripts/01_fetch_chips.py $C --match 'manawatu-whanganui_202[135]-' --out data/chips   # idem pour les autres campagnes
python scripts/01_fetch_chips.py $C --match 'manawatu-whanganui_202[15]-' --background --out data/bg
python scripts/13_make_scenes.py --bg "data/bg/*.png" --n 24000 --seed 1 --out data/syn/sat_train
python scripts/13_make_scenes.py --bg "data/bg/*.png" --n 1200 --seed 1000 --out data/syn/sat_test
T="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test --labels data/real_labels_dev.csv --chips data/chips"
$T --task yaw --epochs 8 --out runs/yaw0
$T --task yaw --epochs 2 --init runs/yaw0.pt --real-steps 600 --lr 5e-4 --out runs/yaw1
$T --task yaw --epochs 2 --init runs/yaw1.pt --real-steps 1000 --lr 8e-4 --seed 1 --out runs/yaw
$T --task hub --epochs 5 --out runs/hub0
$T --task hub --epochs 4 --init runs/hub0.pt --real-steps 1300 --lr 1.2e-3 --seed 1 --out runs/hub
python scripts/24_make_shadow_scenes.py --bg "data/bg/*.png" --n 24000 --seed 7 --out data/syn/sh_train
python scripts/24_make_shadow_scenes.py --bg "data/bg/*.png" --n 1200 --seed 1000 --out data/syn/sh_test
O="python scripts/14_train_two_stage.py --train data/syn/sh_train --test data/syn/sh_test --seed 7 --invert-init --lr 1.5e-3"
$O --task yaw --epochs 7 --init runs/yaw.pt --out runs/shadow_yaw
$O --task hub --epochs 5 --init runs/hub.pt --out runs/shadow_hub
python scripts/15_export_onnx.py --src runs --out src/eolien/weights
pytest
```

Durée : environ 50 min sur 4 cœurs, simulation comprise, sans GPU. La colonne `collection` des fichiers `data/real_labels_{dev,test}.csv` donne les campagnes aériennes à télécharger ; les prises satellite sont listées par `catalog` dans `data/real_labels_{satellite,oblique}.csv`.

## Organisation

| Chemin | Contenu |
|---|---|
| `src/eolien/pipeline.py`, `cli.py`, `monitor.py` | chaîne de production, ligne de commande, surveillance |
| `src/eolien/engine.py`, `fusion.py` | inférence ONNX ; parc, vent et intervalles calibrés |
| `src/eolien/weights/` | modèles livrés (25 Mo) et calibration |
| `src/eolien/sun.py`, `selftest.py` | position du soleil ; contrôle d'installation |
| `src/eolien/satsim.py`, `simulator.py` | simulateur d'images satellite d'éoliennes et d'ombres |
| `requirements.lock`, `CHANGELOG.md` | versions figées ; journal des versions |
| `scripts/` | données, entraînement, comparaisons, évaluations (numérotés dans l'ordre) |
| `data/real_labels_*.csv` | 250 azimuts réels annotés (132 aériens, 118 satellite) |
| `models/*.pt` | poids PyTorch, pour poursuivre l'apprentissage ; `yaw_tiny.pt` est l'ancienne version aérienne |
| `results/` | métriques brutes citées |

## Sources et licences

Images d'apprentissage : [LINZ](https://www.linz.govt.nz/), CC-BY-4.0. Images satellite d'évaluation : [Maxar Open Data](https://www.maxar.com/open-data), **CC-BY-NC-4.0, usage non commercial** : elles servent à mesurer, jamais à entraîner, et ne sont pas redistribuées ici. Positions : Overture Maps / © contributeurs OpenStreetMap, ODbL. Vent : ERA5 (Copernicus/ECMWF), miroir ARCO.

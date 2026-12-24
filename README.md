# Eolien

Estimer l'**orientation du rotor des éoliennes** (azimut, 0-360°, nord vrai) à partir d'images satellite, à l'échelle de milliers de machines, sans GPU : 26 machines par seconde sur 4 cœurs, chacune lue deux fois, **sur elle-même puis dans son ombre**.

## Résultats sur images satellite réelles

Aucune des images de ce tableau n'a servi à l'apprentissage.

| Jeu | Images | Erreur médiane | ≤ 10° | Inversions avant/arrière |
|---|---|---|---|---|
| Maxar 0,3-0,7 m, test principal | 54 | **3,2°** | 98 % | 0 % |
| dont lectures acceptées par le modèle (91 %) | 49 | 3,0° | 98 % | 0 % |
| Maxar, visée très oblique (27-39°), angle de visée fourni | 45 | **2,8°** | 93 % | 2 % |
| Même jeu, *sans* l'angle de visée | 45 | 8,4° | 58 % | **20 %** |
| Pléiades 0,5 m, France | 74 | **2,8°** | 97 % | 0 % |
| SPOT 1,5 m, France, lectures acceptées (59 %) et jugées | 499 | | | 1 cas, seule erreur de plus de 30° |

Contrôles indépendants de toute annotation :

- **Capteurs des machines (SCADA)**, images SPOT à 1,5 m. À La Haute Borne, **8 lectures à l'aveugle : 2,8° d'écart médian avec la nacelle, 5,4° au pire**, après recalage du nord des nacelles par les sillages ; machines à l'arrêt, vent faible. À SMARTEOLE, 7 lectures sur 7 à moins de 9°, 1,9° en médiane (contrôle non aveugle, heure estimée à quelques minutes près). Aucune inversion.
- **Ombre au sol**, lue par des réseaux distincts : sur les 99 images de test, lisible une fois sur deux, 2° d'écart médian, aucune erreur au-delà de 20°, aucune fausse ombre sur 446 essais d'emplacements vides.
- **Vent ERA5 à l'heure de la prise** : la direction estimée du parc tombe à 2° du vent par 6,8 m/s, et à 10° par 6,0 m/s.
- **Répétabilité** : la même éolienne vue à 25 s d'intervalle sous deux angles donne 1,6° d'écart médian (13 paires acceptées sur 14).

À savoir avant de s'en servir :

- **Une erreur franche acceptée reste possible** : une de 65° sur les 99 images Maxar, une inversion sur 499 lectures SPOT jugées. À 1,5 m, 86 autres lectures acceptées étaient trop floues pour être jugées à l'œil.
- **Sur un emplacement vide**, le modèle croit voir une éolienne dans 2 % des cas à 0,5 m et 1 % à 1,5 m (14 % et 6 % en 1.1.0).
- Cette version a manqué un des critères fixés d'avance (1 erreur acceptée sur 113, contre 0 sur 93 pour la 1.1.0), puis réussi un second test plus grand. Elle a été adoptée par décision du responsable du projet : [docs/protocole_images_reelles.md](docs/protocole_images_reelles.md).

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

- **Entrée** : GeoTIFF orthorectifié, 8 ou 16 bits, toute projection, pas ≤ 0,8 m conseillé (1,5 m possible, avec environ 40 % de rejets), et positions des éoliennes.
- **Sortie** : GeoJSON, CSV et rapport ; azimut, intervalle à 90 %, probabilité du bon sens, statut, écart au parc.
- **Donnez toujours l'angle de visée** (`--off-nadir`, `--view-azimuth`) **et l'heure de prise** (`--acquired`), fournis dans les métadonnées de toute image commerciale. L'heure donne la position du soleil, donc l'ombre.

Le mode d'emploi complet : **[docs/exploitation.md](docs/exploitation.md)**. L'étude des approches (dont JEPA), les coûts et les limites : **[docs/etude.md](docs/etude.md)**.

## Fonctionnement

1. Un premier réseau (0,9 M de paramètres) trouve le moyeu, ou répond qu'il n'y a pas d'éolienne.
2. Un second (2,2 M) lit l'azimut dans une vue à 0,4 m centrée sur le moyeu.
3. Deux autres réseaux, de même taille, lisent l'azimut dans l'ombre au sol. S'ils contredisent la lecture directe, elle part en vérification.
4. Le parc et le vent départagent l'avant de l'arrière si l'image hésite. **Ni eux ni l'ombre ne modifient l'angle.**

Les réseaux apprennent sur 24 000 scènes simulées en 3D, dont on connaît l'azimut exact. La lecture directe continue sur 91 images aériennes, puis sur 7 300 machines réelles vues par Pléiades et SPOT, étiquetées sans annotation : la machine et son ombre, ou son parc, doivent concorder. S'y ajoutent 3 800 lieux sans éolienne. Pour l'ombre, la machine visible reçoit un azimut sans rapport avec celui de son ombre : le réseau ne peut lire que l'ombre.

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

# Suite de l'apprentissage sur images satellite réelles (IGN), deux tours ; le second relit tout avec les réseaux du premier
F="python scripts/27_fetch_ign.py --turbines data/ign_turbines.csv --coverage data/ign_parcs.csv"
$F --source PLEIADES --gsd 0.5 --out data/ign_ple ; $F --source SPOT --gsd 1.0 --years 2 --out data/ign_spot
python scripts/31_empty_spots.py --turbines data/ign_turbines.csv --coverage data/ign_parcs.csv --source SPOT --out vides_spot.csv
python scripts/28_label_ign.py lire --chips data/ign_ple --out brut_ple.csv    # idem pour ign_spot
python scripts/28_label_ign.py etiqueter --brut brut_ple.csv brut_spot.csv --out l1
python scripts/29_pack_real.py --labels l1_PLEIADES.csv l1_SPOT.csv --chips data/ign_ple data/ign_spot --out data/pack1
P="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test"
R1="$P --pack data/pack1_PLEIADES data/pack1_SPOT --real-frac 0.5 --lr 5e-4"
$R1 --task yaw --init runs/yaw.pt --real-steps 3000 --seed 11 --out runs/r1_yaw
$R1 --task hub --init runs/hub.pt --real-steps 2400 --seed 12 --out runs/r1_hub
# data/pack2 : mêmes étapes, avec « lire --models <réseaux du tour 1> » et « --vides » (lieux vides, téléchargés puis relus)
R2="$P --pack data/pack2_PLEIADES data/pack2_SPOT --real-frac 0.55 --aerial-frac 0.1 --labels data/real_labels_dev.csv --chips data/chips"
$R2 --task yaw --init runs/r1_yaw.pt --lr 6e-4 --real-steps 4000 --seed 21 --out runs/r2_yaw    # à renommer yaw.pt
$R2 --task hub --init runs/r1_hub.pt --lr 8e-4 --real-steps 3600 --seed 22 --out runs/r2_hub    # à renommer hub.pt
python scripts/15_export_onnx.py --src runs --out src/eolien/weights
pytest
```

Durée : environ 50 min sur 4 cœurs pour la simulation et le premier apprentissage, sans GPU, puis environ une heure et demie pour les images réelles, téléchargement compris. La colonne `collection` des fichiers `data/real_labels_{dev,test}.csv` donne les campagnes aériennes à télécharger ; les prises satellite sont listées par `catalog` dans `data/real_labels_{satellite,oblique}.csv`.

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
| `data/ign_*.csv` | éoliennes et parcs français, images IGN disponibles ; 320 azimuts annotés pour les deux tests |
| `models/*.pt` | poids PyTorch, pour poursuivre l'apprentissage ; `yaw_tiny.pt` est l'ancienne version aérienne |
| `results/` | métriques brutes citées |

## Sources et licences

Images d'apprentissage : [LINZ](https://www.linz.govt.nz/), CC-BY-4.0 ; **IGN – ORTHO-SAT Pléiades et SPOT**, [Géoplateforme](https://cartes.gouv.fr/), Licence Ouverte. Images satellite d'évaluation : [Maxar Open Data](https://www.maxar.com/open-data), **CC-BY-NC-4.0, usage non commercial** : elles servent à mesurer, jamais à entraîner, et ne sont pas redistribuées ici. Positions : Overture Maps / © contributeurs OpenStreetMap, ODbL. Vent : ERA5 (Copernicus/ECMWF), miroir ARCO.

# Eolien

Estimer l'**orientation du rotor des éoliennes** (azimut, 0-360°) à partir d'images satellite ou aériennes.

Sur 41 images réelles jamais consultées pendant le développement, le modèle livré (2,2 M de paramètres, sans GPU) obtient :

| | Médiane | MAE | ≤ 10° | Inversions avant/arrière |
|---|---|---|---|---|
| Toutes les images | **2,3°** | 12,6° | 85 % | 5 % |
| Confiance ≥ 0,6 (90 % des images) | **1,8°** | 3,3° | 95 % | 0 % |

L'erreur médiane est du même ordre que celle de l'annotation (1,8° de médiane entre deux passes). 41 images, c'est peu : l'intervalle à 95 % sur la médiane globale va de 1,5° à 4,1°.

![Prédictions sur le jeu de test : vert = annotation, rouge = modèle](docs/predictions_test.jpg)

L'étude des approches, leurs coûts et les limites : **[docs/etude.md](docs/etude.md)**.

## Utiliser

```bash
pip install -e ".[train,dev]"
python scripts/predict.py --gsd 0.5 ma_vignette.png
# ma_vignette.png   azimut 6.2°   confiance 0.98
```

Vignette nord en haut, centrée sur l'éolienne (pied du mât, ± 10 m), d'au moins 102 m de côté, pas de pixel ≤ 1,5 m.
L'azimut est la direction vers laquelle le rotor fait face, donc celle *d'où vient* le vent (convention météo).

## Reproduire

Toutes les données sont ouvertes, sans compte ni clé.

```bash
export PYTHONPATH=src
python scripts/00_index_sources.py                       # positions (Overture/OSM) + index LINZ
C="--turbines data/nz_turbines.csv --collections data/linz_collections.json"
python scripts/01_fetch_chips.py $C --match 'manawatu-whanganui_202[135]-' --out data/chips   # idem pour les autres campagnes
python scripts/01_fetch_chips.py $C --match 'manawatu-whanganui_202[15]-' --background --out data/bg
python scripts/02_make_synthetic.py --bg "data/bg/*.png" --n 24000 --seed 2 --gsd 0.8 --px 128 --out data/syn/train
python scripts/02_make_synthetic.py --bg "data/bg/*.png" --n 1600 --seed 1002 --gsd 0.8 --px 128 --out data/syn/test
python scripts/04_train.py --train data/syn/train --test data/syn/test --labels data/real_labels_dev.csv \
    --chips data/chips --gsd-aug 4 --out runs/base
python scripts/10_finetune_real.py --init runs/base.pt --train data/syn/train --labels data/real_labels_dev.csv \
    --chips data/chips --out runs/final
python scripts/09_final_test.py --labels data/real_labels_test.csv --chips data/chips --weights final=runs/final.pt --out runs/test
pytest
```

La colonne `collection` des fichiers `data/real_labels_*.csv` donne les campagnes à télécharger.

## Organisation

| Chemin | Contenu |
|---|---|
| `src/eolien/simulator.py` | rendu géométrique d'éoliennes (rotor, nacelle, mât, ombre) à azimut connu |
| `src/eolien/model.py`, `infer.py` | réseau, tête angulaire, inférence avec moyenne sur 8 symétries |
| `src/eolien/geometric.py` | référence sans apprentissage |
| `src/eolien/linz.py`, `era5.py` | accès aux orthophotos et au vent |
| `scripts/07_probe_frozen.py` | comparaison d'encodeurs gelés (I-JEPA, DINOv2/v3...) |
| `data/real_labels_{dev,test}.csv` | 132 azimuts réels annotés |
| `models/yaw_tiny.pt` | poids livrés (4,4 Mo) |
| `results/` | métriques brutes citées dans l'étude |

## Sources et licences

Images : [LINZ](https://www.linz.govt.nz/), CC-BY-4.0. Positions : Overture Maps / © contributeurs OpenStreetMap, ODbL. Vent : ERA5 (Copernicus/ECMWF), miroir ARCO.

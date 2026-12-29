# Refaire l'apprentissage et les mesures

Toutes les données sont ouvertes, sans compte ni clé. Aucun GPU : comptez environ sept heures sur 4 cœurs, téléchargements compris.

## 1. Réseaux de départ : la version 1.2.0

Placez-vous au commit `ab8704e` et suivez la section « Reproduire » de son README : simulation, photos aériennes LINZ, puis deux tours sur images
IGN Pléiades et SPOT. Les scripts 28, 30 et 32 ne se rejouent qu'à ce commit. On en garde :

- `runs/r2_{hub,yaw}.pt` et `runs/shadow_{hub,yaw}.pt` (aussi disponibles dans `models/` à ce commit) ;
- `data/syn/sat_{train,test}`, `data/chips`, `data/bg`, `data/pack2_*` ;
- les lieux sans éolienne, `data/vide_ple` et `data/vide_spot` (`scripts/31_empty_spots.py`, puis `27_fetch_ign.py`).

Ensuite, revenez à la version courante. `data/fond_ple` et `data/fond_spot` sont les lieux vides des mailles d'apprentissage : colonne
`split = train` de leur `chips.csv`.

## 2. Scènes SPOT datées, avec le vent de l'instant

```bash
D="python scripts/36_dated_scenes.py"
$D dater --work data/dates                                    # heure de prise et vent ERA5 de 43 000 vues
$D vignettes --work data/dates --split train val test
```

## 3. L'ombre, vue depuis le soleil

```bash
G="python scripts/24_make_shadow_scenes.py --bg data/bg=0.25 data/fond_ple=0.5 data/fond_spot=1.0"
$G --n 20000 --seed 7    --looks 0    --out data/syn/sun_train
$G --n 1000  --seed 1002 --looks 0    --out data/syn/sun_test
$G --n 10000 --seed 8    --looks 0.75 --out data/syn/look_train    # vues centrées plus bas ou plus haut que 95 m
$G --n 600   --seed 1004 --looks 1    --out data/syn/look_test

S="python scripts/35_train_sun_view.py --train data/syn/sun_train --test data/syn/sun_test"
$S --task hub --init runs/shadow_hub.pt --steps 1600 --lr 1.5e-3 --out runs/sun0_hub
$S --task yaw --init runs/shadow_yaw.pt --steps 2400 --lr 1.5e-3 --out runs/sun0_yaw
```

## 4. Étiquettes sans annotation

La machine et son ombre doivent concorder, ou l'une des deux avec le parc ou le vent. `modeles0` : réseaux r2 et sun0 exportés par `15_export_onnx.py`.

```bash
L="python scripts/37_label_dated.py"
$L lire       --work data/dates --models modeles0 --out l0
$L etiqueter  --lectures l0 --out e0
$L empaqueter --work data/dates --lectures e0 --vides data/vide_spot --out data/r1    # data/r1_ombre et data/r1_machine
$L chantiers  --work data/dates --lectures l0 --out data/r1_chantier                  # fondations prises pour des machines
```

## 5. Second apprentissage

```bash
S="python scripts/35_train_sun_view.py --real data/r1_ombre"
A="--train data/syn/sun_train --test data/syn/sun_test --real-frac 0.6 --lr 8e-4"
$S $A --task hub --init runs/sun0_hub.pt --steps 2000 --seed 1 --out runs/sun1_hub
$S $A --task yaw --init runs/sun0_yaw.pt --steps 3200 --seed 2 --out runs/sun1_yaw
B="--train data/syn/sun_train data/syn/look_train --share 0.33 0.67 --test data/syn/sun_test data/syn/look_test --real-frac 0.4 --lr 7e-4"
$S $B --task hub --init runs/sun1_hub.pt --steps 1000 --seed 3 --out runs/sun2_hub    # -> shadow_hub.pt
$S $B --task yaw --init runs/sun1_yaw.pt --steps 1400 --seed 4 --out runs/sun2_yaw    # -> shadow_yaw.pt

P="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test --labels data/real_labels_dev.csv --chips data/chips --real-frac 0.55 --aerial-frac 0.1"
K="data/pack2_PLEIADES data/pack2_SPOT data/r1_machine"
$P --task yaw --pack $K --init runs/r2_yaw.pt --real-steps 1600 --lr 5e-4 --seed 32 --out runs/r3_yaw                     # -> yaw.pt
$P --task hub --pack $K --init runs/r2_hub.pt --real-steps 1000 --lr 5e-4 --seed 31 --out runs/r3_hub
$P --task hub --pack $K data/r1_chantier --init runs/r3_hub.pt --real-steps 800 --lr 4e-4 --seed 41 --out runs/r4_hub     # -> hub.pt
python scripts/15_export_onnx.py --src runs --out modeles140 ; cp src/eolien/weights/calibration.json modeles140/    # réseaux des versions 1.3.0 à 1.4.0
```

Les poids PyTorch et ONNX de ces quatre réseaux sont dans `models/` et `src/eolien/weights/` au commit `9b88907`. Ceux de la version courante viennent de la section 7.

## 6. Réseaux « monde » : le monde entier, à 0,3-0,6 m

Facultatif : ces réseaux ne sont pas ceux du paquet. Poids PyTorch dans `models/monde/`. Archive publique [fMoW](https://github.com/fMoW/dataset) : 1,1 Go d'images RVB d'éoliennes, 60 pays, 2002 à 2017. **Sa licence ne permet de copier les
images que pour un usage non commercial.** Elle précise que les algorithmes appris dessus ne sont pas des « matériaux dérivés » : avant un usage
commercial de ces réseaux, faites relire ce point par un juriste.

```bash
M="python scripts/40_world_archive.py --work data/monde"
$M index ; $M images ; $M vent ; $M machines
$M scenes --split train val                                            # la part « test » ne se lit qu'une fois le modèle figé

L="python scripts/41_label_world.py --work data/monde"
$L lire       --lot data/monde/sc_train/lot.csv --models modeles140 --out data/monde/l1
$L etiqueter  --lectures data/monde/l1 --out data/monde/e1
$L empaqueter --lectures data/monde/e1 --out data/w1                   # data/w1_machine et data/w1_ombre

P="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test --labels data/real_labels_dev.csv --chips data/chips --real-frac 0.6 --aerial-frac 0.08 --epochs 6"
K="data/pack2_PLEIADES data/pack2_SPOT data/r1_machine"                # le paquet mondial compte double
$P --task hub --pack $K data/r1_chantier data/w1_machine data/w1_machine --init runs/r4_hub.pt --real-steps 1000 --lr 5e-4 --seed 61 --out runs/w1_hub
$P --task yaw --pack $K data/w1_machine data/w1_machine --init runs/r3_yaw.pt --real-steps 1800 --lr 6e-4 --seed 62 --out runs/w1_yaw
S="python scripts/35_train_sun_view.py --train data/syn/sun_train data/syn/look_train --share 0.33 0.67 --test data/syn/sun_test data/syn/look_test --real data/r1_ombre data/w1_ombre --real-frac 0.3 0.35"
$S --task hub --init runs/sun2_hub.pt --steps 1000 --lr 6e-4 --seed 63 --out runs/sun3_hub
$S --task yaw --init runs/sun2_yaw.pt --steps 1800 --lr 6e-4 --seed 64 --out runs/sun3_yaw
```

Second tour : ces réseaux relisent les mêmes photos, et ce qu'ils prennent à tort pour une machine devient un contre-exemple. `tour1` et
`tour2` rangent les quatre réseaux de chaque tour sous les noms attendus : `hub.pt`, `yaw.pt`, `shadow_hub.pt`, `shadow_yaw.pt`.

```bash
mkdir -p tour1 tour2 modeles1
cp runs/w1_hub.pt tour1/hub.pt ; cp runs/w1_yaw.pt tour1/yaw.pt
cp runs/sun3_hub.pt tour1/shadow_hub.pt ; cp runs/sun3_yaw.pt tour1/shadow_yaw.pt
python scripts/15_export_onnx.py --src tour1 --out modeles1 ; cp src/eolien/weights/calibration.json modeles1/

T="--lot data/monde/sc_train/lot.csv --models modeles1"
$L lire $T --out data/monde/l2 ; $L etiqueter --lectures data/monde/l2 --out data/monde/e2
$L empaqueter --lectures data/monde/e2 --out data/w2
$L vides $T --out data/w2_vide                                         # data/w2_vide_machine et data/w2_vide_ombre

P="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test --labels data/real_labels_dev.csv --chips data/chips --real-frac 0.6 --aerial-frac 0.08 --epochs 4"
$P --task hub --pack $K data/r1_chantier data/w2_machine data/w2_machine data/w2_vide_machine --init runs/w1_hub.pt --real-steps 900 --lr 5e-4 --seed 71 --out runs/w2_hub
$P --task yaw --pack $K data/w2_machine data/w2_machine --init runs/w1_yaw.pt --real-steps 1500 --lr 6e-4 --seed 72 --out runs/w2_yaw
S="python scripts/35_train_sun_view.py --train data/syn/sun_train data/syn/look_train --share 0.33 0.67 --test data/syn/sun_test data/syn/look_test"
$S --task hub --real data/r1_ombre data/w2_ombre data/w2_vide_ombre --real-frac 0.25 0.3 0.12 --init runs/sun3_hub.pt --steps 900 --lr 6e-4 --seed 73 --out runs/sun4_hub
$S --task yaw --real data/r1_ombre data/w2_ombre --real-frac 0.3 0.4 --init runs/sun3_yaw.pt --steps 1300 --lr 6e-4 --seed 74 --out runs/sun4_yaw
cp runs/w2_hub.pt tour2/hub.pt ; cp runs/w2_yaw.pt tour2/yaw.pt
cp runs/sun4_hub.pt tour2/shadow_hub.pt ; cp runs/sun4_yaw.pt tour2/shadow_yaw.pt
python scripts/15_export_onnx.py --src tour1 tour2 --out models/monde    # moyenne des deux tours
```

Le premier tour voit davantage de petites machines difficiles, le second en imagine moins : leur moyenne garde les deux qualités.

## 7. Réseaux livrés : images libres du monde entier

Depuis la 1.5.0. On part des réseaux de la section 5 (`models/*.pt` au commit `9b88907`), rangés dans `tour0/`. Règles et écarts : `protocole_libre.md`.

```bash
O="python scripts/53_open_satellite.py --work data/satellite_libre"
$O lister ; $O machines ; $O croiser                                   # -> results/satellogic_vues.csv
F="python scripts/54_free_data.py --work data/libre --fmow data/monde/images.csv"      # évite les lieux des examens
$F tirage ; $F photos ; $F heure ; $F scenes                           # photos NAIP -> data/libre/naip
$F --petites tirage ; $F --petites photos ; $F --petites heure ; $F --petites scenes      # -> data/libre/naip_petites
$F --noms data/satellite_libre/satellogic.txt satellite
$F --turbines data/satellite_libre/turbines.parquet mosaiques          # -> satellogic_train et satellogic_exam

# étiquettes : la première fois avec les réseaux de départ, la seconde avec ceux du premier tour
paquets() {    # $1 : réseaux ; $2 : dossier des paquets
  L="python scripts/41_label_world.py" ; W=data/libre ; mkdir -p $2
  for d in satellogic_train naip ; do
    $L lire --work $W/$d --lot $W/$d/sc_train/lot.csv --models $1 --out $W/$d/lu ; $L etiqueter --work $W/$d --lectures $W/$d/lu --out $W/$d/et ; done
  d=naip_petites
  $L lire --work $W/$d --lot $W/$d/sc_train/lot.csv --zoom 2 --models $1 --out $W/$d/lu ; $L etiqueter --work $W/$d --lectures $W/$d/lu --out $W/$d/et
  $L empaqueter --work $W/satellogic_train --lectures $W/satellogic_train/et --out $2/sat
  $L empaqueter --work $W/naip --lectures $W/naip/et --out $2/naip
  $L empaqueter --work $W/$d --lectures $W/$d/et --petites --zoom 1 --out $2/pet1
  $L empaqueter --work $W/$d --lectures $W/$d/et --petites --zoom 2 --out $2/pet2
}
apprendre() {    # $1 : paquets ; $2 : réseaux de départ ; $3 : arrivée ; $4 : graine ; $5 à $7 : nombres de pas
  K="data/pack2_PLEIADES data/r1_machine data/r1_machine $1/naip_machine $1/sat_machine $1/pet1_machine $1/pet2_machine"
  P="python scripts/14_train_two_stage.py --train data/syn/sat_train --test data/syn/sat_test --labels data/real_labels_dev.csv --chips data/chips --real-frac 0.62 --aerial-frac 0.08 --epochs 4"
  S="python scripts/35_train_sun_view.py --train data/syn/sun_train data/syn/look_train --share 0.33 0.67 --test data/syn/sun_test data/syn/look_test"
  R="data/r1_ombre $1/naip_ombre $1/sat_ombre $1/pet1_ombre $1/pet2_ombre" ; mkdir -p $3
  $P --task hub --pack $K $HM --init $2/hub.pt --real-steps $5 --lr 5e-4 --seed $4 --out $3/hub
  $P --task yaw --pack $K --init $2/yaw.pt --real-steps $6 --lr 6e-4 --seed $(($4 + 1)) --out $3/yaw
  $S --task hub --real $R $HO --real-frac $HF --init $2/shadow_hub.pt --steps $5 --lr 6e-4 --seed $(($4 + 2)) --out $3/shadow_hub
  $S --task yaw --real $R --real-frac 0.25 0.12 0.12 0.08 0.08 --init $2/shadow_yaw.pt --steps $7 --lr 6e-4 --seed $(($4 + 3)) --out $3/shadow_yaw
}
HM="" ; HO="" ; HF="0.25 0.12 0.12 0.08 0.08"
paquets modeles140 p1 ; apprendre p1 tour0 tour1 91 1000 1800 1800
python scripts/15_export_onnx.py --src tour1 --out modeles1 ; cp src/eolien/weights/calibration.json modeles1/

# second tour : ce que le premier voit à tort devient un contre-exemple. lot_v.csv : 130 scènes Satellogic et 110 NAIP tirées au sort ;
# vfr : le paquet data/r1 de la section 4, où seules les lignes « absent » gardent un poids
paquets modeles1 p2
$L vides --models modeles1 --par-image 5 --lot data/libre/satellogic_train/sc_train/lot_v.csv --out p2/vsat
$L vides --models modeles1 --par-image 5 --lot data/libre/naip/sc_train/lot_v.csv --out p2/vnaip
HM="p2/vsat_machine p2/vnaip_machine p2/vfr_machine" ; HO="p2/vsat_ombre p2/vnaip_ombre p2/vfr_ombre" ; HF="0.22 0.1 0.1 0.07 0.07 0.05 0.05 0.06"
apprendre p2 tour1 tour2 101 900 1500 1300
python scripts/15_export_onnx.py --src tour2 --only yaw shadow_hub shadow_yaw --out src/eolien/weights    # réseaux du paquet ; poids PyTorch dans models/
python scripts/15_export_onnx.py --src tour0 tour2 --only hub --out src/eolien/weights                    # moyenne : moins de machines vues à tort
```

Ces lignes regroupent les commandes réellement lancées ; elles n'ont pas été rejouées d'un bout à l'autre sous cette forme. Les scènes simulées de l'ombre étaient
moins nombreuses qu'à la section 3 : 9 000 et 6 000. Les réseaux obtenus ne seront donc pas identiques au bit près.

## 8. Réglage, puis test

```bash
# intervalles, sans annotation : écrits dans le calibration.json de chaque jeu de réseaux
$D scenes --work data/dates --split val --out scenes/val
eolien run --manifest scenes/val/lot.csv --out sorties/val --workers 4
python scripts/39_fit_shadow_intervals.py --lectures sorties/val
R="--models models/monde"                                              # réseaux « monde » : ajouter $R à chaque commande run, find ou chercher
eolien run $R --manifest scenes/val/lot.csv --out sorties/val_m --workers 4
eolien run $R --manifest data/monde/sc_val/lot.csv --out sorties/monde_val_m --workers 4
python scripts/39_fit_shadow_intervals.py $R --lectures sorties/val_m sorties/monde_val_m

# marges livrées depuis décembre 2026, qui remplacent les intervalles ci-dessus pour les réseaux du paquet ; sans image, règle dans docs/protocole_marges.md
python scripts/58_margins.py regler --out results/marges_reglage.json --ecrire
python scripts/58_margins.py juger --out results/marges_jugement.json

# banc d'essai « vent » : règle dans docs/protocole_vent.md
$D scenes --work data/dates --split test --out scenes/test
eolien run --manifest scenes/test/lot.csv --out sorties/test --workers 4
V="python scripts/38_wind_bench.py --sorties candidate=sorties/test --out banc"
$V comparer ; $V planches --chips data/dates/vignettes                 # puis annoter à l'aveugle
$V taux --jugements data/vent_jugements.csv

# examen mondial : règle dans docs/protocole_monde.md
$M scenes --split test
eolien run --manifest data/monde/sc_test/lot.csv --out sorties/monde --workers 4
X="python scripts/42_world_exam.py --work data/monde --sorties candidate=sorties/monde --out examen"
$X comparer ; $X planches                                              # puis annoter à l'aveugle : j1.csv
$X relire --jugements j1.csv                                           # second regard : j2.csv, puis au besoin un troisième
$X taux --jugements j1.csv j2.csv
$X chercher --tirage 150                                               # recherche sans positions
F="python scripts/84_find_pairs.py"                                    # deux règles pour la recherche, sur 330 autres lieux : docs/protocole_corrections.md
$F relever --work data/monde --lectures sorties/monde --out regles
$F juger --work data/monde --lectures sorties/monde --out regles       # planches, puis annoter à l'aveugle : j.csv
$F bilan --annonces regles/annonces.csv --positions regles/positions.csv --surface regles/surface.json --jugements j.csv --out regles

# duels : photos neuves où deux versions diffèrent de 8 à 30°, chacune lue par sa propre commande
Y="python scripts/42_world_exam.py --work data/monde --sorties v120=sorties/monde_v120 rc2=sorties/monde --out duels"
$Y duels                                                               # planches, puis annoter à l'aveugle
$Y duels --jugements data/monde_duels.csv

# seconde lecture en gros plan : règle dans docs/protocole_gros_plan.md
$M scenes --split train
G="python scripts/45_close_up_exam.py"
$G vides --work data/monde
eolien run --manifest data/monde/sc_train/lot.csv --close-up 1 --out sorties/avant --workers 4
eolien run --manifest data/monde/sc_train/lot.csv --close-up 1.7 --out sorties/apres --workers 4
eolien run --manifest data/monde/sc_train/lot_vides.csv --close-up 1.7 --out sorties/vides --workers 4
O="--work data/monde --avant sorties/avant --apres sorties/apres --out gros_plan"
$G tirer $O                                                            # planches, puis annoter à l'aveugle : j1.csv
$G relire $O --jugements j1.csv                                        # second regard : j2.csv
$G bilan $O --vides sorties/vides --jugements j1.csv j2.csv
$G refaire $O --vides sorties/vides --jugements data/gros_plan_jugements.csv data/gros_plan_jugements_1.6.0.csv   # avec une autre version de l'outil

# 99 images Maxar annotées
python scripts/12_fetch_maxar.py --labels data/real_labels_satellite.csv data/real_labels_oblique.csv --size-m 440 --out maxar
python scripts/25_eval_chain.py scenes --chips maxar --split test oblique --out maxar_scenes
eolien run --manifest maxar_scenes/lot_angle.csv --out sorties/avec_angle ; eolien run --manifest maxar_scenes/lot_sans.csv --out sorties/sans_angle
python scripts/25_eval_chain.py noter sorties/avec_angle sorties/sans_angle --verite maxar_scenes --out maxar.json
pytest
```

## 9. Mesurer contre le laser

Cinq essais, règles et résultats dans [protocole_laser.md](protocole_laser.md). Chaque script donne ses commandes en tête : `46_laser_truth.py` (Out Newton), `48_laser_us_data.py` puis `49_laser_us_exam.py` (Angleterre, Californie),
`51_laser_estonia.py` (Estonie), `59_laser_points.py` et `59_laser_japan.py` (Espagne, Canaries, Flandre, Luxembourg, Japon). Les chiffres du cinquième se refont sans image :

```bash
python scripts/59_laser_points.py bilan
```

Pour une version neuve, la part **réserve** de `data/laser_points_machines.csv` n'a jamais été ouverte. Écrire la règle avant, et ne s'en servir qu'une fois :

```bash
python scripts/59_laser_points.py points --work reserve --role reserve      # demande machines.csv et turbines.parquet : étape inventaire
```

L'inventaire des données gratuites se met à jour avec `scripts/60_data_catalogue.py` ([donnees.md](donnees.md)).

## 10. Défauts d'alignement et précision sur satellite

Règles, résultats et échecs dans [protocole_solutions.md](protocole_solutions.md), conclusions dans [solutions.md](solutions.md). Sans image, en trois minutes :

```bash
python scripts/62_same_moment.py bilan      # deux images à quelques minutes
python scripts/63_cbers.py bilan            # beaucoup de dates, satellite à 2 m
python scripts/64_coarse_shadow.py bilan    # Sentinel-2 et VENµS
python scripts/65_without_operator.py bilan # relief, sillages, changement d'écart, et la correction essayée sur « eolien offsets »
python scripts/66_weather_alone.py bilan    # l'outil contre la météo seule, face au laser
python scripts/67_yearly_photos.py bilan    # photos d'avion annuelles, Pays-Bas et Flandre
python scripts/68_yield_loss.py             # ce que coûte un défaut sur un an
python scripts/69_yearly_laser.py bilan     # les écarts lus sur ces photos, contrôlés au laser
python scripts/70_neighbours.py             # comparer une machine à ses voisines, au lieu du parc entier
python scripts/71_single_machine.py bilan   # une machine seule dans son image
```

Avec les images, téléchargées toutes seules : environ une demi-heure pour les treize premiers parcs de CBERS-4A, autant pour les dix-huit cases suivantes. `turbines.parquet` vient de `scripts/53_open_satellite.py machines`.

```bash
python scripts/63_cbers.py lire --turbines turbines.parquet --work cbers --processus 4
python scripts/63_cbers.py vent
python scripts/63_cbers.py autres --turbines turbines.parquet --work cbers --processus 4
python scripts/65_without_operator.py relief --turbines turbines.parquet
python scripts/66_weather_alone.py vent
```

Photos annuelles : environ une heure sur 4 cœurs, puis une demi-heure pour le laser. Il faut l'accès à `service.pdok.nl` et `geo.api.vlaanderen.be`.

```bash
python scripts/67_yearly_photos.py lire --turbines turbines.parquet --work annuel --processus 12
python scripts/67_yearly_photos.py voisines --turbines turbines.parquet
python scripts/69_yearly_laser.py lire --turbines turbines.parquet --work annuel_laser
```

Machines seules dans leur image, après les photos annuelles : une demi-heure en tout.

```bash
python scripts/71_single_machine.py avion
python scripts/71_single_machine.py satellite
python scripts/71_single_machine.py france       # 1 000 machines tirées au sort, photo actuelle de l'IGN
```

Les lectures de France ont été jugées à l'œil, une par une : `results/seule_oeil.csv`. Une photo refaite par l'IGN peut changer le résultat.

Deux images Pléiades face aux capteurs de La Haute Borne : quelques minutes. `scada.parquet` vient de `scripts/33_north_by_wakes.py` ; le vent d'ERA5 est dans les données d'exemple d'[OpenOA](https://github.com/NREL/OpenOA).

```bash
python scripts/72_pleiades_sensors.py lire --work pleiades
python scripts/72_pleiades_sensors.py prises     # quel jour ? d'après le catalogue DINAMIS et l'inclinaison des mâts
python scripts/72_pleiades_sensors.py nord --scada scada.parquet
python scripts/72_pleiades_sensors.py juger --scada scada.parquet --era5 era5_wind_la_haute_borne.csv
```

Photos d'avion de 2014 face aux mêmes capteurs, puis le défaut d'alignement de ce parc, mesuré sans image. OpenOA demande un environnement à part ; la marche à suivre est en tête du script.

```bash
python scripts/75_photo_sensors.py lire --work photos
python scripts/75_photo_sensors.py juger --scada scada.parquet
python scripts/76_vane_power.py --scada scada.parquet          # deux minutes
oa/bin/python scripts/77_openoa_check.py openoa-3.3.1/examples  # quatre minutes
```

Recherche de machines mal alignées, sans exploitant. Toute la France : trois heures de lecture, relançable, avec les images de l'IGN.

```bash
python scripts/74_france.py prises --work france      # l'heure de chaque image SPOT, d'après le catalogue DINAMIS
python scripts/74_france.py lire --work france
python scripts/74_france.py vols                      # le jour de vol de chaque photo d'avion
python scripts/74_france.py relief
python scripts/74_france.py bilan
python scripts/74_france.py relecture                 # chiffres ajoutés après la relecture
python scripts/74_france.py disparues                 # machines lues longtemps, puis plus vues
python scripts/82_known_accidents.py communes         # la commune de chaque machine, par le géocodeur de l'IGN
python scripts/82_known_accidents.py bilan            # les accidents publics (data/accidents_eoliennes.csv) face aux lectures
```

Parcs britanniques dont les capteurs sont publics (CC BY 4.0), puis les Pays-Bas. Le téléchargement des capteurs prend une à deux heures ; le reste, quelques minutes.

```bash
python scripts/101_farm_sensors.py telecharger --capteurs capteurs
python scripts/101_farm_sensors.py nord --capteurs capteurs
python scripts/101_farm_sensors.py puissance --capteurs capteurs
python scripts/101_farm_sensors.py juger --capteurs capteurs
python scripts/101_farm_sensors.py annees --capteurs capteurs     # essai 30
python scripts/103_penmanshiel_figure.py
python scripts/107_anemometer_check.py --capteurs capteurs       # contrôles, une minute
python scripts/108_fine_images.py prises                       # fiches publiques du CNES, quelques secondes
python scripts/108_fine_images.py juger --capteurs capteurs     # mêmes mesures, plus borne_scada.parquet
python scripts/109_known_offset.py lire --data train.parquet --out ost    # https://zenodo.org/records/17362783 ; puis juger --out ost
python scripts/110_danish_alerts.py lire --data vinddata.xlsx --passe historique.xlsx --work dk    # 2 973 machines, 20 minutes en quatre lots (--part 0/4) ; puis reunir, vignettes, oeil, juger
python scripts/110_danish_alerts.py lire --annees 2017 2021 --data vinddata.xlsx --passe historique.xlsx --work dk2    # essai 36 ; puis disparues, mêmes options, puis juger
python scripts/112_satellite_stopped.py vignettes --images monde/img --work sat    # images fMoW ; puis oeil --work sat, puis juger, sans image
python scripts/113_judge_stopped.py lire --data vinddata.xlsx --passe historique.xlsx --work dk3    # essai 38 ; --essai 39 à chaque étape pour le suivant ; quatre lots (--part 0/4), 10 à 20 minutes
eolien stopped dk3/lu/*.csv --out dk3/verdicts.csv                # la commande jugée ; puis vignettes, oeil (--work dk3), et juger, sans image
python scripts/114_judge_isolated.py verdicts --monde monde --work isole    # essai 40, images fMoW ; en tête du script : lecture, puis vignettes, oeil, et juger, sans image
python scripts/115_blocked_machines.py completer --lu dk3/lu --data vinddata.xlsx --passe historique.xlsx --work dk4    # essai 41 ; puis verdicts, et juger, sans image
python scripts/117_close_up_stopped.py liste --monde data/monde --work TRAVAIL    # essai 42 ; la suite est écrite en tête du script. juger : sans image
python scripts/118_sentinel_stopped.py lire --data vinddata.xlsx --passe historique.xlsx --part jugement    # essai 43, moins de 2 minutes ; puis juger, sans image
python scripts/119_sentinel_spinning.py passages --capteurs CAPTEURS --work TRAVAIL    # essai 44 ; puis lire, mesurer (--parc pen, kel, towie), regler et juger, ces deux derniers sans image
python scripts/120_sentinel_long_stops.py lire --lot jugement --data vinddata.xlsx --passe historique.xlsx --work TRAVAIL    # essai 45 ; puis mesurer, regler et juger, ces deux derniers sans image
python scripts/121_sentinel_neighbours.py lire --lot jugement --data vinddata.xlsx --passe historique.xlsx --work TRAVAIL    # essai 46 ; puis mesurer
python scripts/121_sentinel_neighbours.py pannes --arrets ShutdownDuration.csv --work TRAVAIL    # essai 46, Hill of Towie ; puis regler et juger, sans image
python scripts/122_nacelle_tail.py juger    # essai 47, sans image ; les étapes d'avant (apprendre, regler, verite, danemark) sont en tête du programme
python scripts/123_german_stops.py choisir --registre bnetza_mastr_wind_raw.csv.zip    # essai 48 ; puis lire et mesurer --work TRAVAIL, et regler et juger, sans image
python scripts/124_final_stops.py choisir --registre goal100_mastr_wind_corrected_epsg_25832_2026_02_19.csv    # essai 49 ; puis lire et mesurer --work TRAVAIL --lot jugement, registre, et juger, sans image
python scripts/125_danish_askew.py juger    # essai 50, sans image ; les étapes d'avant (choisir, lire, confirmer) sont en tête du programme
python scripts/126_german_askew.py juger    # essai 51, sans image ; les étapes d'avant (choisir, lire, designer, produire) sont en tête du programme
python scripts/127_corrected_farm.py    # essai 52
python scripts/128_taiwan_askew.py juger    # essai 53, sans image ; les étapes d'avant (choisir, lire, designer, confirmer) sont en tête du programme
python scripts/129_taiwan_meters.py designer --production 001.csv    # essai 54 ; fichier de data.gov.tw/dataset/29961
python scripts/129_taiwan_meters.py juger    # essai 54, sans image ni fichier
python scripts/111_steered_machine.py --data SMARTEOLE-WFC-open-dataset    # https://zenodo.org/records/7342466, 25 secondes
python scripts/105_large_farm.py inventer                         # parc inventé, quatre secondes
python scripts/105_large_farm.py juger --capteurs sdwpf           # fichiers à prendre : en tête du script
python scripts/105_large_farm.py trimestres --capteurs sdwpf      # après coup
python scripts/106_two_farms.py inventer                          # parc inventé, deux secondes
python scripts/106_two_farms.py lire --grece grece                # fichiers à prendre : en tête du script
python scripts/106_two_farms.py juger --grece grece --irlande altahullion
python scripts/99_netherlands.py juger                            # sans image, une minute
python scripts/99_netherlands.py suspectes                        # après coup
python scripts/104_dutch_example.py                               # l'illustration
```

Wallonie et Mecklembourg-Poméranie, une photo d'avion par an ou presque :

```bash
python scripts/78_more_countries.py lire --turbines turbines.parquet --work pays
python scripts/78_more_countries.py voisines --turbines turbines.parquet
python scripts/78_more_countries.py relief               # relief autour de la machine suspecte
python scripts/78_more_countries.py bilan
python scripts/78_more_countries.py disparues
python scripts/83_wallonia_laser.py lire              # modèle d'altitude wallon, 1 minute 30
python scripts/83_wallonia_laser.py bilan
```

Les machines suspectes sur Google Earth (essais 16 et 18), depuis les lectures : `python scripts/88_google_earth.py`.

Illustrations de La Haute Borne : `python scripts/90_haute_borne_example.py` (réseau pour les images de l'IGN).

Le reste de l'Amérique du Sud (essai 25) : `python scripts/96_cbers_rest.py juger` refait le jugement sans image, en six minutes environ à cause des 200 tirages au sort.

L'éolienne du Brésil (essai 24) : `python scripts/95_brazil_change.py juger` refait le jugement sans image ; l'étape `vignettes` demande les images de `63_cbers.py lire --parc c01`.

L'éolienne du Chili (essai 23) : `python scripts/88_google_earth.py` refait le jugement et `python scripts/94_chile_example.py` le graphique, sans réseau. Les images de Google Earth ne sont pas redistribuées.

La même sur 53 passages neufs (essai 56) : `python scripts/131_chile_unread_years.py juger` refait le jugement et `figure` le graphique, sans réseau. `lire` retélécharge les images (environ 9 Go, 45 minutes), `superposer` refait ensuite l'image superposée.

Son numéro officiel et le contrôle du vent qui tourne : `python scripts/133_chile_public_papers.py juger`, sans réseau. `heures` retélécharge le vent.

Les causes écartées une par une (essai 58) : `python scripts/135_chile_causes.py`, sans réseau, environ 15 secondes.

La colonne `winds` d'`eolien offsets` (essai 57) : `python scripts/132_two_winds.py juger`, sans réseau, 10 secondes.

Des dossiers de l'État vers les images (essais 21 et 22) : `python scripts/92_state_files.py juger` et `python scripts/93_one_image.py juger` refont les résultats sans réseau ; `python scripts/93_one_image.py montrer` refait l'illustration.

Éoliennes arrêtées de France (essai 20) : `python scripts/91_stopped.py juger` et `accidents` refont les résultats sans réseau ; `images` refait les illustrations. Les autres étapes (`tri`, `dossiers`, `vignettes`, `oeil`, `textes`) sont décrites en tête du script. Il faut `pdftotext`, `pdftoppm` et `tesseract` en français pour les documents.

Hoosier sur les photos de l'Indiana (essai 19) : `python scripts/89_indiana.py lire --work us`, puis `python scripts/89_indiana.py juger`.

États-Unis (essai 17) : 26 684 machines, sept photos d'avion ou plus chacune, et le laser public. Environ quatre heures de calcul sur quatre cœurs ; relançable, rien n'est perdu en cas d'arrêt. Il faut `laspy` et `lazrs`.

```bash
python scripts/85_united_states.py feuilles --work us             # machines et dates de prise, deux minutes
python scripts/85_united_states.py lire --work us --lot 1
python scripts/85_united_states.py lire --work us --lot 2
python scripts/86_us_suspects.py laser --work us
python scripts/86_us_suspects.py bilan                            # sans image, trois minutes
python scripts/86_us_suspects.py relief
python scripts/86_us_suspects.py cibles --work us                 # les vignettes à regarder à l'œil, puis « bilan » de nouveau
```

Contrôle à l'œil des machines retenues, à l'aveugle. `cibles.csv` liste les machines suspectes, leurs voisines et des machines ordinaires ; qui regarde remplit `oeil/regards.csv` (vignette, direction, sur) sans ouvrir `oeil/cle.csv`.

```bash
python scripts/80_blind_eye.py planches --cibles cibles.csv --work oeil
python scripts/80_blind_eye.py juger --work oeil --out oeil/bilan
```

Avec `--presence`, les mêmes planches servent à dire si la machine est là : pales, mât seul, rien, illisible. Le laser de l'IGN donne une contre-mesure sans image ; il faut `laspy` et `lazrs` :

```bash
python scripts/81_ign_laser.py lire --parcs 1141_1 248_1 855_1 --work laser_ign
python scripts/81_ign_laser.py juger --work laser_ign --suspectes 1141_1:2 248_1:6 855_1:0
```

L'[exemple complet](exemple.md) : une minute pour les images, puis ses commandes, puis les illustrations.

```bash
pip install pandas pillow
python scripts/73_example.py photos --work exemple
cd exemple/satellite && eolien run 2022-07-30.tif --positions parc.csv --out lectures/ && eolien sheet lectures/2022-07-30.report.json --status ok && eolien find 2022-07-30.tif --out trouvees.csv && eolien run 2022-07-30.tif --positions trouvees.csv --out sans_liste/
cd ../avion && eolien run photos/2025.tif --positions parc.csv --out une_photo/ && eolien run --manifest lot.csv --out resultats/ --workers 4 && eolien offsets resultats/*.csv --out ecarts.csv
cd ../.. && python scripts/73_example.py images --work exemple
```

## 11. Juger une version de plus

Les lectures de la 1.2.0 (`v120`), de la 1.3.0rc2 (`rc2`) et de la 1.3.0 (`rc3`, son nom de candidate) sont publiées, comme les annotations. Une version neuve s'y compare
sans relancer les anciennes. Seuls les cas que personne n'a jugés sont à annoter : les commandes les mettent en planches et s'arrêtent.

```bash
B="python scripts/42_world_exam.py bilan --jugements data/monde_jugements.csv"
$B --lectures results/monde_lectures.csv --sorties v120 rc2 rc3 --out bilan                          # refait les taux publiés, sans image
$B --work data/monde --lectures results/monde_lectures.csv --sorties v120 rc2 neuve=sorties/monde --out bilan

V="python scripts/38_wind_bench.py --lectures results/vent_lectures.csv --sorties v120 neuve=sorties/test --out banc --jugements data/vent_jugements.csv"
$V comparer
$V planches --chips data/dates/vignettes                               # seulement les cas à juger, à ajouter au fichier d'annotations
$V taux
```

Ces deux jeux ont déjà été lus trois fois. Plus on y choisit de versions, plus leurs chiffres deviennent flatteurs : pour une décision importante, ouvrez
des images neuves.

La colonne `collection` de `data/real_labels_{dev,test}.csv` donne les campagnes aériennes à télécharger. Les prises Maxar sont listées par `catalog`
dans `data/real_labels_{satellite,oblique}.csv`.

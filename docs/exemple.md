# Un exemple complet

Ce que l'outil permet de faire, du début à la fin, du point de vue de quelqu'un qui s'en sert. Tout est vrai : vraies images, vraies commandes, fichiers réellement obtenus, avec la version 1.5.1 puis de nouveau avec la 1.6.0 : mêmes résultats. L'étape 6 demande la commande `stopped`, pas encore dans une version livrée.
Ce sont des cas qui marchent bien, choisis pour être clairs. Les échecs et les chiffres d'ensemble sont dans le [README](../README.md) et dans [`solutions.md`](solutions.md).

| Étape | On donne | On obtient |
|---|---|---|
| 1. Lire une image | une image satellite et la liste des éoliennes | la direction de 67 éoliennes, en 2 secondes |
| 2. Contrôler | le résultat de l'étape 1 | une planche avec une flèche sur chaque machine |
| 3. Se passer de liste | l'image seule | 73 éoliennes trouvées puis lues, en 35 secondes |
| 4. Lire neuf années | neuf photos du même parc | 192 directions, en 20 secondes |
| 5. Chercher une machine mal alignée | les neuf résultats | deux machines à inspecter, sur 24 |
| 6. Chercher les machines à l'arrêt | le résultat de l'étape 1 | aucune, sur 67 ; et trois cas danois, dont un piège |

Durées mesurées sur un ordinateur à 4 cœurs, sans carte graphique.

## Installer, et essayer tout de suite

```bash
pip install .
eolien selftest
```

Une vraie éolienne, lue directement en ligne, sans télécharger l'image. Créez un fichier `une.csv` avec ces deux lignes :

```
id,lon,lat
M46,-96.622726,44.504341
```

```bash
eolien run https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/tif/zone=14N/region=688794_4930830/date=2022-07-30/20220730_180116_SN25_14N_688794_4930830_VISUAL.tif --positions une.csv --acquired 2022-07-30T18:01:16Z --out essai/
```

Réponse en 2 secondes, dans `essai/` : 218° ± 9,5°. La direction se compte en degrés depuis le nord : 218°, c'est le sud-ouest.

## 1. Lire une image satellite

Le même parc en entier, dans le Dakota du Sud (États-Unis), vu le 30 juillet 2022 par un satellite à 1 m par pixel. L'outil n'a jamais appris sur cette zone. Il faut :

- l'image, `2022-07-30.tif` ;
- la liste des éoliennes, `parc.csv` ;
- si possible, la fiche livrée par le fournisseur, `2022-07-30.json`, à côté de l'image : l'outil y lit tout seul l'heure de prise et l'angle de visée. Sans elle, ajoutez l'heure : `--acquired 2022-07-30T18:01:16Z`.

```bash
eolien run 2022-07-30.tif --positions parc.csv --out lectures/
```

Réponse : 67 machines acceptées, 2 en dehors de l'image. Un extrait de `lectures/2022-07-30.csv` :

| `id` | `status` | `yaw_deg` : direction | `half_width_90_deg` : marge | `deviation_deg` : écart au parc | `machine_yaw_deg` | `shadow_yaw_deg` |
|---|---|---|---|---|---|---|
| M02 | ok | 223,5° | ± 9,5° | +3,6° | 227,6° | 218,4° |
| M04 | ok | 215,3° | ± 9,5° | −4,6° | 215,0° | 216,1° |
| M48 | ok | 218,4° | ± 11,4° | −1,4° | 128,2° | 223,0° |

Le même contenu existe en GeoJSON, à ouvrir dans un logiciel de cartes comme QGIS.

## 2. Contrôler à l'œil

```bash
eolien sheet lectures/2022-07-30.report.json --status ok
```

![Six éoliennes vues par satellite. À gauche la machine, à droite son ombre redressée, avec une flèche dans la direction lue.](exemple_satellite.jpg)

Pour chaque éolienne, la machine à gauche et son ombre redressée à droite. La flèche jaune est la direction retenue.

**M48 montre pourquoi l'ombre compte.** Lue seule, la machine donnait une mauvaise direction (flèche bleue). L'ombre, plus nette, donnait la bonne (flèche magenta). L'outil a suivi l'ombre. C'est pour cela qu'il lui faut l'heure de prise.

## 3. Se passer de liste (à l'essai)

```bash
eolien find 2022-07-30.tif --out trouvees.csv
eolien run 2022-07-30.tif --positions trouvees.csv --out sans_liste/
```

L'outil parcourt 124 km² et trouve 73 éoliennes. Toutes sont sur la carte publique OpenStreetMap. Celle-ci en a deux de plus : elles sont coupées par le bord de l'image. Les 73 sont ensuite lues et acceptées.

- **C'est un cas favorable.** Sur 480 images de test, cette commande retrouve 89 % des machines que `run` lit avec leur position, et au moins 4 % de celles qu'elle annonce sont fausses.
- **L'angle de visée compte.** Ce satellite regardait de biais, à 19,5°. Sans la fiche du fournisseur, `find` place les mâts 28 m trop loin, et `run` n'accepte plus que 51 machines sur 71.

## 4. Lire neuf années du même parc

Un parc de 24 machines en Allemagne, près de la frontière néerlandaise, sur neuf photos aériennes gratuites, de 2016 à 2025. L'heure de ces photos n'est pas publiée : l'outil le signale, et lit les machines sans leur ombre.

`lot.csv` donne la liste des images :

```
scene,positions
photos/2016.tif,parc.csv
photos/2017.tif,parc.csv
```

```bash
eolien run --manifest lot.csv --out resultats/ --workers 4
```

Réponse : 192 directions acceptées sur 216, en 20 secondes. Voici la photo de 2025 :

![Vue aérienne d'un parc : quatorze éoliennes avec leur direction, deux d'entre elles en rouge.](exemple_parc.jpg)

**Les 192 lectures se contrôlent d'un coup d'œil.** Ici, chaque machine est tournée pour que la direction lue soit en haut. Si la lecture est bonne, le rotor est à plat et la nacelle pend vers le bas. Aucune n'est fausse :

![192 éoliennes vues du ciel, toutes redressées selon la direction lue : sur chacune, la nacelle pend vers le bas.](exemple_redressees.jpg)

- **Les machines pas encore construites ne sont pas inventées.** E11 et E23 sont déclarées absentes ou « à vérifier » jusqu'en 2020, puis lues à partir de 2022. E06 est lue à partir de 2024.
- **L'outil lit ce que fait la machine, pas ce que fait le vent.** E15 en 2017, E11 en 2022 et E06 en 2024 regardaient ailleurs que le parc, de 58 à 171°. La photo le confirme : ces machines neuves étaient encore sur leur chantier.

## 5. Chercher une machine mal alignée

```bash
eolien offsets resultats/*.csv --out ecarts.csv
```

La commande compare chaque machine au reste du parc, année après année, et ne signale que ce que le hasard explique mal :

| `id` | `dates` : photos utiles | `offset_deg` : écart durable au parc | `half_width_95_deg` | `verdict` |
|---|---|---|---|---|
| **E10** | 8 | **+19,7°** | ± 8,2° | écart persistant |
| **E21** | 9 | **+15,6°** | ± 7,8° | écart persistant |
| E07 | 8 | −10,7° | ± 8,2° | rien de net |
| E22 | 8 | −6,4° | ± 8,2° | rien de net |
| les 20 autres | | 5,4° au plus | | rien de net (E06 : pas assez de dates) |

Voici E10 sur les neuf photos. En rouge, sa direction ; en blanc, celle du reste du parc le même jour :

![La même éolienne sur neuf photos, de 2016 à 2025. Elle est toujours tournée du même côté du parc, de 2 à 51 degrés.](exemple_alerte.jpg)

Neuf fois sur neuf, elle est tournée du même côté. La photo de 2017 n'entre pas dans le calcul : au-delà de 45° d'écart, l'outil suppose une machine à l'arrêt ou mal lue.

## Que faire de cette alerte

**C'est une machine à inspecter, pas un défaut prouvé.**

- *Ce qui est solide* : la direction est bien lue. Une relecture à l'œil, faite par une IA sans connaître les réponses, retrouve le même écart, à 2,3° près en médiane.
- *Ce qui fait douter* : l'écart varie beaucoup, de +2 à +51°. Une girouette mal réglée donnerait un écart plus régulier. Le vent local ou des photos prises à des moments différents peuvent aussi l'expliquer.
- *Ce que ça vaudrait* : une machine décalée en permanence de 15° perdrait environ 2 à 7 % de sa production annuelle (calcul, pas mesure : [`solutions.md`](solutions.md)).
- *La suite* : regarder d'autres photos, et comparer aux plus proches voisines. Sur place, un technicien contrôle la girouette.

Avec 3 à 9 photos, un défaut de 15° est signalé deux fois sur trois, un défaut de 5° une fois sur dix. Avec 10 à 19 dates, 15° est signalé plus de neuf fois sur dix.

## 6. Chercher les machines à l'arrêt

Une seule image suffit. Reprenons celle de l'étape 1, au Dakota du Sud :

```bash
eolien stopped lectures/2022-07-30.csv --out arretees.csv
```

La commande va chercher le vent de ce jour-là, et le dit : 10,8 m/s, venu de 206°. Réponse : **les 67 machines lues regardent le vent, à 35° près au plus. Aucune alerte.** Les 2 machines en dehors de l'image sont marquées « non jugée », avec la raison.

**Quand il y a une alerte**, voici ce que ça donne au Danemark, sur trois photos aériennes réduites à la finesse d'un satellite (50 cm) :

![Trois éoliennes danoises et la réponse de la commande : à gauche une machine de travers avec un camion-grue à ses pieds, au milieu une machine dont une pale est posée au sol, à droite une machine face au vent lue à l'envers](arretees_commande.jpg)

Flèche bleue : d'où vient le vent. Flèche orange : la direction lue.

- **À gauche, une vraie alerte.** La machine tourne le dos au vent et à ses 15 voisines, et un camion-grue est à ses pieds.
- **Au milieu, un vrai arrêt que la commande n'affirme pas** : une pale est posée au sol, mais deux voisines ne suffisent pas pour vérifier le vent.
- **À droite, un piège.** La machine regarde bien le vent, et l'outil l'a lue à l'envers. La première version de la commande donnait l'alerte ; la version actuelle répond « à vérifier », parce que l'image n'est pas certaine du sens.

Sur 8 068 lectures danoises, la commande a donné 20 alertes, toutes vraies à l'œil d'une IA. Le [mode d'emploi](exploitation.md#chercher-les-machines-à-larrêt) explique chaque réponse.

## Ce qu'il sait faire d'autre

| Besoin | Commande |
|---|---|
| Lire une petite photo sans position géographique | `eolien chip photo.png --gsd 0.5` |
| Repêcher des machines refusées, en gros plan (demande l'heure de prise) | `eolien run … --close-up 1.7` |

## Ce qu'il ne fait pas

- Il ne prouve pas un défaut avec une seule image : au même moment, des voisines en bon état s'écartent déjà de 9 à 13°.
- Il ne lit pas au-delà de 1,6 m par pixel sans réglage, ni sous un nuage épais.
- Sans l'heure de prise, il se trompe parfois : 4 lectures fausses sur 514, sur des machines seules en France, dont trois à l'envers.

## Refaire cet exemple

```bash
pip install pandas pillow
python scripts/73_example.py photos --work exemple
```

Ce script télécharge les images et les listes, en une minute. Il les range dans `exemple/satellite` et `exemple/avion`, d'où se lancent les commandes ci-dessus.

Sources : satellite [Satellogic EarthView](https://registry.opendata.aws/satellogic-earthview/), CC BY 4.0 ; photos aériennes [Beeldmateriaal Nederland](https://data.overheid.nl/en/dataset/54436-luchtfoto-beeldmateriaal-2024-25cm-rgb-open-data), par PDOK, CC BY 4.0 ; photos danoises [Klimadatastyrelsen](https://klimadatastyrelsen.dk/), Skråfoto, 2017 et 2021 ; vent ERA5 (Copernicus), par [Open-Meteo](https://open-meteo.com/), CC BY 4.0 ; positions OpenStreetMap, par Overture Maps, ODbL. Images recadrées et annotées.

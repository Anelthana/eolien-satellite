# Un exemple complet

Ce que l'outil permet de faire, du début à la fin, du point de vue de quelqu'un qui s'en sert. Tout est vrai : vraies images, vraies commandes, fichiers réellement obtenus avec la version 1.5.1.
Ce sont des cas qui marchent bien, choisis pour être clairs. Les échecs et les chiffres d'ensemble sont dans le [README](../README.md) et dans [`solutions.md`](solutions.md).

| Étape | Ce qu'on donne | Ce qu'on obtient |
|---|---|---|
| 1. Lire une image | une image satellite, la liste des éoliennes, l'heure de prise | la direction de 67 éoliennes, en 3 secondes |
| 2. Contrôler | le résultat de l'étape 1 | une planche avec une flèche sur chaque machine |
| 3. Lire neuf années | neuf photos du même parc | 192 directions, en 20 secondes |
| 4. Chercher une machine mal alignée | les neuf résultats | deux machines à inspecter, sur 24 |

## Installer

```bash
pip install .
eolien selftest
```

## 1. Lire une image satellite

Un parc du Dakota du Sud, aux États-Unis, vu le 30 juillet 2022 par un satellite à 1 m par pixel. L'outil n'a jamais appris sur cette zone. Il faut deux fichiers :

- l'image, `2022-07-30.tif` ;
- la liste des éoliennes, `parc.csv` :

```
id,lon,lat
M01,-96.61422,44.595554
M02,-96.585838,44.593582
```

```bash
eolien run 2022-07-30.tif --positions parc.csv --acquired 2022-07-30T18:01:16Z --out lectures/
```

Réponse : 67 machines acceptées, 2 en dehors de l'image, 2,6 secondes. Un extrait de `lectures/2022-07-30.csv` :

| `id` | `status` | `yaw_deg` : direction | `half_width_90_deg` : marge | `deviation_deg` : écart au parc | `machine_yaw_deg` | `shadow_yaw_deg` |
|---|---|---|---|---|---|---|
| M02 | ok | 223,7° | ± 9,5° | +3,8° | 227,6° | 219,6° |
| M04 | ok | 215,5° | ± 9,5° | −4,5° | 215,0° | 216,4° |
| M48 | ok | 218,3° | ± 11,4° | −1,6° | 128,2° | 222,8° |

La direction se compte en degrés depuis le nord : 220°, c'est le sud-ouest. Le même contenu existe en GeoJSON, à ouvrir dans un logiciel de cartes comme QGIS.

## 2. Contrôler à l'œil

```bash
eolien sheet lectures/2022-07-30.report.json --status ok
```

![Six éoliennes vues par satellite. À gauche la machine, à droite son ombre redressée, avec une flèche dans la direction lue.](exemple_satellite.jpg)

Pour chaque éolienne, la machine à gauche et son ombre redressée à droite. La flèche jaune est la direction retenue.

**M48 montre pourquoi l'ombre compte.** Lue seule, la machine donnait une mauvaise direction (flèche bleue). L'ombre, plus nette, donnait la bonne (flèche magenta). L'outil a suivi l'ombre. C'est pour cela qu'il faut toujours donner l'heure de prise.

## 3. Lire neuf années du même parc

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

Réponse : 192 directions acceptées sur 216, en 20 secondes sur un ordinateur à 4 cœurs. Voici la photo de 2025 :

![Vue aérienne d'un parc : quatorze éoliennes avec leur direction, deux d'entre elles en rouge.](exemple_parc.jpg)

Les machines pas encore construites ne sont pas inventées. E11 et E23 sont déclarées absentes ou « à vérifier » jusqu'en 2020, puis lues à partir de 2022. E06 apparaît en 2024.

## 4. Chercher une machine mal alignée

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

Neuf fois sur neuf, elle est tournée du même côté.

## Que faire de cette alerte

**C'est une machine à inspecter, pas un défaut prouvé.**

- *Ce qui est solide* : la direction est bien lue. Une relecture à l'œil, faite par une IA sans connaître les réponses, retrouve le même écart, à 2,3° près en médiane.
- *Ce qui fait douter* : l'écart varie beaucoup, de +2 à +51°. Une girouette mal réglée donnerait un écart plus régulier. Le vent local ou des photos prises à des moments différents peuvent aussi l'expliquer.
- *Ce que ça vaudrait* : une machine décalée en permanence de 15° perdrait environ 2 à 7 % de sa production annuelle (calcul, pas mesure : [`solutions.md`](solutions.md)).
- *La suite* : regarder d'autres photos, et comparer aux plus proches voisines. Sur place, un technicien contrôle la girouette.

Avec 3 à 9 photos, un défaut de 15° est signalé deux fois sur trois, un défaut de 5° une fois sur dix. Avec 10 à 19 dates, 15° est signalé plus de neuf fois sur dix.

## Ce qu'il sait faire d'autre

| Besoin | Commande |
|---|---|
| Trouver les éoliennes d'une image sans liste (à l'essai) | `eolien find scene.tif --out positions.csv` |
| Lire une petite photo sans position géographique | `eolien chip photo.png --gsd 0.5` |
| Repêcher des machines refusées, en gros plan | `eolien run … --close-up 1.7` |
| Lire une image en ligne sans la télécharger | `eolien run https://…/image.tif …` |

## Ce qu'il ne fait pas

- Il ne prouve pas un défaut avec une seule image : au même moment, des voisines en bon état s'écartent déjà de 9 à 13°.
- Il ne lit pas au-delà de 1,6 m par pixel sans réglage, ni sous un nuage épais.
- Sans l'heure de prise, il se trompe parfois : 4 lectures fausses sur 514, sur des machines seules en France, dont trois à l'envers.

## Refaire cet exemple

```bash
python scripts/73_example.py photos --work exemple
```

Ce script télécharge les images et les listes, en une minute. Il les range dans `exemple/satellite` et `exemple/avion`, d'où se lancent les commandes ci-dessus.

Sources : satellite [Satellogic EarthView](https://registry.opendata.aws/satellogic-earthview/), CC BY 4.0 ; photos aériennes [Beeldmateriaal Nederland](https://data.overheid.nl/en/dataset/54436-luchtfoto-beeldmateriaal-2024-25cm-rgb-open-data), par PDOK, CC BY 4.0 ; positions OpenStreetMap, par Overture Maps, ODbL. Images recadrées et annotées.

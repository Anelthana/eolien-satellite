# Données : quoi prendre, où, et ce qui manque encore

Inventaire du 27 décembre 2026. Une ligne par source, avec licence, accès et nombre d'éoliennes, dans [`data/catalogue_donnees.csv`](../data/catalogue_donnees.csv).
Les comptes laser et satellite se refont avec `scripts/60_data_catalogue.py`, qui trouvera aussi les relevés ajoutés plus tard.

## L'essentiel

- **De vraies orientations, par milliers, avec la photo du même instant : trouvé.** En Espagne, en Flandre, au Luxembourg et au Japon, le laser aérien donne la direction du rotor et la couleur d'une photo prise
  pendant le vol. Près de 4 900 machines dans des relevés récents, 22 500 dans un relevé espagnol plus ancien, où la photo n'est du même instant qu'une partie du temps. Gratuit, sans compte.
  Un quart a déjà servi : le [cinquième essai laser](protocole_laser.md), cinq critères tenus sur cinq.
- **Du vrai satellite fin : trouvé, pour un usage non commercial.** 3 800 vues d'environ 1 300 éoliennes à 75 cm ou mieux, avec l'heure. Le responsable a confirmé que le projet ne vend rien : elles sont utilisables.
- **Toujours introuvable gratuitement : une image satellite à 50 cm prise au moment où un capteur ou un laser mesurait la machine**, et une machine dont le défaut d'alignement est connu. Aucun jeu de données
  public ne les donne ; il faut acheter une image ou convaincre un exploitant.

## Pour quel besoin

| Besoin | Prendre | État |
|---|---|---|
| Mesurer la précision en degrés | laser et photo du même vol : Espagne, Canaries, Flandre, Luxembourg, Japon | fait sur la part « examen » ([cinquième essai](protocole_laser.md)) |
| Juger une version future sans tricher | mêmes relevés, part « réserve » : 1 447 machines dans `data/laser_points_machines.csv` | jamais ouverte ; elle ne sert qu'une fois |
| Apprendre sur de vraies orientations | mêmes relevés, part « apprentissage » : 2 154 machines | prêt : [`data/laser_points_orientations.csv`](../data/laser_points_orientations.csv), 1 053 orientations de 982 machines d'Espagne et des Canaries, dont 734 avec la photo du même instant (`meme_instant`). En écarter 14 qui tournaient pendant le vol (`ecart_passages` de plus de 10°). Les photos se refont en une demi-heure (`scripts/59_laser_points.py`). Flandre et Luxembourg : pas encore mesurés |
| En avoir dix fois plus | Espagne, relevé 2015-2021 : 22 500 machines | trier d'abord les photos du même instant, comme au cinquième essai |
| Apprendre sur du vrai satellite fin | Maxar Open Data, OpenAerialMap, Vantor | prêt ; orientation à lire sur l'ombre, l'heure étant connue |
| Lire les images à 1,5 m | ORTHO-SAT SPOT de l'IGN ; vignettes SPOT d'Airbus | la première déjà utilisée ; la seconde à ouvrir |
| Petites machines | Canaries (rayon médian de 15 m), Californie | dans le cinquième essai et dans la part « apprentissage » |
| Vues obliques datées | Danemark, Skråfoto : cinq angles, heure à la seconde, 6 700 machines | demande une clé gratuite, au nom du responsable |
| Ne pas chercher une machine pas encore construite | Global Renewables Watch : trimestre de construction, 375 000 machines, licence MIT | à brancher sur `eolien run` |
| Mieux contrôler le sens par le vent | HRRR (3 km, États-Unis), CERRA (5,5 km, Europe, jusqu'en juin 2021) au lieu d'ERA5 (31 km) | à essayer |
| Hauteur et rotor exacts | registres allemand, danois, suédois, américain ; laser | utile pour l'ombre |
| Prouver la précision sur satellite à 50 cm | rien de gratuit | trois images payantes identifiées (`docs/etude.md`) |

## Les droits

Le code et les réseaux livrés avec le programme sont sous licence MIT : chacun peut en faire ce qu'il veut, y compris du commerce. Le projet, lui, ne vend rien. D'où trois cas :

| Dans le catalogue | On peut | Il faut |
|---|---|---|
| **libre** | tout faire | citer la source quand c'est demandé |
| **non commercial** | examiner, régler et apprendre | dire « non commercial » sur les réseaux appris avec, et les ranger à part, comme `models/monde/` |
| **à vérifier** | regarder | lire la licence avant de publier quoi que ce soit |

Les images fMoW ne doivent pas être redistribuées. Dans tous les cas, publier les lectures et les mesures plutôt que les images.

## Garder nos données

Les images ne sont pas dans le dépôt, et les machines de calcul sont effacées après chaque session. Deux endroits gratuits conviennent : [Zenodo](https://help.zenodo.org/docs/deposit/manage-quota/) (50 Go par dépôt,
identifiant citable) et [Hugging Face](https://huggingface.co/docs/hub/en/storage-limits) (public, sans garantie de durée). Les vignettes espagnoles et leur vérité laser y ont leur place : licence CC BY 4.0, quelques
centaines de Mo. **Il faut un compte au nom du responsable.**

## Pièges rencontrés

- **La photo peut contenir la réponse.** Au Luxembourg, les points des pales portent la couleur de la pale à sa vraie place. Toujours retirer les points hauts avant de refaire la photo.
- **« Couleur » ne veut pas dire « même instant ».** Au Danemark, la photo est d'un autre moment. À vérifier sur l'ombre des mâts à chaque nouveau relevé.
- **Certains relevés n'ont pas la date** : des heures GPS inférieures à 10 millions ne donnent que le moment de la semaine (Saxe et Lettonie en partie, Shizuoka 2021).
- **Quatre dalles d'Aragon** sont dans un autre système de coordonnées que le reste du relevé (fuseau 31 au lieu de 30).
- **La licence écrite sur une fiche peut être fausse.** Des images DigitalGlobe sont marquées « CC BY » sur OpenAerialMap, alors que l'éditeur les publie sans usage commercial. Prendre la plus stricte.
- **Le site espagnol du laser (CNIG) est protégé contre les robots.** Le miroir de Flai donne les mêmes fichiers librement.

## Tenir l'inventaire à jour

L'Espagne publie ses régions une à une : l'Aragon, l'Estrémadure et les Canaries seulement étaient dans le miroir, sur dix-sept. La Suède (4 790 éoliennes) y a un dossier, encore vide. Relancer tous les trois mois :

```bash
python scripts/53_open_satellite.py machines --work catalogue
python scripts/60_data_catalogue.py laser --work catalogue
python scripts/60_data_catalogue.py satellite --work catalogue
```

## Pas vérifié

- « Page trouvée » dans le catalogue : la source a été vue dans une recherche, pas ouverte ni essayée. C'est le cas de presque toutes les photos aériennes nationales, dont les sites sont fermés à notre machine de calcul.
- Nombre d'éoliennes d'une photo nationale : celui du pays dans OpenStreetMap, pas une couverture vérifiée.
- Dans le miroir de Flai, la Slovaquie et deux archives lituaniennes ne sont pas comptées : leur plan n'est pas publié sous la forme que lit le script.
- Pas cherché assez : Italie, Irlande, Tchéquie, Croatie, Australie, Afrique du Sud, Corée, Taïwan, Canada ; registres norvégien, canadien et brésilien.

# Données : quoi prendre, où, et ce qui manque encore

Inventaire du 27 décembre 2026. Une ligne par source, avec licence, accès et nombre d'éoliennes, dans [`data/catalogue_donnees.csv`](../data/catalogue_donnees.csv).
Les comptes laser et satellite se refont avec `scripts/60_data_catalogue.py`, qui trouvera aussi les relevés ajoutés plus tard : une ligne par relevé dans `results/donnees_laser.csv`, `donnees_laser_canada.csv` et `donnees_satellite.csv`.

## L'essentiel

- **De vraies orientations avec la photo du même instant : trouvé.** En Espagne, en Estonie, en Flandre, au Luxembourg et au Japon, le laser aérien donne la direction du rotor, et ses couleurs viennent d'une photo prise pendant le vol.
  Près de 4 900 machines survolées dans des relevés récents ; à l'usage, une sur trois donne une orientation avec la photo à moins de 10 minutes. Gratuit, sans compte. Un quart a déjà servi : le [cinquième essai laser](protocole_laser.md),
  cinq critères tenus sur cinq.
- **De vraies orientations sans photo : plus de 120 000 éoliennes survolées au moins une fois**, dont 73 845 aux États-Unis et 3 535 au Canada. Survolée ne veut pas dire mesurable : machine pas encore construite, ou trop peu de points.
  Au sondage, environ six sur dix le sont en Europe et 103 sur 155 au Canada ; États-Unis pas sondés. L'instant du passage est connu à la seconde dans la plupart des relevés récents. Il manque l'image du même moment.
- **Du vrai satellite fin : trouvé, pour un usage non commercial.** 1 179 vues de 696 éoliennes, à 75 cm ou mieux, dont 863 avec l'heure exacte : [`data/satellite_vues.csv`](../data/satellite_vues.csv).
  Contrôle à l'œil, fait par l'IA : machine visible sur 123 des 136 vues tirées au sort, presque toutes les autres étant sous les nuages. Le responsable a confirmé que le projet ne vend rien : elles sont utilisables.
- **Une image satellite à 50 cm prise pendant qu'un capteur mesurait la machine : un seul parc trouvé.** Deux images Pléiades de l'IGN, à La Haute Borne (France). Six lectures seulement, et par vent faible : l'essai est manqué ([solutions.md](solutions.md)).
  Avec un laser, toujours rien : l'image gratuite la plus proche d'un passage daté en est à 128 jours. Pour la précision, deux images prises à quelques minutes l'une de l'autre remplacent en partie cette mesure.
- **Toujours introuvable : une machine dont le défaut d'alignement est connu.** Une seule donnée publique : une machine désalignée exprès, par périodes, en France ([SMARTEOLE](https://zenodo.org/records/7342466)). Sur la seule image repérée pendant ces essais, elle suivait son parc. Quatre machines suspectes ont été trouvées autrement, dont une, en Wallonie, qui remplit toutes nos conditions. Aucune mesure au sol ne les confirme ([solutions.md](solutions.md)).
- **Beaucoup de dates de la même machine : trouvé, en Amérique du Sud et en Europe.** Le satellite CBERS-4A (2 m, gratuit) donne au moins 10 dates nettes à environ 3 300 éoliennes. Aux Pays-Bas et en Flandre, les photos d'avion annuelles donnent au moins 10 dates utiles à 606 machines sur les 1 988 lues. En France, le satellite SPOT et les photos d'avion en donnent 10 en moyenne par machine : 4 311 machines en ont au moins 10 ([étude](protocole_france.md)). États-Unis : site ouvert, pas encore lu.
- **La date d'une image Pléiades ou SPOT de l'IGN se retrouve.** Le catalogue public [DINAMIS](https://catalogue-dinamis.data-terra.org/) donne, sans compte, l'heure, le soleil et l'angle de visée de chaque prise. L'inclinaison des mâts dit laquelle a servi (`scripts/72_pleiades_sensors.py`).
- **La plus belle archive est fermée aux particuliers.** Le CNES ouvre toutes ses images Pléiades (4 millions, 0,5 m, heure exacte) pour un usage non commercial, sans prix annoncé, mais seulement aux membres d'un organisme adhérent de DINAMIS : université, laboratoire, service public, association d'intérêt public ([conditions](https://dinamis.data-terra.org/utilisateurs-eligibles/)).

## Pour quel besoin

| Besoin | Prendre | État |
|---|---|---|
| Mesurer la précision en degrés | laser et photo du même vol : Espagne, Canaries, Flandre, Luxembourg, Japon | fait sur la part « examen » ([cinquième essai](protocole_laser.md)) |
| Juger une version future sans tricher | mêmes relevés, part « réserve » : 1 447 machines dans `data/laser_points_machines.csv` | jamais ouverte ; elle ne sert qu'une fois |
| Apprendre sur de vraies orientations | mêmes relevés, part « apprentissage » : 2 154 machines | prêt : [`data/laser_points_orientations.csv`](../data/laser_points_orientations.csv), 1 053 orientations de 982 machines d'Espagne et des Canaries, dont 734 avec la photo du même instant (`meme_instant`). En écarter 14 qui tournaient pendant le vol (`ecart_passages` de plus de 10°). Les photos se refont en une demi-heure (`scripts/59_laser_points.py`). Flandre et Luxembourg : pas encore mesurés |
| En avoir davantage, avec photo | Espagne, relevé 2015-2021 : 22 100 machines | d'après 48 tirages seulement, environ 14 000 mesurables, dont un tiers avec la photo du même instant : à trier comme au cinquième essai. 1 à 3 points par m² |
| La même machine à 10 dates ou plus | CBERS-4A, satellite brésilien et chinois à 2 m : surtout l'Amérique du Sud | 517 machines lues, dans 18 parcs ([solutions.md](solutions.md)) ; environ 3 300 machines possibles |
| | photos d'avion annuelles, Pays-Bas et Flandre, 25 cm : 15 séries en 10 à 14 ans | 1 988 machines lues, dans 120 parcs. Environ 3 500 autres existent dans ces deux pays |
| | photos d'avion annuelles, Wallonie (17 séries) et Mecklembourg-Poméranie (une série par an, chacune sur une partie du pays) | 292 et 1 573 machines dans des parcs de 8 ou plus : 1 698 lues, dans 120 parcs ([essai 14](protocole_solutions.md#essai-14-résultat--la-wallonie-et-le-mecklembourg-poméranie)) |
| La même machine à plusieurs dates, avec le laser | Estonie, relevés 2017-2023 : 233 machines, chacune dans 3 à 10 relevés | relevés jamais utilisés ; utiles pour éprouver `eolien offsets`. 139 de ces machines ont servi au quatrième essai, 94 sont neuves |
| Apprendre sur du vrai satellite fin | Maxar Open Data, OpenAerialMap, Vantor : [`data/satellite_vues.csv`](../data/satellite_vues.csv) | liste prête, orientations à annoter. Écarter les 128 machines qui ont déjà servi à nos examens (`deja_examinee`). OpenAerialMap ne donne que le jour : l'heure se déduit de l'ombre du mât |
| Lire les images à 1,5 m | ORTHO-SAT SPOT de l'IGN ; vignettes SPOT d'Airbus | la première déjà utilisée ; la seconde à ouvrir |
| Petites machines | Canaries (rayon médian de 15 m), Californie | dans le cinquième essai et dans la part « apprentissage » |
| Vues obliques et verticales datées | Danemark, Skråfoto : cinq angles, 10 cm, heure à la seconde, tous les deux ans de 2017 à 2025, 6 700 machines | **ouvert depuis le 28 décembre 2026**, avec la clé gratuite du responsable (`scripts/98_danish_photos.py`) |
| Machines arrêtées à une date connue | Allemagne, registre officiel (Marktstammdatenregister) : arrêts provisoires, et arrêts définitifs avant démontage | **ouvert**, sans compte. 859 machines de 70 m ou plus arrêtées pour toujours depuis juin 2017, dont 436 près d'au moins trois voisines qui tournaient encore quatre mois après ; 197 retenues, dans 81 lieux (`data/arrets_definitifs.csv`, `scripts/124_final_stops.py`). La date de démontage n'est pas donnée |
| Production de chaque éolienne, mois par mois | Allemagne, [EEG-Bewegungsdaten](https://www.netztransparenz.de/de-de/Erneuerbare-Energien-und-Umlagen/EEG/EEG-Abrechnungen/EEG-Jahresabrechnungen/EEG-Bewegungsdaten) : 2025 pour tout le pays, 2024 pour deux gestionnaires sur quatre ; clé commune avec le registre officiel | **ouvert**, sans compte, publié par obligation légale ; aucune licence écrite, les fichiers ne sont donc pas recopiés ici. **Neuf fois sur dix, c'est la production du parc divisée à parts égales** : environ 2 200 machines ont vraiment leur compteur (`scripts/126_german_askew.py`) |
| Photos d'avion par année | Allemagne : Rhénanie-Palatinat (1994 à 2025, dl-de/by-2-0) et Mecklembourg (2002 à 2025), 20 cm | **ouvert** ; mosaïques sans heure, où deux voisines viennent souvent de deux vols |
| Production par machine | Danemark, chaque mois depuis janvier 2023, machines mesurées seules | **ouvert**, sans clé (`scripts/97_danish_power.py`) |
| Ne pas chercher une machine qui n'existe pas | Global Renewables Watch : 375 000 machines vues par satellite jusqu'à mi-2024, licence MIT | ses positions servent, **ses dates de construction non** (voir « Pièges rencontrés »). Machine visible sur 123 vues sur 136 quand il la connaît et que l'image est de 2018 ou après, 3 sur 40 quand l'image est plus ancienne |
| Mieux contrôler le sens par le vent | HRRR (3 km, États-Unis), CERRA (5,5 km, Europe, jusqu'en juin 2021) au lieu d'ERA5 (31 km) | à essayer |
| Hauteur et rotor exacts | registres allemand, danois, suédois, américain ; laser | utile pour l'ombre |
| Prouver la précision sur satellite fin | paires d'images prises à moins de 5 minutes : Satellogic, Maxar Open Data | fait : 214 paires ([solutions.md](solutions.md)). Contre une mesure au sol : deux images gratuites, essai manqué ; cinq jours de plus dans les archives Pléiades du CNES, par un organisme adhérent ; trois images payantes identifiées (`docs/etude.md`) |

## Une carte du monde complète et fine ?

Cherché le 28 décembre 2026. **Non : aucune n'est à la fois mondiale, fine, gratuite et libre pour notre outil.** Les points marqués ° ont été lus sur les sites par Claude dans Chrome, à la demande du responsable, et pas revérifiés ici.

- **Esri World Imagery** : surtout de 0,3 à 1,2 m, avec la date de prise, et ses versions depuis 2014. L'analyse automatique est permise sans but commercial, sur des images exportées, avec un compte d'organisation, mais seulement avec les logiciels d'Esri°. Publier la liste des directions, même sans image, paraît exclu par le contrat général (article 3.3 b)°.
  Il faudrait un accord écrit, à demander par le formulaire du service des contrats°. La licence personnelle (100 $ par an) exclut l'usage au profit d'autrui° : elle convient mal à un outil libre.
- **Jilin-1, carte mondiale 2022** : moins de 1 m annoncé partout, sauf Antarctique et Groenland. Mais l'inscription est réservée aux citoyens chinois°, et [le contrat](https://www.jl1mall.com/MapServiceAgreement) ne permet que l'affichage en ligne : ni stockage, ni capture automatique, ni données d'apprentissage.
- **SkyFi, échantillons Satellogic à 1 m** : consultables sans compte°, plus de 30 millions de km² annoncés. Aucune image fine aux six éoliennes essayées, au Chili, en France, aux États-Unis, en Inde, en Chine et au Brésil°.
- **Google, Mapbox et Bing** interdisent l'analyse automatique ou l'extraction. **Sentinel-2**, libre et mondial, est trop grossier (10 m).

Restent les photos nationales libres et CBERS-4A.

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
Le programme `scripts/116_zenodo_archive.py` prépare et envoie les images d'Espagne et du Danemark, en brouillon : seul le responsable peut publier. La réserve laser n'y est pas.

## Pièges rencontrés

- **Une image dont le cadre couvre un lieu ne le montre pas toujours.** La première version de cet inventaire annonçait 3 800 vues satellite de 1 300 éoliennes, avec l'heure. C'était faux : le cadre dépassait l'image, le même passage était
  déposé plusieurs fois, beaucoup de machines n'étaient pas construites, et OpenAerialMap écrit une heure ronde sans rapport avec la prise. Le script contrôle maintenant ces quatre points ; il reste 1 179 vues.
- **Les dates de construction de Global Renewables Watch sont fausses** (fichier `wind_all_2024q2_v1.gpkg`). Deux machines voisines y ont le même trimestre dans 18 % des cas, autant que deux machines prises au hasard. À Hill of Towie, dont les mesures
  publiques commencent en 2016, 11 machines sur 20 y sont construites après 2017. Les positions, elles, sont justes. Une version précédente de notre liste de vues satellite se fiait à ces dates : elle écartait 127 vues pour rien.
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
python scripts/60_data_catalogue.py canada --work catalogue
python scripts/60_data_catalogue.py satellite --work catalogue
```

## Pas vérifié

- « Page trouvée » dans le catalogue : la source a été vue dans une recherche, pas ouverte ni essayée. C'est le cas de presque toutes les photos aériennes nationales, dont les sites sont fermés à notre machine de calcul.
  **Ouverts depuis le 27 décembre 2026**, dans l'environnement Claude Code nommé « eolien » : `data.geopf.fr` (France), `service.pdok.nl` (Pays-Bas), `geo.api.vlaanderen.be` (Flandre), `planetarycomputer.microsoft.com` et `naipeuwest.blob.core.windows.net` (États-Unis). Depuis le 28 : `geoservices.wallonie.be` (Wallonie), `www.geodaten-mv.de` (Mecklembourg-Poméranie), `opengeodata.lgln.niedersachsen.de` (Basse-Saxe), `geodienste.sachsen.de` (Saxe), `www.ign.es` (Espagne), `www.georisques.gouv.fr` et `files.georisques.fr` (France : arrêtés et inspections de chaque parc), `geoportaal.maaamet.ee`, `kaart.maaamet.ee` et `xgis.maaamet.ee` (Estonie, pas encore essayés). Choisir cet environnement au début d'une session.
- Vues satellite : Global Renewables Watch s'arrête en juin 2024 et ne connaît pas les petites machines. Une partie des vues écartées de `data/satellite_vues.csv` est donc bonne. À l'inverse, environ une vue de la liste sur dix ne montre pas la machine.
- Nombre d'éoliennes d'une photo nationale : celui du pays dans OpenStreetMap, pas une couverture vérifiée.
- Dans le miroir de Flai, la Slovaquie et deux archives lituaniennes ne sont pas comptées : leur plan n'est pas publié sous la forme que lit le script.
- À ouvrir depuis un ordinateur ordinaire, car annoncés avec photo et laser du même vol : Pays-Bas (AHN6), Portugal, Catalogne, Nouvelle-Galles du Sud. Ensemble, environ 9 000 éoliennes.
- Cherché sans rien trouver d'utilisable : photos coréennes et taïwanaises, registre brésilien, points laser bruts italiens.

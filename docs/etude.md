# Orientation des éoliennes par imagerie : étude des approches

## Recommandation

**Deux petits réseaux spécialisés (3,1 M de paramètres en tout), entraînés sur des images satellite simulées puis affinés avec 91 images aériennes et 7 300 machines vues par satellite, sur de l'imagerie à 0,8 m ou mieux, avec l'angle de visée.**

C'est l'option la plus précise de toutes celles mesurées, et la moins chère : environ deux heures et demie de préparation et d'entraînement, et 94 000 éoliennes par heure sur 4 cœurs, sans GPU, contrôle par l'ombre compris. JEPA et les autres modèles de fondation, testés ici sans réentraînement, n'apportent pas de gain qui justifie leur coût.

Le poste dominant est l'achat d'images, pas le calcul.

## Résultat final sur images satellite

Images Maxar Open Data, WorldView-2, WorldView-3 et GeoEye-1. Aucune n'a servi à l'apprentissage. Les versions 1.0 et 1.1 lisent l'azimut avec les mêmes réseaux.

| Jeu | n | Médiane | Erreur moyenne | ≤ 10° | Inversions |
|---|---|---|---|---|---|
| Ancien modèle (aérien), test principal | 54 | 6,8° | 44,0° | 57 % | 20 % |
| **Version 1.0, test principal** | 54 | **3,5°** | **5,6°** | **94 %** | **2 %** |
| Version 1.0, lectures acceptées (89 %) | 48 | 3,3° | 3,8° | 98 % | 0 % |
| Version 1.0, visée 27-39°, angle de visée fourni | 45 | 3,5° | 4,2° | 96 % | 0 % |
| Version 1.0, visée 27-39°, angle de visée absent | 45 | 7,8° | 43,5° | 58 % | 22 % |
| **Version 1.2, test principal** | 54 | **3,2°** | **3,7°** | **98 %** | **0 %** |
| Version 1.2, lectures acceptées (91 %) | 49 | 3,0° | 3,5° | 98 % | 0 % |
| Version 1.2, visée 27-39°, angle de visée fourni | 45 | 2,8° | 8,5° | 93 % | 2 % |
| Version 1.2, visée 27-39°, angle de visée absent | 45 | 8,4° | 41,3° | 58 % | 20 % |

Images IGN – ORTHO-SAT, France, parcs jamais appris. Le détail des deux tests est dans [protocole_images_reelles.md](protocole_images_reelles.md).

| Jeu | 1.1 | 1.2 |
|---|---|---|
| Machines détectées et lues à moins de 30° (119) | 88 % | **97 %** |
| Machine vue à tort sur un lieu vide, 0,5 m (327) | 13,8 % | **2,1 %** |
| Idem, 1,5 m (718) | 6,0 % | **1,1 %** |
| Lectures acceptées à 1,5 m (1 004) | 34 % | **59 %** |
| Erreurs de plus de 30° parmi les acceptées et jugées, 1,5 m | 5 sur 311 | **1 sur 499** |

- **La 1.2 n'est pas meilleure partout.** Sur les vues très obliques, elle fait deux erreurs franches que la 1.0 ne faisait pas, dont une acceptée (65°, confiance de 0,62). Sans angle de visée, elle accepte plus d'inversions (14 % contre 8 %).
- Le test Maxar avait déjà été ouvert pour la 1.0 : pour la 1.2, il a été relu une seule fois, réseaux figés.

- Le test principal (États-Unis, Turquie, Vietnam) a été ouvert une seule fois, après gel du modèle par un commit. L'angle de visée n'y était pas utilisé.
- Le jeu oblique (Jamaïque, Cuba, République dominicaine) a été annoté à l'aveugle, mais après avoir vu le modèle y échouer. C'est lui qui a révélé l'importance de l'angle de visée : à 39°, le moyeu est à 60-80 m du pied du mât.
- Pour la 1.0, 0 inversion sur 91 lectures acceptées reste compatible avec un taux réel d'environ 3 %.
- L'intervalle à 90 % n'en couvrait que 85 % au premier test. Pour la 1.2, il est ajusté sur 432 images annotées, Maxar, Pléiades et SPOT : la couverture est de 90,7 % quand on laisse de côté une prise de vue entière à chaque fois (88 % sur les images SPOT les plus difficiles).

## Pourquoi l'angle est lisible

- Dans une image orthorectifiée, un vecteur horizontal garde son azimut quel que soit l'angle de visée. La nacelle se lit donc directement comme un angle.
- Les pales dessinent une ligne perpendiculaire à cet axe. Elles donnent l'axe avec précision, mais **pas le sens** : seule la position de la nacelle derrière le rotor lève l'ambiguïté de 180°.
- Cette ambiguïté est la vraie difficulté du problème. Elle explique presque toute l'erreur moyenne, et le choix de la tête du réseau.

## Approches comparées

### À conditions égales : JEPA et modèles de fondation contre petit réseau

Mêmes 2 500 images simulées, même tête angulaire, même test sur 132 vignettes aériennes réelles en 4 orientations. Les encodeurs pré-entraînés sont **gelés** ; seule la tête apprend.

| Encodeur | Paramètres | Médiane | ≤ 10° | Inversions | Temps CPU par image |
|---|---|---|---|---|---|
| Poids aléatoires (témoin) | 22 M | 83° | 11 % | 48 % | |
| DINOv2 S/14 | 22 M | 10,2° | 49 % | 23 % | 15 ms |
| MAE B/16 | 86 M | 8,6° | 54 % | 26 % | 34 ms |
| **I-JEPA H/14** | **631 M** | **8,3°** | **61 %** | **25 %** | **213 ms** |
| DINOv2 B/14 | 86 M | 7,2° | 57 % | 23 % | 45 ms |
| Petit réseau, sans augmentation | 2,2 M | 6,8° | 58 % | 26 % | 1,1 ms |
| Petit réseau, avec augmentation | 2,2 M | 3,9° | 73 % | 13 % | 1,1 ms |
| Petit réseau, simulation complète (v2) | 2,2 M | 2,8° | 80 % | 11 % | 1,1 ms |

Ce que cela montre :

- **Le pré-entraînement apporte une vraie information** : 8° contre 83° avec des poids aléatoires.
- **À données strictement égales, I-JEPA et le petit réseau se valent**, pour 290 fois plus de paramètres et 190 fois plus de calcul.
- **Le petit réseau profite de la simulation illimitée**, alors qu'un encodeur gelé et lourd rend cet apprentissage coûteux.

Ce que cela ne montre pas : ces encodeurs n'ont été ni affinés, ni entraînés avec augmentation. Un I-JEPA affiné sur GPU ferait sans doute mieux que 8,3°. DINOv3 satellite, le candidat le plus proche du domaine, n'a pas été testé, faute d'accès à ses poids. Ces pistes ne se justifient que si le petit réseau plafonne sur des données clients.

### Historique des versions, 41 vignettes aériennes

| Approche | Médiane | Erreur moyenne | ≤ 10° | Inversions |
|---|---|---|---|---|
| Géométrique, sans apprentissage | 14,2° | 56,7° | 46 % | 29 % |
| Réseau à un étage, simulation seule | 2,4° | 20,7° | 83 % | 10 % |
| Réseau à un étage, + 91 images réelles | 2,3° | 12,6° | 85 % | 5 % |
| **Deux étages, version 1.0** | **2,1°** | **7,5°** | **90 %** | **2 %** |

Ces 41 images ont servi à mettre au point la version 1.0 : sa ligne est indicative, le vrai test est le satellite.

### Ce que les essais ont appris

- **Mieux simuler le capteur et lire en gros plan ont compté plus que grossir le modèle.** Visée oblique, fusion pan-multispectral, fantômes colorés des pales et neige simulées, plus la lecture en deux étages : ensemble, ils ont fait passer les inversions satellite de 20 % à 2 %. Leurs effets n'ont pas été séparés.
- **Trouver le moyeu est la moitié du travail.** Avec le moyeu exact, il n'y avait plus aucune inversion sur les 60 images de mise au point.
- **Classer l'angle, ne pas régresser (sin, cos).** Face à deux réponses opposées plausibles, la régression fait la moyenne et s'annule. Une étude de 2026 trouve aussi la classification la plus précise [1].
- **Le parc et le vent n'ont corrigé aucune lecture sur ces jeux.** Le mécanisme est en place et testé, mais son gain réel reste à démontrer.

## Validation contre les capteurs des machines (SCADA)

Données publiques, trouvées et croisées après la version 1.0. Les lectures ont été figées dans un commit avant d'ouvrir les mesures.

### SMARTEOLE, France : 7 Senvion MM82, image SPOT 7 à 1,5 m

Nacelles mesurées à la minute, nord corrigé par les auteurs du jeu [11]. L'horodatage a été vérifié contre ERA5 (UTC).

Lectures de la version 1.0 :

| Machine | Lu | Nacelle à 10:27 | Écart à 10:27 | Écart à 10:35 | Statut donné par la chaîne |
|---|---|---|---|---|---|
| SMV2 | 53,4° | 52,1° | 1,3° | 1,3° | accepté |
| SMV3 | 49,8° | 48,3° | 1,5° | 1,5° | accepté |
| SMV4 | 43,5° | 42,6° | 0,9° | 0,9° | accepté |
| SMV5 | 49,7° | 46,4° | 3,3° | 3,3° | à vérifier |
| SMV7 | 50,9° | 52,6° | 1,7° | 14,7° | accepté |
| SMV6 | aucune lecture | 52,7° | | | manquée à tort, champ sombre ; retrouvée depuis par son ombre |
| SMV1 | 183,5° | 49,1° | 134,4° | 143,3° | **faux** ; était accepté, désormais à vérifier |

**Avec la version 1.2, les 7 machines sont acceptées et justes** : écarts de 0,7° à 8,2°, 1,9° en médiane (`results/scada_smarteole_candidat.csv`). SMV1, inversée ci-dessus, est lue à 8,2° près ; SMV6 et SMV7, à peine vues, le sont maintenant nettement. Aucune machine d'apprentissage ne se trouve à moins de 20 km, mais ce contrôle a été fait en connaissant déjà les mesures du parc.

- **Quand la lecture est bonne, elle l'est à 1-3° près**, sur une image à 1,5 m, soit la limite basse de ce que la chaîne accepte.
- **SMV1 est une erreur franche.** Elle contredisait un parc unanime et n'était que signalée. Depuis, une lecture peu nette (confiance < 0,9) à plus de 45° d'un parc unanime part en vérification. Cette règle a été écrite après avoir vu l'erreur ; elle ne change rien aux 110 lectures acceptées des jeux annotés.
- **C'est une seule scène, un seul vent, sept machines.** Ce n'est pas une statistique de précision.

La date n'est pas fournie avec l'image. Elle a été établie sans les nacelles, par trois indices : l'ombre des mâts (22 avril - 1er mai 2020), le ciel clair (ERA5) et l'orbite du satellite (`scripts/22_date_spot_scene.py`). L'orbite désigne le **25 avril 2020** à 8 km près, contre 60 km pour le jour suivant ; elle a été calibrée sur huit scènes datées. Les écarts par jour candidat avaient été affichés avant ce calcul d'orbite : la méthode est indépendante, mais le contrôle n'est pas totalement aveugle.

L'heure a d'abord été estimée à 10:35 UTC par l'ombre. SMV7 ayant pivoté de 16° vers 10:29, l'heure a été revérifiée : sur des scènes d'heure connue, l'ombre se trompe de -1,5 à +5 min, et l'orbite donne 10:27 (10:25-10:30). Cette révision vient après la lecture des mesures ; les deux colonnes sont donc données. Seul l'écart de SMV7 en dépend vraiment.

### La Haute Borne, France : 4 Senvion MM82, quatre scènes SPOT 6 à 1,5 m

Une première comparaison (2014-2015) était non concluante : nacelles mal calées au nord. Une copie plus longue des mesures d'Engie, de 2013 à janvier 2018, a permis de la refaire [12]. Deux scènes n'avaient jamais été comparées (17 mars 2016, 21 juin 2017), datées à la seconde par l'IGN. Lectures de la version 1.2.0 livrée, puis calage du nord, puis ouverture des nacelles : chaque étape est figée dans un commit (`docs/protocole_haute_borne.md`).

Le nord de chaque nacelle est recalé **par les sillages** : quand une machine en masque une autre, la puissance de la seconde chute, et la direction de ce creux est connue par les coordonnées. Décalages trouvés : −9,5° à −31,5°, à 1,5° près ou mieux.

| Écart lecture / nacelle recalée | Lectures | Médiane | Maximum | Inversions |
|---|---|---|---|---|
| **Scènes neuves, 2016 et 2017, à l'aveugle** | 8 | **2,8°** | **5,4°** | 0 |
| Toutes les machines immobiles, 2014-2017 | 12 | 4,4° | 7,4° | 0 |
| Machines en train de pivoter (27 à 52° en dix minutes) | 4 | 25° | 37° | 0 |

- **Les quatre gros écarts viennent de la mesure, pas de la lecture** : la moyenne sur dix minutes ne dit pas où était la nacelle à l'instant de la photo. Les quatre lectures tombent dans l'arc balayé pendant ces dix minutes, à 0,1° près. Ce classement a été fait après avoir vu les écarts.
- **Sans recalage du nord, la médiane des lectures neuves serait de 18°.** Avec ERA5 à la place des sillages, elle est de 4,1° (9° au pire).
- **L'accord n'est pas un hasard** : comparées aux nacelles deux heures plus tard, les mêmes lectures s'écarteraient de 23° (2016) et 91° (2017) en médiane.
- **Limite** : en 2016 et 2017 le vent était presque nul (moins de 2 m/s) et les machines arrêtées. Et zéro inversion sur 16 lectures reste compatible avec un taux réel allant jusqu'à 17 % (borne à 95 %) : ce contrôle mesure la précision de l'angle, pas la rareté des inversions, évaluée ailleurs sur 499 lectures.
- L'heure du fichier est mal étiquetée : elle est en UTC malgré un suffixe +01:00/+02:00, et marque la fin des dix minutes.

Détail : `results/scada_haute_borne_ecarts.csv`, `scripts/33_north_by_wakes.py`, `scripts/34_compare_haute_borne.py`.

À retenir pour un client : **avant de comparer, vérifier le nord des nacelles et l'horloge des SCADA.** Un écart image/capteur constant sur une machine désigne d'abord un capteur mal calé.

### Autres mesures publiques examinées

Recherche de décembre 2026. Il faut à la fois la position de nacelle, un lieu connu et une image datée assez fine.

| Parc | Mesures de nacelle | Image libre à 1,5 m ou mieux, aux mêmes dates |
|---|---|---|
| Hill of Towie, Écosse, 21 machines [13] | oui, 2016 - avril 2026 | aucune trouvée |
| Kelmarsh, Angleterre, 6 machines [14] | oui, 2016 - 2024 | aucune : l'Agence de l'environnement n'y a que des photos de nuit de 2013 |
| Penmanshiel, Écosse, 14 machines [15] | oui, 2016 - 2024 | aucune trouvée |
| Altahullion, Irlande du Nord [16] | oui, septembre 2025 - mars 2026 | aucune trouvée |
| ACE, Bristol, 1 machine [17] | oui, depuis juillet 2026 | aucune trouvée |
| EOLOS, États-Unis, 1 machine | non, vent seulement | oui, mais le mât n'a pas de donnée ce jour-là ; lu 104°, ERA5 100° |

Écartés : lieu non publié (EDP, CARE, SDWPF, Grèce), pas de position de nacelle (Beberibe, Pedra do Sal, Aventa, Björkö), données simulées (Granada). L'archive ouverte Satellogic (2022, 1 m) ne couvre aucun de ces parcs. **Le manque est donc du côté des images, plus des mesures.**

## Lire l'ombre : un second avis indépendant

SMV1 a montré la vraie faiblesse : une erreur grossière acceptée. Or la même image contient une seconde vue de la machine, son ombre. Deux réseaux supplémentaires la lisent. Pendant leur apprentissage simulé, la machine visible a un azimut **sans rapport** avec celui de son ombre, pour que leur avis ne copie pas celui de la lecture directe.

Les seuils ont été fixés sur 19 images satellite et 132 aériennes, puis publiés dans un commit avant d'ouvrir les 99 images de test avec l'ombre.

| 99 images de test | Ombre lue | Erreur médiane | Erreur max | Bonnes lectures perdues |
|---|---|---|---|---|
| 0,25 m (images d'origine) | 48 % | 2,0° | 18° | 0 |
| dégradées à 1 m | 46 % | 1,7° | 18° | 0 |
| dégradées à 1,5 m | 43 % | 2,3° | 19° | 0 |

- **Sur ces images, l'ombre n'a rien eu à rattraper.** La lecture directe n'y fait qu'une erreur grossière acceptée (la même machine à 1 m et à 1,5 m), et son ombre y est illisible. Le test prouve que l'ombre est fiable et ne gêne pas, pas combien d'erreurs elle évite.
- **Sur SMARTEOLE, elle dénonce SMV1, même traitée seule** : 61° dans l'ombre, 49° à la nacelle, 184° lus. Les 7 ombres donnent le bon sens, avec un écart de 7 à 18° toujours du même côté. Ce parc avait motivé l'idée : ce n'est pas un test aveugle.
- **SMV6, la machine manquée, est retrouvée** : 53,9° lus pour 52,7° mesurés, envoyée en vérification.
- **Elle est illisible une fois sur deux** : forêt, relief, soleil bas sur la neige. Une prise entière (13 machines, soleil à 28°) n'a donné aucune ombre lisible.
- Aucune fausse ombre sur 446 essais (223 emplacements vides, à deux résolutions).

Une lecture confirmée par l'ombre n'est pas acceptée d'office pour autant : seulement quatre cas de ce type dans les données, tous justes, trop peu pour en faire une règle.

## Contrôles sans annotation

**Vent.** Direction dominante du parc contre ERA5 à 100 m, à l'heure exacte de la prise (version 1.2) :

| Prise (UTC) | Lectures acceptées | Parc estimé | ERA5 | Vitesse | Écart |
|---|---|---|---|---|---|
| 2023-08-01 17:50, États-Unis | 32 / 32 | 217° | 215° | 6,8 m/s | 2° |
| 2023-10-17 17:27, États-Unis | 34 / 34 | 227° | 218° | 6,0 m/s | 10° |
| 2023-06-16 17:37, États-Unis | 61 / 62 | 43° | 47° | 1,6 m/s | 4° |
| 2025-11-10 03:15, Vietnam | 5 / 6 | 74° | 83° | 1,9 m/s | 9° |
| 2022-12-27 08:40, Turquie | 12 / 13 | 126° | 19° | 0,8 m/s | 107° |
| 2023-02-09 08:26, Turquie | 9 / 10 | 91° | 353° | 2,2 m/s | 99° |

Sous 3 m/s environ, une éolienne ne suit plus le vent : seules les deux premières lignes sont vraiment probantes. La dernière prise date de trois jours après le séisme de février 2023 ; les machines y sont tournées dans des sens opposés, sans doute à l'arrêt.

**Répétabilité (1.2).** Même éolienne, 25 s d'écart, deux angles de visée : 1,6° d'écart médian sur 13 paires acceptées, soit environ 1,2° par lecture. Une paire sur dix s'écarte de plus de 12°.

**Fausses alertes (1.2).** Sur 300 vignettes aériennes sans éolienne tirées au hasard : une lecture acceptée à tort (aucune en 1.1) ; sur 16 autres, annotées « sans éolienne », aucune. Ces lieux ont servi de fonds à la simulation : les lieux vides français, jamais appris, sont le vrai test. Une lecture y est acceptée à tort dans 0,9 % des cas à 0,5 m et 0,6 % à 1,5 m.

## Quelle résolution acheter

73 images Maxar dégradées artificiellement, sans angle de visée, version 1.2 :

| Pas | Médiane | ≤ 10° | Acceptées | ≤ 10° parmi acceptées | Inversions parmi acceptées |
|---|---|---|---|---|---|
| 0,3 m | 3,0° | 96 % | 93 % | 96 % | 0 % |
| 0,5 m | 2,8° | 96 % | 90 % | 98 % | 0 % |
| **0,8 m** | 3,1° | 96 % | 86 % | 98 % | 0 % |
| 1,0 m | 3,2° | 92 % | 85 % | 97 % | 0 % |
| 1,5 m | 3,9° | 81 % | 74 % | 98 % | 0 % |
| 2,0 m | 5,1° | 71 % | 73 % | 91 % | 4 % |
| 3,0 m | 8,9° | 55 % | 70 % | 75 % | 0 % |

**Payer du 30 cm n'apporte rien de mesurable par rapport à 50-80 cm.** À 1,5 m, la méthode marche encore, avec plus de rejets : un quart ici, 41 % sur de vraies images SPOT. À partir de 2 m, le modèle se trompe parfois avec assurance : à éviter. C'est une borne optimiste, car la dégradation ne reproduit pas l'optique d'un autre capteur.

## Coûts

| Poste | Ordre de grandeur |
|---|---|
| Simulation et entraînement | environ 2 h 30 sur 4 cœurs, téléchargement des images IGN compris |
| Lecture, ombre comprise | 26 éoliennes/s sur 4 cœurs, soit 1 million en 11 h environ |
| Images | Pléiades Neo 30 cm en archive à partir de 22,50 $/km² [2], minimum de 5 à 25 km² selon le revendeur [2][3], soit 110 à 560 $ par scène |

SPOT (1,5 m) est moins cher au km², mais son minimum d'archive serait de 100 km² [4] ; je n'ai pas de prix fiable.

## Limites

- **Peu de vérité terrain par capteur** : 7 machines sur une scène exploitable. Les 438 autres azimuts satellite sont annotés par Claude (répétabilité 1,8° en médiane), et une partie des 3,5° vient donc de l'annotation.
- **À 1,5 m, des erreurs franches restent possibles** : 1 sur 499 lectures jugées, mais 86 autres lectures acceptées étaient illisibles à l'œil. En comptant contre le modèle tout écart à ses voisines, on monte à 4,4 %. L'ombre n'est lisible qu'une fois sur deux.
- **Trois familles de capteurs vérifiées** : Maxar (118 images, 7 zones), Pléiades et SPOT (France seulement). Les autres restent à vérifier.
- **Sans heure de prise, pas de contrôle par l'ombre.** Sans trois machines dans la scène, pas de contrôle de l'angle de visée.
- **Neige avec machine blanche** : le cas le plus difficile, le plus souvent rejeté.
- **Machines vues à tort** : sur 1 045 lieux vides tirés au hasard en France, la 1.2 en voit une dans 2,1 % des cas à 0,5 m et 1,1 % à 1,5 m.
- **Positions supposées connues**, à une dizaine de mètres près. La détection à l'aveugle n'est pas traitée.
- **L'azimut du rotor n'est pas le désalignement au vent.** Une seule image ne suffit pas à conclure qu'une machine est mal réglée : il faut répéter les prises, ou comparer aux voisines.

## Suite proposée

1. **Étendre la validation SCADA** à des machines en marche : acheter une scène d'archive SPOT ou Pléiades sur Hill of Towie et Penmanshiel (35 machines, mesures publiques), par vent établi (plus de 6 m/s).
2. **Obtenir une licence d'usage commercial** pour toute image d'évaluation : Maxar Open Data est en CC-BY-NC.
3. **Améliorer les vues très obliques et sans angle de visée**, seul point où la 1.2 recule : ajouter à l'apprentissage des images réelles prises à plus de 25°.
4. Si la précision plafonne ensuite, affiner DINOv3 satellite ou I-JEPA sur GPU.

## Travaux voisins

Deux posters WindEurope 2025 utilisent de l'imagerie à 1 m ou mieux pour recaler l'azimut des nacelles, l'un validé sur 10 éoliennes et 3 sites [9][10]. Je n'ai trouvé ni chiffre de précision ni jeu de données public pour cette tâche.

## Références

Consultées par leurs résumés ou extraits de recherche, pas en texte intégral : à relire avant toute citation.

1. [Image Rotation Angle Estimation: Comparing Circular-Aware Methods](https://arxiv.org/abs/2603.25351)
2. [Land Info, tarifs](https://landinfo.com/satellite-imagery-pricing/) et [Apollo Mapping, Pléiades Neo](https://apollomapping.com/pleiades-neo-satellite)
3. [SkyWatch, Airbus](https://skywatch.com/geospatial-data-providers/airbus/)
4. [CZDTS, référentiel d'achat EO](https://czdts.com/eo)
5. [I-JEPA](https://arxiv.org/pdf/2301.08243), modèle testé ici avec les poids officiels de Meta
6. [LEPA](https://arxiv.org/html/2603.07246), JEPA satellite dont le prédicteur est conditionné par la rotation ; idée la plus proche du besoin, non testée
7. [DINOv3 ViT-L SAT-493M](https://huggingface.co/facebook/dinov3-vitl16-pretrain-sat493m)
8. [Satellite Pretraining Is Not One Thing](https://arxiv.org/html/2611.13849v1), qui conclut que le pré-entraînement satellite n'est pas un gage de qualité
9. [WindEurope Technology Workshop 2025, PO017](https://windeurope.org/tech2025/programme/posters/PO017/)
10. [WindEurope Annual Event 2025, PO195](https://windeurope.org/annual2025/conference/posters/PO195/)
11. [SMARTEOLE Wind Farm Control open dataset](https://zenodo.org/records/7342466), Etalab 2.0. Images SPOT et photos aériennes : IGN, [Géoplateforme](https://cartes.gouv.fr/cgu), non redistribuées ici
12. SCADA de La Haute Borne (Engie) : 2014-2015 dans [OpenOA 3.2](https://zenodo.org/records/18424146) ; 2013 - janvier 2018 dans le dépôt [travisdesell/exact](https://github.com/travisdesell/exact/tree/main/datasets/2020_wind_engine). Non redistribuées ici
13. [Hill of Towie wind farm open dataset](https://zenodo.org/records/25017004), CC BY 4.0
14. [Kelmarsh wind farm data](https://zenodo.org/records/16807551), CC BY 4.0
15. [Penmanshiel wind farm data](https://zenodo.org/records/16807304), CC BY 4.0
16. [Altahullion wind farm open dataset](https://zenodo.org/records/19948235), CC BY 4.0
17. [ACE Wind Turbine Data](https://zenodo.org/records/24773622), CC BY 4.0

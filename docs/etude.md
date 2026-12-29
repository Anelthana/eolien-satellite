# Orientation des éoliennes par imagerie : étude des approches

## Recommandation

**De petits réseaux spécialisés qui lisent chaque machine deux fois, sur elle-même (3,1 M de paramètres) et dans son ombre (autant), sur de l'imagerie à 0,8 m ou mieux, avec l'heure de prise.** Ils apprennent sur des images simulées, puis sur des machines réelles vues par satellite et étiquetées sans annotation.

C'est l'option la plus précise de toutes celles mesurées, et la moins chère : moins d'une journée de préparation et d'entraînement, et environ 90 000 éoliennes lues par heure, sur 4 cœurs, sans GPU. JEPA et les autres modèles de fondation **gelés** n'apportent pas de gain qui justifie leur coût. **Affiné**, DINOv3 fait mieux que le petit réseau sur des vignettes, mais presque plus dans la chaîne complète : il n'a pas été retenu (voir « Encodeur affiné »).

Le poste dominant est l'achat d'images, pas le calcul.

## Résultats de la version livrée et des précédentes

La **1.9.0** est la version livrée. Elle lit comme la 1.6.1 ; `eolien offsets` y dit si un écart tient par des vents opposés. La commande `eolien stopped`, ajoutée par la 1.7.0, cherche les machines à l'arrêt ([essais 38 et 39](protocole_solutions.md#essai-39-résultat--tenu-avec-la-correction)). La **1.6.1** lit comme la 1.6.0 ; seule une machine cachée par un bord d'image blanc change de réponse, « à vérifier » au lieu d'absente. La **1.6.0**, ce sont les réseaux, directions et statuts de la 1.5.0, avec les marges d'erreur refaites de la 1.5.1 ([`protocole_marges.md`](protocole_marges.md)) et un `eolien offsets` qui ne prend plus un vent qui tourne pour des machines mal réglées.

La **1.5.0** garde les réseaux et les règles de la 1.4.0, avec un apprentissage de plus, sur des images satellite et aériennes libres de droits. Son examen, contre la 1.4.0 sur les mêmes fichiers, est dans [`protocole_libre.md`](protocole_libre.md) : 3,2 points de machines acceptées en plus dans le monde, à justesse égale. Les essais ci-dessous, sauf mention contraire, ont été faits avec les versions indiquées. Trois ont été refaits avec la 1.6.0, sur les mêmes photos et avec les mêmes annotations :

| Refait avec la 1.6.0 | 1.3.0 | 1.6.0 |
|---|---|---|
| **Monde entier**, 2 664 photos : machines acceptées | 68 % | **75 %** |
| Erreurs franches parmi les lectures jugées | 0 sur 256 | 1 sur 322, une machine lue à l'envers ; taux réel : moins de 1,2 % |
| Lectures jugées à moins de 10° de l'annotation ; écart médian | 96 % ; 3,5° | 95 % ; 3,3° |
| Marge à 90 % : contient l'annotation | 93 % | 97 %, pour une marge de 9,5° |
| **Maxar**, 99 images : lectures acceptées ; parmi elles, à moins de 10° ; à plus de 30° | 80 ; 95 % ; aucune | 79 ; 92 % ; aucune |
| Maxar, toutes les lectures, acceptées ou non : à moins de 10° ; écart médian | 92 % ; 3,0° | 90 % ; 2,8° |
| Maxar : la marge contient l'annotation | 80 % | **95 %** |
| **Vitesse**, 1 098 machines, 172 photos, 4 cœurs | 20 par seconde | **25 par seconde** |

Fichiers : `results/monde_1.6.0.json`, `maxar_1.6.0.json`, `vitesse_1.6.0.json`.

La **1.3.0** a été mesurée sous le nom de 1.3.0rc3 ; les 1.3.1 et 1.4.0 ont gardé ses réseaux. Elle réunit les deux lectures au lieu de se servir de l'ombre comme simple contrôle (1.2.0), et mesure l'inclinaison des mâts sur l'image. Elle existe avec deux jeux de réseaux : ceux du paquet d'alors, appris sur des images à licence ouverte, et les réseaux « monde » (`models/monde/`, version 1.3.0rc2), appris aussi sur une archive à usage non commercial [18]. Règles et critères ont été publiés avant de lire les tests.

| Test | | 1.2.0 | 1.3.0 | réseaux « monde » |
|---|---|---|---|---|
| **Monde entier**, 0,3-0,6 m, 40 pays, 2 664 photos de 1 235 machines [18] | erreurs franches parmi les acceptées | 4,0 % (2,0 à 7,4) | **0 %** (moins de 1,3) | **0 %** (moins de 1,1) |
| | machines acceptées | 61 % | 68 % | **77 %** |
| | lectures jugées à moins de 10° de l'annotation | 87 % sur 245 | **96 %** sur 256 | **95 %** sur 287 |
| | intervalle à 90 % : contient l'annotation | 90 % | 93 % | 87 % |
| **France**, 1,5 m, vent établi, 1 869 positions | erreurs franches parmi les acceptées | 1,6 % (0,9 à 2,6) | **0 %** (moins de 0,5 ; 0,7 en tenant compte des parcs) | 0,1 % (0,02 à 0,6) |
| | lectures acceptées | 887 | 892 | 894 |
| **Duels** : photos neuves où 1.2.0 et « monde » diffèrent de 8 à 30° | plus proche de l'annotation que la 1.2.0 | | **47 sur 51** | **50 sur 57** |
| | écart médian à l'annotation | 13,3° | **5,0°** | **4,7°** |
| **Maxar**, test principal, 54 images | médiane ; à moins de 10° | 3,2° ; **98 %** | 2,9° ; 96 % | **2,5°** ; 94 % |
| **Maxar**, visée de 27 à 39°, 45 images, angle fourni | idem | **2,7° ; 93 %** | 3,7° ; 87 % | 3,6° ; 84 % |
| Mêmes 45 images, angle de visée inconnu | idem | 8,4° ; 58 % | 3,5° ; 73 % | **3,6° ; 84 %** |
| | inversions avant/arrière | 16 % | **0 %** | **0 %** |
| **Nacelles de La Haute Borne**, 8 lectures à 1,5 m | écart médian | 2,7° | **1,7°** | **1,9°** |
| **Nacelles de SMARTEOLE**, 7 lectures à 1,5 m | écart médian | **1,9°** | 3,6° | 3,7° |
| **Lieux vides** : machine vue à tort, à 0,5 m ; à 1,5 m | sur 327 ; sur 718 | 2,1 % ; 1,1 % | 1,5 % ; **0 %** | **1,2 %** ; 0,3 % |

Erreur franche : plus de 30° d'écart, ou pas de machine. Entre parenthèses, l'intervalle à 95 %.

Deux précisions sur ces taux :

- **Les lectures d'une même image ne sont pas indépendantes.** Les 892 lectures françaises viennent de 508 machines et de 35 images seulement. Les 14 erreurs de la 1.2.0 sont groupées dans 7 images, ce qui divise à peu près par deux le nombre de lectures vraiment indépendantes : la borne honnête est **0,7 %**, pas 0,5 %. Dans l'essai mondial, les 256 lectures jugées viennent de 224 lieux : l'effet y est négligeable.
- **En France, 45 lectures sur 892 ont été regardées à l'œil** (43 lisibles, toutes justes), dont les 21 qui s'écartaient de plus de 45° du vent. Les autres sont tenues pour justes parce qu'elles s'accordent avec le vent : une fausse lecture tombée par hasard dans sa direction ne serait pas vue.

- **Adoptée par décision du responsable du projet, malgré trois critères manqués** sur huit écrits d'avance : les 99 images Maxar (91 lectures à moins de 10°, contre 95), SMARTEOLE, et 6 points de machines acceptées en plus au lieu de 10. Les réseaux « monde » manquent les deux premiers.
- **La perte ne se retrouve pas sur des images neuves.** Sur les photos de l'examen mondial prises à plus de 25° et acceptées aussi par la 1.2.0, 97 % de ses lectures jugées sont à moins de 10°, et 99 % avec les réseaux « monde », contre 84 % pour la 1.2.0. La perte Maxar vient surtout de 45 vues très obliques des Caraïbes.
- **Se passer des images fMoW coûte des machines lues, pas de la justesse** : 9 points d'acceptation, surtout en Inde (48 % au lieu de 64 %). Les deux jeux de réseaux acceptent 1 791 machines en commun, et leurs lectures y diffèrent de 0,7° en médiane.
- **L'intervalle à 90 % ne tient pas partout** : sur les images Maxar, il ne contient l'annotation que dans 80 % des cas, erreur d'annotation comprise (94 % pour la 1.2.0, ajustée en partie sur ces images). **Corrigé en 1.4.0** : la marge venait du seul écart entre machine et ombre, aveugle à une erreur commune aux deux ; dans une prise, toutes les lectures étaient décalées de 4 à 5° pour une marge de 4,1°. Avec 4° ajoutés en quadrature, réglés sur 98 lectures acceptées de 11 prises : 89 % en laissant chaque prise de côté tour à tour (82 % avant), et 94 % dans l'examen mondial, qui n'a pas servi au réglage. Lectures : `results/marges_maxar.csv`. Machines repêchées en gros plan : 14,4°, 90 % en laissant chaque lieu de côté (82 % avant). **Refait après la 1.5.0**, en séparant l'erreur de l'outil de celle de l'œil : marges de 9,5 à 11,4°, 92 % sur des photos du monde laissées de côté et 95 à 96 % contre le laser estonien ([protocole_marges.md](protocole_marges.md)).

Règles, annotations et chiffres : [protocole_monde.md](protocole_monde.md), [protocole_vent.md](protocole_vent.md), `results/monde_bilan.json`, `results/vent_1.3.0rc3.json`, `results/vent_1.3.0rc2.json`, `results/monde_duels.json`, `results/trois_versions.json`.

## Versions précédentes

Images Maxar Open Data, WorldView-2, WorldView-3 et GeoEye-1. Aucune n'a servi à l'apprentissage. Les versions 1.0 et 1.1 lisent l'azimut avec les mêmes réseaux.

| Jeu | n | Médiane | Erreur moyenne | ≤ 10° | Inversions |
|---|---|---|---|---|---|
| Ancien modèle (aérien), test principal | 54 | 6,8° | 44,0° | 57 % | 20 % |
| Version 1.0, test principal | 54 | 3,5° | 5,6° | 94 % | 2 % |
| Version 1.0, visée 27-39°, angle de visée fourni | 45 | 3,5° | 4,2° | 96 % | 0 % |
| Version 1.0, visée 27-39°, angle de visée absent | 45 | 7,8° | 43,5° | 58 % | 22 % |
| Version 1.2, test principal | 54 | 3,2° | 3,7° | 98 % | 0 % |
| Version 1.2, visée 27-39°, angle de visée fourni | 45 | 2,8° | 8,5° | 93 % | 2 % |
| Version 1.2, visée 27-39°, angle de visée absent | 45 | 8,4° | 41,3° | 58 % | 20 % |

Images IGN – ORTHO-SAT, France, parcs jamais appris. Le détail des deux tests est dans [protocole_images_reelles.md](protocole_images_reelles.md).

| Jeu | 1.1 | 1.2 |
|---|---|---|
| Machines détectées et lues à moins de 30° (119) | 88 % | **97 %** |
| Machine vue à tort sur un lieu vide, 0,5 m (327) | 13,8 % | **2,1 %** |
| Idem, 1,5 m (718) | 6,0 % | **1,1 %** |
| Lectures acceptées à 1,5 m (1 004 positions, dont des machines pas encore construites) | 34 % | **59 %** |

- Le test principal (États-Unis, Turquie, Vietnam) a été ouvert une première fois après gel de la 1.0 par un commit, puis relu une fois par version. L'angle de visée n'y était pas utilisé.
- Le jeu oblique (Jamaïque, Cuba, République dominicaine) a été annoté à l'aveugle, mais après avoir vu le modèle y échouer. C'est lui qui a révélé l'importance de l'angle de visée : à 39°, le moyeu est à 60-80 m du pied du mât.
- L'intervalle à 90 % n'en couvrait que 85 % au premier test. Pour la 1.2, il est ajusté sur 432 images annotées, Maxar, Pléiades et SPOT : la couverture est de 90,7 % quand on laisse de côté une prise de vue entière à chaque fois.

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

### Encodeur affiné : DINOv3 contre petit réseau

La comparaison ci-dessus gelait les encodeurs. Ici tout le réseau apprend, sur 8 000 images simulées, avec les mêmes augmentations et la même tête ; test sur les 132 mêmes vignettes réelles, moyenne des 8 symétries (`scripts/44_finetune_backbones.py`). Simulation régénérée : à ne pas comparer au tableau précédent.

| Réseau | Paramètres | Passages | Médiane | ≤ 10° | Inversions | Temps CPU, image seule |
|---|---|---|---|---|---|---|
| Petit réseau, de zéro (deux apprentissages) | 2,2 M | 20 | 3,0° ; 3,2° | 81 % ; 81 % | 10 % ; 8 % | 2,8 ms |
| **DINOv3 ConvNeXt-T, affiné** (deux apprentissages) | 28 M | 5 | **1,9° ; 1,9°** | **89 % ; 89 %** | 5 % ; 6 % | 27 ms |
| DINOv3 ConvNeXt-T, gelé (2 500 images) | 28 M | | 11,5° | 45 % | 23 % | |
| DINOv3 satellite ViT-L, gelé (2 500 images) | 303 M | | 29° | 30 % | 38 % | |

- **Affiné, l'encodeur pré-entraîné fait mieux** avec quatre fois moins de passages. Un second apprentissage, au tirage différent, redonne la même finesse : l'avantage n'est pas un hasard d'apprentissage. Sur les inversions, il n'est pas établi : 8 contre 11 au second apprentissage, sur 132 images.
- **Gelé, il fait moins bien**, version satellite comprise : ses descripteurs ne portent pas assez la direction fine du rotor.
- **Dans la chaîne livrée, l'avantage disparaît presque.** Sur 2 344 photos jamais vues : 2,7 points de machines acceptées en plus (il en fallait 3), même taux d'erreurs franches (2,2 % contre 2,3 %, petit tirage), même finesse. Deux critères fixés d'avance échouent : il **n'est pas livré** ([règles et résultat](protocole_dinov3.md)).
- **Licence** : DINOv3 a une licence propre à Meta, qui permet l'usage commercial sous conditions. À faire relire avant toute livraison.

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
- **Réunir la machine et son ombre vaut mieux que choisir la machine et contrôler par l'ombre** : c'est ce qui fait disparaître presque toutes les erreurs franches de la 1.2.0, dont les machines imaginaires, qui n'ont pas d'ombre.
- **Apprendre sur le monde entier fait surtout lire plus de machines** : 77 % acceptées à l'examen mondial, contre 68 % avec le même code et des réseaux qui n'ont pas vu ces images. La justesse des lectures acceptées ne change pas.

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

**La 1.3.0 est moins bonne ici** : 7 machines acceptées et justes aussi, mais 3,6° d'écart médian (3,7° avec les réseaux « monde »). Ses ombres sont toutes lues du même côté de la nacelle, à 5° environ en médiane, et tirent la lecture avec elles.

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
- **Limite** : en 2016 et 2017 le vent était presque nul (moins de 2 m/s) et les machines arrêtées. Et zéro inversion sur 16 lectures reste compatible avec un taux réel allant jusqu'à 17 % (borne à 95 %) : ce contrôle mesure la précision de l'angle, pas la rareté des inversions, évaluée ailleurs sur des centaines de machines.
- L'heure du fichier est mal étiquetée : elle est en UTC malgré un suffixe +01:00/+02:00, et marque la fin des dix minutes.

Sur les 8 lectures neuves, la 1.3.0 est à 1,7° en médiane (1,9° avec les réseaux « monde »), contre 2,7° pour la 1.2.0 relue avec l'heure de prise.

Détail : `results/scada_haute_borne_ecarts.csv`, `scripts/33_north_by_wakes.py`, `scripts/34_compare_haute_borne.py`.

À retenir : **avant de comparer, vérifier le nord des nacelles et l'horloge des SCADA.** Un écart image/capteur constant sur une machine désigne d'abord un capteur mal calé.

### Une référence physique : le relevé laser d'Out Newton

L'Environment Agency (Angleterre) publie, sous licence ouverte, des photos d'avion et des relevés laser d'une partie de la côte. Le parc d'Out Newton (5 éoliennes d'environ 47 m de rotor) a été mesuré ainsi à 13 dates, photos et laser du même jour, entre 2008 et 2023. Le laser touche les pales et la nacelle : l'azimut s'en déduit sans lire d'image. Règle publiée avant de comparer : `docs/protocole_laser.md`.

Lecture par la 1.4.0, machine seule (ni ombre, ni parc, ni vent), 55 couples photo-laser :

| Photo ramenée à | Acceptées | Écart médian | 90 % sous | Maximum | Inversions | Dans la marge annoncée à 90 % |
|---|---|---|---|---|---|---|
| **50 cm (mesure principale)** | **39** | **2,6°** | **7,7°** | **16,9°** | **1 sur 26** | **36 sur 39** |
| 20 cm | 36 | 2,5° | 7,8° | 16,7° | 1 sur 24 | 34 sur 36 |
| 80 cm | 37 | 2,3° | 10,2° | 18,7° | 1 sur 25 | 32 sur 37 |
| 50 cm, réseaux « monde » | 37 | 2,3° | 8,7° | 16,9° | 1 sur 26 | 32 sur 37 |
| 50 cm, `--close-up 1.7` | 39 | 2,6° | 7,7° | 16,9° | 1 sur 26 | 36 sur 39 |

- **Une vraie inversion acceptée** (29 septembre 2015, machine 4) : 267° lu, 89° au laser. La photo est très oblique et le mât, couché vers l'est, a été pris pour la nacelle. Regardé après coup : avec l'heure de prise, déduite ici de la direction de l'ombre, la 1.4.0 lit l'ombre et rend 88,3°. **Donner l'heure de prise n'est donc pas un détail.**
- **Les deux plus grands écarts** (16,9° et 14,7°) sont du 31 août 2023, où les passages laser s'étalent sur 55 minutes. La machine a pu tourner entre la photo et le laser ; faute d'heure pour les photos, ce n'est pas prouvé. Un autre jour, deux passages à 15 minutes d'intervalle diffèrent de 4 à 8°. L'écart mesuré additionne donc l'erreur de l'outil, celle du laser et la rotation.
- **Le laser se trompe aussi** : le 29 septembre 2015 (machine 2) et le 12 mars 2020 (machine 2), ses deux passages se contredisent. Ces lignes sont restées dans le fichier ; l'outil n'a accepté aucune des deux.
- **Limites** : un seul parc, un petit modèle, des photos d'avion, des machines non indépendantes à une même date. Une inversion sur 26 reste compatible avec un taux réel allant jusqu'à 17 % (borne à 95 %), dans ce réglage sans ombre ni parc.
- **Manque** : 28 avril 2010, dont les photos n'ont pas pu être téléchargées en entier.
- **Correction en cours de route** : le premier calcul tenait pour d'accord deux passages opposés (3 mars 2022, 307° et 123°), contre la règle écrite. Le code a été corrigé, pas la règle.

Détail : `results/laser_passages.csv`, `results/laser_lectures.csv`, `scripts/46_laser_truth.py`, `scripts/47_laser_exam.py`.

### Un parc jamais vu, de toutes tailles : Tehachapi

Troisième essai de `docs/protocole_laser.md`, règle publiée avant lecture. En croisant 82 705 éoliennes américaines avec les vols laser USGS et les photos NAIP (60 cm par pixel), un grand parc ressort : Tehachapi, Californie, 2 juillet 2022. 586 machines y ont une mesure laser valable et stable. Les réseaux du paquet n'ont jamais appris sur ce parc.

**La mesure principale prévue est vide** : aucune photo n'a été prise à moins de 10 minutes du laser. L'écart est de 1 h 30 en moyenne (de 11 minutes à plus de 4 heures), et les machines suivent le vent : à 10 ou 20 minutes d'écart, deux passages laser diffèrent déjà de 4° en médiane et de 19° une fois sur dix. Cet essai juge donc le sens et les erreurs franches, **pas la précision en degrés**.

| Longueur de pale | Machines | Acceptées, sans ombre | Inversions | Acceptées, avec ombre et heure | Inversions |
|---|---|---|---|---|---|
| moins de 15 m | 192 | 63 (33 %) | 10 | 36 (19 %) | 3 |
| 15 à 30 m | 240 | 115 (48 %) | 6 | 125 (52 %) | 1 |
| plus de 30 m | 154 | 141 (92 %) | 3 | 142 (92 %) | 3 |
| ensemble | 586 | 319 (54 %) | 19 | 303 (52 %) | 7 |

« Inversion » : plus de 90° entre la lecture et le laser, machines qui ont tourné entre-temps comprises. Écart médian : 11 à 12° sans ombre, 10° avec.

- **Sans l'ombre, les petites machines sont un vrai point faible.** À l'œil, au moins 11 des 15 inversions regardées sont des erreurs de l'outil, toutes sur des pales de 14 à 16 m : la nacelle n'y fait que quelques pixels.
- **Une parade a été essayée, et n'est pas livrée.** Envoyer en vérification, faute d'heure, les machines dont le score de présence est inférieur à 0,90 : sur 226 lectures satellite acceptées, les refusées sont fausses à 6,5 % contre 1,0 % pour les gardées, mais 13 % des bonnes lectures sont perdues, pour 10 % au plus fixés d'avance (`docs/protocole_petites.md`).
- **L'ombre les rattrape presque toutes.** Sur 9 des 10 écarts de plus de 60° de la lecture complète, regardés un par un, 4 sont des machines qui ont tourné (l'outil a raison), 1 est une erreur de la mesure laser, 2 sont des erreurs de l'outil et 2 ne peuvent pas être tranchés. Une des deux erreurs est une machine dont le rotor est sous le vent.
- **Les réseaux `models/monde` font moins bien ici** : 31 inversions pour 355 lectures, alors que des images de ce secteur figurent dans leur réserve d'apprentissage.
- **Virginie-Occidentale** (20 machines, 11 novembre 2018) : 10 lectures acceptées, à 142° du laser en médiane, mais la photo a quatre heures d'avance. À l'œil, l'outil a raison 10 fois sur 10 : le vent s'est retourné.

Ces contrôles à l'œil ont été faits par une IA (Claude), qui voyait les deux réponses. L'heure des photos est déduite des ombres, avec la hauteur donnée par le laser ; celle de Virginie a été relevée à l'œil.

**Puy-de-Dôme** (deuxième essai, 9 juillet 2022) : 10 lectures acceptées sur 10, aucune inversion (le laser juge le sens de 8 machines). Une à deux heures séparent la photo du laser, et les écarts vont jusqu'à 26° : ils ne comptent pas dans la précision. L'heure de la photo se lit mal sur les ombres en forêt.

**Reste de l'Angleterre** (deuxième essai) : presque rien à en tirer. Sur 27 couples photo-laser du même jour, 5 seulement ont une mesure laser valable selon la règle : dans les autres, le laser n'a pas ou presque pas touché la machine. Dans 3 de ces 5 cas, la photo est vide à cet endroit, et l'outil n'a rien accepté. Les 2 lectures restantes, de la même machine à deux dates, sont acceptées à 5,2° et 1,3° du laser. C'est trop peu pour en faire un chiffre. Une partie des archives n'a pas pu être téléchargée, malgré une reprise : cet essai est donc incomplet.

Détail : `results/laser_us.csv`, `results/laser_us_passages.csv`, `scripts/48_laser_us_data.py`, `scripts/49_laser_us_exam.py`.

### La précision en degrés, enfin : l'Estonie

Quatrième essai de `docs/protocole_laser.md`, règle publiée avant lecture. En Estonie, l'État photographie et mesure au laser dans le même avion. L'heure de la photo, déduite des ombres, tombe à 4 minutes de celle du laser en médiane : les deux sont bien simultanés.
Les 233 éoliennes du pays donnent 873 couples photo-laser du même jour ; le laser a assez bien touché le rotor et la nacelle dans 314 d'entre eux.

Ensemble principal (226 couples, 128 machines, 2017-2024, photo d'un seul jour à 10 minutes au plus du laser), photo ramenée à 50 cm par pixel :

| Lecture 1.4.0 | Acceptées | Écart médian | 90 % des écarts | Plus de 30° | Inversions | Sous la marge à 90 % annoncée |
|---|---|---|---|---|---|---|
| machine seule (mesure principale) | 192 (85 %) | **2,1°** (1,7 à 2,4) | 7,8° | 3 (1,6 % ; 0 à 3,6 %) | 2 | 89 % |
| avec l'ombre et l'heure | 185 (82 %) | 2,7° (2,3 à 3,2) | 7,2° | 1 | 0 | 94 % |
| réseaux « monde » | 200 (88 %) | 2,0° (1,9 à 2,5) | 7,5° | 4 | 3 | 88 % |

Entre parenthèses, l'intervalle à 95 %, calculé en retirant au hasard des carrés de 2 km. Zéro inversion sur 185 reste compatible avec un taux réel de 2 %, davantage si l'on tient compte des machines voisines.

- **La marge annoncée est juste** : 89 % des écarts tombent sous la marge prévue pour 90 %.
- **Deux vraies inversions**, regardées à l'œil : deux machines du même parc, le 11 mai 2021. Le laser montre la nacelle au nord et le rotor au sud, l'outil a lu l'inverse. Avec l'heure de la photo, il demande une vérification au lieu d'accepter.
- **Le troisième désaccord vient du laser** : trop peu de points sur la machine. C'est aussi le seul désaccord de la lecture avec ombre. Les chiffres du tableau restent ceux d'avant ce contrôle.
- **Hors de l'ensemble principal** (86 couples : photo datée de plusieurs jours, ou à plus de 10 minutes), 80 lectures acceptées, écart médian de 3,0°, 3 désaccords de plus de 30°, aucune inversion. À l'œil, deux photos semblent être d'un autre jour que le laser, et dans le troisième cas le laser n'a touché que le mât.

**Limites** : photos d'avion ramenées à 50 cm, et non images satellite. Les cas où le laser voit mal la machine sont écartés, ce qui peut favoriser les cas faciles. Quatre couples seulement ont des pales de moins de 15 m : cet essai ne dit rien des petites machines.
L'heure des photos vient des ombres, avec la hauteur et la place du mât données par le laser. Le contrôle à l'œil a été fait par une IA (Claude), qui voyait les deux réponses.

Une correction en cours de route : la mesure du laser s'arrêtait sur une erreur quand tous les points du centre étaient à la même hauteur. Corrigée avant toute lecture ; les mesures américaines sont inchangées.

Détail : `results/laser_estonie_bilan.json`, `results/laser_estonie.csv`, `results/laser_estonie_passages.csv`, `scripts/51_laser_estonia.py`. Données : Maa- ja Ruumiamet (Estonie), 2026.

### Des machines jamais vues : Espagne, Canaries, Flandre, Luxembourg, Japon

Cinquième essai de `docs/protocole_laser.md`, règle publiée avant lecture. Des relevés laser publics portent, sur chaque point, l'heure à la seconde et la couleur d'une photo prise pendant le vol : le même fichier donne l'image et la vraie
orientation. Aucune photo aérienne de ces pays n'a servi à l'apprentissage, et aucune machine de l'essai non plus. Elles ont été tirées au sort par cases de 10 km avant toute lecture, sans trier les photos.

Ensemble principal (458 couples, 458 machines, photo et laser à 10 minutes au plus), photo à 50 cm par pixel :

| Version 1.5.0, nouvelles marges | Acceptées | Écart médian | 90 % des écarts | Plus de 30° | Inversions | Sous la marge à 90 % annoncée |
|---|---|---|---|---|---|---|
| avec l'heure et l'ombre | 405 (88 %) | **2,5°** (2,1 à 3,0) | 7,5° | 3 (0,7 % ; 0,0 à 1,7) | 0 | 94 % (92 à 96) |
| machine seule, sans l'heure | 396 (86 %) | 2,7° (2,3 à 3,2) | 8,3° | 10 (2,5 % ; 1,1 à 4,0) | 7 | 93 % (90 à 95) |
| réseaux « monde », avec l'heure | 406 (89 %) | 2,8° | 7,9° | 4 | 0 | non jugée |

- **Les cinq critères fixés d'avance sont tenus.** La précision mesurée en Estonie se retrouve ailleurs, et les nouvelles marges tiennent sur des photos qui n'ont pas servi à les régler.
- **Avec l'heure, aucune erreur franche avérée** : dans les trois désaccords de plus de 30°, regardés à l'aveugle, la photo donne raison à l'outil contre le laser.
- **Sans l'heure, quatre vraies erreurs**, dont trois lectures à l'envers. Avec l'heure, l'outil demande une vérification dans ces quatre cas.
- **Les réseaux « monde » n'apportent rien ici** : autant de machines acceptées avec l'heure, moins sans.
- **La 1.5.0 fait un peu mieux que la 1.4.0, sans plus** : 10 machines acceptées de plus sur 458, à la limite de ce que le hasard donne. Pour les pales de moins de 18 m, 41 au lieu de 39 sur 48. Le grand gain vu en Californie (169 machines au lieu de 53) ne se retrouve donc pas : la 1.4.0 lisait déjà bien ces petites machines-là.

**Limites** : photos d'avion ramenées à 50 cm, et non images satellite. L'Espagne pèse 85 % des couples. Peu de petites machines (24 couples de moins de 15 m de pale). Contrôle à l'œil fait par une IA (Claude).

Détail par pays et par taille : [protocole_laser.md](protocole_laser.md#résultat--les-cinq-critères-sont-tenus). Données : IGN-CNIG (Espagne), Digitaal Vlaanderen, Luxembourg, préfecture de Shizuoka, par le [miroir de Flai](https://github.com/flai-ai/open-lidar-data)
et [Virtual Shizuoka](https://registry.opendata.aws/virtual-shizuoka/).

### L'image fait-elle mieux que la météo ?

La direction du vent donne déjà une idée de l'orientation. Comparaison sur les 594 lectures acceptées des deux essais laser ci-dessus (Estonie et machines jamais vues, 61 jours), avec la même vérité (`scripts/66_weather_alone.py`, `results/meteo_seule_bilan.json`) :

| Écart au laser | Outil | Vent d'ERA5 à 100 m, à la même heure |
|---|---|---|
| Médiane | **2,7°** | 16,2° |
| 90 % des écarts | 7,5° | 93° |
| À moins de 10° | 94 % | 33 % |
| Plus de 30° | 5 | 140 |

- **L'outil est environ six fois plus près de la vérité.** Ce n'est pas dû aux jours calmes : par vent de 4 m/s ou plus (366 lectures), 2,4° contre 15,5°.
- **Limites** : comparaison faite après coup, sans critère écrit d'avance. ERA5 est un modèle mondial, à mailles de 25 km : un mât de mesure sur place ferait mieux que lui.

### Autres mesures publiques examinées

Recherche de décembre 2026. Il faut à la fois la position de nacelle, un lieu connu et une image datée assez fine.

| Parc | Mesures de nacelle | Image libre à 1,5 m ou mieux, aux mêmes dates |
|---|---|---|
| Hill of Towie, Écosse, 21 machines [13] | oui, 2016 - avril 2026 | aucune trouvée |
| Kelmarsh, Angleterre, 6 machines [14] | oui, 2016 - 2024 | aucune : l'Agence de l'environnement n'y a que des photos de nuit de 2013 |
| Penmanshiel, Écosse, 14 machines [15] | oui, 2016 - 2024 | aucune trouvée |
| Altahullion, Irlande du Nord [16] | oui, septembre 2025 - mars 2026 | aucune trouvée |
| ACE, Bristol, 1 machine [17] | oui, depuis juillet 2026 | aucune trouvée |
| Princess Amalia, en mer, Pays-Bas, 60 machines [23] | oui, 2008 - 2017 | aucune trouvée |
| EOLOS, États-Unis, 1 machine | non, vent seulement | oui, mais le mât n'a pas de donnée ce jour-là ; lu 104°, ERA5 100° |

Écartés : lieu non publié (EDP, CARE, SDWPF, Grèce), pas de position de nacelle (Beberibe, Pedra do Sal, Aventa, Björkö), données simulées (Granada). L'archive ouverte Satellogic (2022, 1 m) ne couvre aucun de ces parcs. **Le manque est donc du côté des images, plus des mesures.**

**Des images à 50 cm existent pourtant aux bonnes dates**, sans être libres. Catalogue public de Copernicus, consulté le 26 décembre 2026 ; emprises vérifiées, images non vues :

| Parc | Image | Mesures de nacelle à cet instant |
|---|---|---|
| Kelmarsh, 6 machines | Pléiades 1A, 5 juin 2016, 11 h 16 UTC, nuages non indiqués | oui, sur les 6 (vent d'environ 4 m/s) |
| La Haute Borne, 4 machines | GeoEye-1, 3 août 2015, 10 h 34 UTC, 0 % de nuages | oui ; calage du nord déjà fait |
| La Haute Borne, 4 machines | WorldView-2, 24 août 2016, 10 h 22 UTC, 0 % de nuages | oui ; calage du nord déjà fait |

Copernicus les réserve aux services européens, autorités publiques et projets financés par l'Union. L'ESA ouvre l'archive Pléiades à la recherche non commerciale, sur dossier [24] ; cette voie n'est pas suivie, le projet étant personnel. La photo aérienne de La Haute Borne de 2018 est nette sur les quatre machines, mais les mesures publiques s'arrêtent en janvier 2018.

**Pays examinés pour leurs données publiques**, décembre 2026 :

| Pays | Ce qui est libre | Pour nous |
|---|---|---|
| **Estonie** | photos (10 à 40 cm) et laser de l'État, dans le même avion, presque chaque année | oui : quatrième essai, résultats plus haut |
| **Espagne** (22 476 éoliennes dans OpenStreetMap) | laser national 2022-2025 et photo à 25 cm ; le cahier des charges impose une prise simultanée | oui : cinquième essai. Le site de l'État est protégé contre les robots, ce que nous ne contournons pas ; le [miroir de Flai](https://github.com/flai-ai/open-lidar-data) donne les mêmes fichiers librement, photo comprise |
| **Flandre et Luxembourg** (885 et 78 éoliennes) | laser 2013-2015 et 2019, en couleurs, même miroir | oui : cinquième essai |
| **Catalogne** (840 éoliennes) | laser 2021-2023 et photo simultanée à 15 cm, licence CC BY 4.0 | oui, mais le serveur de données ne répond pas depuis notre machine de calcul |
| Royaume-Uni (ACE, Bristol) | position de nacelle d'une machine de 4,2 MW, de juillet à novembre 2026, mise à jour chaque mois | à garder : aucune image libre datée trouvée pour l'instant |
| Nouvelle-Zélande (659 éoliennes) | photos à 10-30 cm ; laser côtier pris avec des photos, publication annoncée pour 2026 | à vérifier : aucune date commune établie |
| **Japon** (2 723 éoliennes) | laser et photos de la préfecture de Shizuoka, CC BY 4.0 | oui : 53 machines dans le cinquième essai ; ailleurs, l'heure ou la photo manque |
| Afrique du Sud | photos nationales à 25 cm | non : aucun laser public trouvé |
| Uruguay | photos nationales 2017-2018 | non : modèle d'altitude à 2,5 m, trop grossier pour voir un rotor |
| Brésil, Inde, Chine, Turquie, Argentine | mesures de parcs, sans position de nacelle ou sans lieu utilisable | rien trouvé |
| Pays-Bas | satellite à 50 cm | non : réservé aux utilisateurs néerlandais, et aucun parc à terre avec capteurs publics |
| Danemark (Nørrekær Enge) | position de nacelle de 42 machines | non : petites machines anciennes, de 330 kW |
| Belgique (Norther, en mer) | position de nacelle d'une machine | aucune image trouvée |
| États-Unis (King Plains, projet AWAKEN) | position de nacelle ; photos NAIP | aucune date commune |

**Images satellite libres de droits, éoliennes comprises.** Deux archives sous licence CC BY 4.0, croisées avec les 476 093 éoliennes connues d'OpenStreetMap, le 26 décembre 2026 :

| Archive | Finesse | Éoliennes | Ce qui accompagne l'image |
|---|---|---|---|
| [Satellogic EarthView](https://registry.opendata.aws/satellogic-earthview/), juillet à décembre 2022 | 1 m | 815 machines, 3 747 vues, dont 1 943 vues de 490 machines à plus de 60 m du bord | heure à la seconde, soleil, angle de visée |
| [SpaceEye-T](https://registry.opendata.aws/st-open-data), 2025 et 2026 | 25 cm | un parc de 75 machines en République dominicaine à 5 dates de mai 2026 ; jusqu'à 29 à Baotou (Chine) à 10 dates ; quelques machines ailleurs | idem ; environ 20 Go par scène |

- **Satellogic, premier regard** : sur 600 vues tirées au sort (une par machine d'abord), 451 montrent une éolienne à l'outil et 374 sont acceptées. Sur les douze autres regardées à l'œil, aucune éolienne n'est visible : mer vide, ville, montagne, sans doute des machines construites depuis ou très petites. L'ombre et la machine s'écartent de 3,7° en médiane, et de plus de 30° dans 24 cas sur 351. Ce n'est pas une mesure de précision : aucune vérité physique n'accompagne ces images.
- **SpaceEye-T** : emprises et aperçu d'une scène vérifiés, les 75 machines y sont, une partie sous un voile de nuages. Lu ensuite à 5 dates, à 0,5 m : 322 lectures acceptées sur 374 positions, aucune à plus de 45° de la direction commune du parc ([détail et réserves](protocole_libre.md)).
- **Résultat du nouvel apprentissage** : six critères tenus sur six. 3,2 points de machines acceptées en plus dans le monde, à justesse égale, et beaucoup plus de petites machines lues. Livré dans la 1.5.0 ([protocole](protocole_libre.md)).
- **Intérêt** : apprendre sur du vrai satellite sans restriction d'usage, l'ombre servant d'étiquette, et juger l'outil sur deux satellites jamais vus.

Écartés : TinyWT (10 m, trop grossier), Umbra (radar). [Airbus Wind Turbines](https://huggingface.co/datasets/isp-uv-es/satin-airbus-wind-turbines-taco), réservé à un usage non commercial, est redevenu utilisable le 27 décembre 2026 ([règle](donnees.md#les-droits)). Inventaire : `scripts/53_open_satellite.py`, `results/satellogic_vues.csv`.

**Autre jeu annoncé** : WINSO (novembre 2026) réunit 10 962 images de 50 à 70 cm des États-Unis, du Japon et de Taïwan, éoliennes comprises, annoncées comme redistribuables. Aucun lien de téléchargement trouvé.
Elles serviraient à juger l'outil à l'œil sur du vrai satellite, pas à mesurer sa précision : elles n'ont pas de mesure physique associée.

Croisés depuis, en décembre 2026 : la Pologne, la Finlande, la Suisse, la Saxe et la Lettonie ont un laser daté, presque jamais avec une photo du même instant ; au Danemark, la photo est d'un autre moment. Inventaire complet, avec les licences : [donnees.md](donnees.md).

## Lire l'ombre : du second avis à la seconde lecture

### Versions 1.1 et 1.2 : l'ombre comme contrôle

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

### Version 1.3.0 : l'ombre comme seconde lecture

L'ombre est redressée comme si l'on regardait la machine depuis le soleil. Elle devient une vue ordinaire de la machine, que des réseaux de même taille savent lire. Les deux lectures sont ensuite réunies, chacune selon sa netteté : 94 % des lectures acceptées à l'examen mondial, et 98 % en France, s'appuient sur les deux.

- **Erreurs presque indépendantes** : quand les deux sont lisibles, elles s'écartent de 5 à 6° (écart type), et l'erreur commune à toutes les ombres d'une scène n'est que de 2°.
- **Pas d'ombre, pas de machine** : c'est ce qui écarte les fondations, les chantiers et les parcs pas encore construits, soit 11 des 14 erreurs de la 1.2.0 en France.
- **L'angle de visée devient inutile** : les moyeux d'une même scène sont tous décalés du même vecteur. La chaîne le mesure sur l'image.
- **Des étiquettes gratuites** : machine et ombre se vérifient l'une l'autre. C'est ce qui a permis d'apprendre sans annotation, en France puis dans le monde entier.
- **La limite** : quand l'une des deux est un peu fausse sans être floue, elle tire la moyenne. C'est le cas à SMARTEOLE et sur une partie des images Maxar.

## Regarder les petites machines de plus près (en option)

Les réseaux voient toutes les machines à la même échelle : une machine de 45 m de haut occupe deux fois moins de pixels qu'une de 90 m. Les 603 photos de réglage de l'essai mondial ont été relues avec un cadrage 1,7 fois plus serré, **sans réentraîner** (`scripts/43_close_up.py`).

| Acceptées | Photos | Cadrage normal | Gros plan | L'un ou l'autre |
|---|---|---|---|---|
| Inde | 40 | 21 | 35 | **36** |
| Chine | 251 | 200 | 197 | 213 |
| Ailleurs | 312 | 272 | 248 | 282 |

- **Le gain vient des petites machines** : il est net au-dessous de 60 m de haut, et le gros plan fait perdre des lectures au-dessus. Il ne peut servir que de seconde chance, quand le cadrage normal échoue.
- **Les deux cadrages s'accordent** : 1,5° d'écart médian sur 442 machines acceptées deux fois, une seule à plus de 30°.
- **La justesse des lectures ajoutées n'est pas établie** : par vent établi, 5 sur 29 s'écartent de plus de 45° du vent (1 sur 14 en Inde). C'est comparable au cadrage normal (33 sur 239), mais une partie peut être fausse.

**L'examen a démenti la moitié du gain** ([protocole](protocole_gros_plan.md)). En seconde chance, sur 2 344 photos neuves : 82 → 87 % de machines acceptées, aucune erreur franche sur 113 machines repêchées, mais 8 points de gain en Inde, et non les 32 mesurés sur ces 40 photos de réglage. Critère manqué (15 points) : l'option existe, éteinte par défaut.

En Inde, 29 des 66 machines refusées le sont parce que les réseaux n'en voient aucune. Un cadrage plus serré n'y suffit pas : il faut réentraîner.

## Chercher les machines sans liste de positions (à l'essai)

`eolien find` balaye toute l'image et ne confirme une machine que si son ombre tombe où le soleil l'impose. Mesuré une seule fois par jeu de réseaux, sur 150 images de test et 29,8 km² :

| | attendu | 1.3.0 | réseaux « monde », 1.3.0 | 1.6.0 |
|---|---|---|---|---|
| machines lues avec leur position que la recherche retrouve et confirme | au moins 90 % | 77,1 % (108 sur 140) | 77,7 % (153 sur 197) | **86,3 %** (164 sur 190) |
| fausses machines confirmées, pour 10 km² | au plus 1 | 0,3 (une seule) | 0,3 (une seule) | **2,3** (7 sur 229 confirmées) |
| vraies machines absentes de la liste publique | | 3 | 6 | 5 |

La 1.6.0 rate une machine sur sept au lieu d'une sur quatre ou cinq, mais se trompe plus souvent : ses réseaux, refaits en 1.5.0, voient plus de machines peu nettes. Les sept fausses sont toutes dans le sud de l'Inde, dans des parcs serrés : un croisement de chemins ou un coin de champ y passe pour un moyeu, et l'ombre d'un arbre le confirme par hasard. **Aucun des deux objectifs n'est tenu** : la commande sert à contrôler une liste, pas à la remplacer. Jugé à l'œil, un cas par un cas : `results/recherche_1.6.0.json`.

**Refait sur 330 autres lieux, 64,3 km²** : 90,9 % retrouvées (341 sur 375), 3,0 fausses pour 10 km² (19 sur 483). Ensemble, sur 480 lieux : 89 % retrouvées, 3,7 % de fausses parmi les machines annoncées. Cette fois, le moyeu annoncé est un croisement de chemins, un bord de route ou un bâtiment, confirmé par l'ombre d'un arbre dans 17 cas sur 19. Une règle fondée sur la hauteur des machines a été essayée, puis abandonnée : 3 fausses retirées, mais 10 vraies ([protocole](protocole_corrections.md)).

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

**Fausses alertes (1.2 ; pour la 1.3, voir le tableau du début).** Sur 300 vignettes aériennes sans éolienne tirées au hasard : une lecture acceptée à tort (aucune en 1.1) ; sur 16 autres, annotées « sans éolienne », aucune. Ces lieux ont servi de fonds à la simulation : les lieux vides français, jamais appris, sont le vrai test. Une lecture y est acceptée à tort dans 0,9 % des cas à 0,5 m et 0,6 % à 1,5 m.

## Quelle résolution acheter

73 images Maxar dégradées artificiellement, sans angle de visée, version 1.2 (mesure non refaite pour la 1.3) :

| Pas | Médiane | ≤ 10° | Acceptées | ≤ 10° parmi acceptées | Inversions parmi acceptées |
|---|---|---|---|---|---|
| 0,3 m | 3,0° | 96 % | 93 % | 96 % | 0 % |
| 0,5 m | 2,8° | 96 % | 90 % | 98 % | 0 % |
| **0,8 m** | 3,1° | 96 % | 86 % | 98 % | 0 % |
| 1,0 m | 3,2° | 92 % | 85 % | 97 % | 0 % |
| 1,5 m | 3,9° | 81 % | 74 % | 98 % | 0 % |
| 2,0 m | 5,1° | 71 % | 73 % | 91 % | 4 % |
| 3,0 m | 8,9° | 55 % | 70 % | 75 % | 0 % |

**Payer du 30 cm n'apporte rien de mesurable par rapport à 50-80 cm.** À 1,5 m, la méthode marche encore, avec plus de rejets : un quart ici, un cinquième sur de vraies images SPOT de 2023 à 2025 (1.2.0). Les 41 % annoncés auparavant, toutes années confondues, comptaient des machines pas encore construites ([blocages.md](blocages.md)). À partir de 2 m, le modèle se trompe parfois avec assurance : à éviter. C'est une borne optimiste, car la dégradation ne reproduit pas l'optique d'un autre capteur.

## Coûts

| Poste | Ordre de grandeur |
|---|---|
| Simulation et entraînement | 1.2.0 : environ 2 h 30 sur 4 cœurs, téléchargement compris ; la suite, réseaux « monde » compris : environ 4 h de plus |
| Lecture, ombre comprise | environ 25 éoliennes/s sur 4 cœurs (1.6.0 ; 1 098 machines en 45 s), soit 1 million en 11 h |
| Images | Pléiades Neo 30 cm en archive à partir de 22,50 $/km² [2], minimum de 5 à 25 km² selon le revendeur [2][3], soit 110 à 560 $ par scène |

SPOT (1,5 m) est moins cher au km², mais son minimum d'archive serait de 100 km² [4] ; je n'ai pas de prix fiable.

## Limites

- **Peu de vérité terrain sur satellite** : deux parcs français et 24 lectures de capteurs, presque toujours machines à l'arrêt ou vent faible. Les mesures laser (Estonie, Espagne surtout) portent sur des photos d'avion. Tout le reste est annoté par Claude, à l'aveugle (répétabilité 1,8° en médiane sur les images fines) : une partie des 3 à 4° d'écart vient donc de l'annotation.
- **Une erreur franche reste possible** : une sur 322 lectures jugées dans l'examen des 40 pays, ce qui est compatible avec un taux réel de 1 %. Un mât dont le rotor n'est pas encore monté, pales au sol, peut être lu comme une éolienne complète.
- **Petites machines à mât en treillis, images floues** : en Inde, 28 % des machines ne sont pas acceptées dans l'examen de la 1.5.0, 36 % dans celui des 40 pays, et le contrôle à l'œil y est moins sûr aussi.
- **Sans heure de prise, pas d'ombre** : la machine est lue seule, avec moins de lectures acceptées et plus d'erreurs. Soleil trop bas, neige, forêt ou relief : même effet.
- **Capteurs vérifiés** : WorldView-2 et 3, GeoEye-1, SPOT, et un peu QuickBird (80 images). Pléiades : six lectures face à des capteurs, 8,4° d'écart médian, critère manqué ([solutions.md](solutions.md#contre-des-capteurs--manqué)). Les autres restent à vérifier.
- **Positions supposées connues**, à une trentaine de mètres près. La recherche sans liste est à l'essai.
- **L'azimut du rotor n'est pas le désalignement au vent.** Une machine en marche s'écarte de ses voisines d'une dizaine de degrés sans défaut. Pour voir un défaut de 5°, il faut une vingtaine de dates pour une machine suivie seule, et 40 à 60 quand on surveille tout un parc sans fausse alerte (`eolien offsets`). Mesuré depuis sur de vraies séries de dates : 10 à 15° ressortent, 5° restent cachés ([solutions.md](solutions.md)).
- **Réseaux « monde »** : une partie de leurs images d'apprentissage ne peut être copiée que pour un usage non commercial [18]. À réserver à cet usage.

## Suite proposée

Rien ici ne demande d'acheter une image. Liste complète et ordre : [`PASSATION.md`](../PASSATION.md).

1. **Prouver un défaut d'alignement** avec des photos refaites chaque année ou un satellite gratuit ([solutions.md](solutions.md)).
2. **Apprendre sur du vrai satellite fin.** Fait en partie avec la 1.5.0, sur des images à 1 m. Il reste 1 179 vues datées à 75 cm ou mieux, gratuites pour un usage non commercial, ce que le projet accepte ([donnees.md](donnees.md)). Les réseaux obtenus porteraient la mention « non commercial ».
3. **Rendre la recherche sans liste utilisable seule** : abaisser le seuil de confirmation là où l'ombre est cachée, et mesurer sur les 1 123 lieux de test que la commande n'a pas encore lus.
4. **Comparer à des capteurs sur satellite, machines en marche** : essayé avec les images gratuites de l'IGN, à La Haute Borne : dix lectures à 0,5 m, critères manqués ([solutions.md](solutions.md#contre-des-capteurs--manqué)). Il faudrait d'autres dates, par vent plus fort : archives du CNES, fermées aux particuliers, ou images payantes.

## Travaux voisins

Deux posters WindEurope 2025 utilisent de l'imagerie à 1 m ou mieux pour recaler l'azimut des nacelles, l'un validé sur 10 éoliennes et 3 sites [9][10]. Je n'ai trouvé ni chiffre de précision ni jeu de données public pour cette tâche.

Relevé d'articles récents, décembre 2026 : aucun ne lit l'orientation d'une éolienne sur une image satellite optique, et aucun modèle public ne le fait. Les plus utiles :

- Orient Anything V2 [19] apprend l'orientation d'objets sur des images de synthèse, avec une cible qui admet plusieurs réponses quand l'objet est symétrique. C'est notre recette ; sa cible permettrait de répondre « axe sûr, sens inconnu ».
- Un article de 2025 lit le lacet d'éoliennes sur photos de drone, avec un détecteur appris sur images de synthèse [20].
- La marge d'erreur, trop étroite sur Maxar avant décembre 2026, relevait de la prédiction conforme sous changement de domaine [21].
- Le décalage de prise entre bandes de couleur révèle le mouvement [22] : le sens de rotation des pales trancherait entre l'avant et l'arrière. Non testé à cette résolution.

Ajouts du 29 décembre 2026 :

- **Voir si une éolienne tourne** : une équipe allemande et finlandaise le lit sur Sentinel-2, à 10 m, grâce à ce même décalage [25], et publie ses images étiquetées [26]. Elle annonce 99,4 % de réussite, mais entre « éolienne qui tourne » et « pas d'éolienne » : elle n'avait que 110 machines arrêtées. Nous l'avons essayé face à la production danoise ([essai 43](protocole_solutions.md#essai-43-résultat--manqué-de-peu-mais-leffet-est-là)), puis face à de vrais capteurs, minute par minute ([essai 44](protocole_solutions.md#essai-44-résultat--on-voit-si-elle-tourne-mais-trop-de-fausses-alertes-dans-un-parc)).
- **Notre idée n'est pas nouvelle** : Equinor, la compagnie pétrolière norvégienne, a déposé en 2017 une demande de brevet pour repérer par satellite les éoliennes mal alignées en les comparant à leur parc [27]. Google Patents indique une demande britannique retirée et une demande internationale éteinte. **À vérifier auprès d'un juriste avant tout usage commercial.** Aucun chiffre de précision n'y a été trouvé, seulement un exemple sur sept machines.
- **Avant et arrière confondus** : le même problème existe pour les bateaux. Une méthode apprend un point « proue » en plus de l'axe [28]. L'outil a déjà un réseau qui trouve le moyeu, et lit l'angle centré dessus. Ce qui n'a pas été essayé : apprendre un second point, l'arrière de la nacelle.
- **Radar** : Sentinel-1 suit les parcs en mer depuis 2016 [29], de jour comme de nuit. Aucune lecture de l'orientation trouvée.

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
18. [Functional Map of the World (fMoW)](https://github.com/fMoW/dataset), images Maxar RVB de 2002 à 2017. [Licence](https://github.com/fMoW/dataset/blob/master/LICENSE), articles 1a et 2a. Images non redistribuées ici
19. [Orient Anything V2](https://arxiv.org/abs/2601.05573), janvier 2026
20. [Wind Turbine Feature Detection Using Deep Learning and Synthetic Data](https://arxiv.org/abs/2507.21611)
21. [KMM-CP, prédiction conforme sous changement de domaine](https://arxiv.org/abs/2603.26415)
22. [Vitesse mesurée par le décalage entre bandes](https://arxiv.org/abs/2406.13710)
23. [Princess Amalia offshore wind farm](https://offshorewind-measurements.tno.nl/en/measurement-locations/princess-amalia-offshore-wind-farm/), Eneco et TNO, CC BY 4.0
24. [ESA, Pléiades full archive and tasking](https://earth.esa.int/eogateway/catalog/pleiades-full-archive-and-tasking)
25. [Detection of wind turbine motion between satellite bands](https://dl.gi.de/bitstreams/3fb4a95e-8c19-4d2c-9652-d51770859c27/download), EnviroInfo 2023, lu en entier
26. [Sentinel-2 Wind Turbine Images with Spin and Spin Quality Labels](https://zenodo.org/record/7867981), CC BY 4.0
27. [WO2019103621A1, Wind turbine blade orientation detection](https://patents.google.com/patent/WO2019103621A1/en), Equinor ASA
28. [CHPDet, point de proue pour les bateaux](https://arxiv.org/abs/2101.11189)
29. [Global Offshore Wind Infrastructure, séries Sentinel-1](https://arxiv.org/abs/2604.20822)

# Orientation des éoliennes par imagerie : étude des approches

## Recommandation

**Un petit réseau entraîné sur des éoliennes simulées, affiné avec une centaine d'images réelles, sur de l'imagerie à 1,5 m ou mieux.**
Il est le plus précis des options mesurées et il s'entraîne en une demi-heure sur 4 cœurs, sans GPU.

Le poste de coût dominant est l'image, pas le modèle. D'où deux leviers prioritaires : acheter la résolution juste suffisante, et rejeter les images où le modèle doute.

**JEPA : mesure en cours** avec les poids officiels I-JEPA ViT-H (`scripts/07_probe_frozen.py`) ; voir la section dédiée.

## Pourquoi l'angle est lisible

- Dans une image orthorectifiée, un vecteur horizontal garde son azimut quel que soit l'angle de visée. La nacelle se lit donc directement comme un angle.
- Les pales dessinent une ligne perpendiculaire à cet axe. Elles donnent l'axe avec précision, mais **pas le sens** : seule la position de la nacelle derrière le rotor lève l'ambiguïté de 180°.
- Cette ambiguïté est la vraie difficulté du problème. Elle explique presque toute l'erreur moyenne, et le choix de la tête du réseau.

## Approches mesurées

Jeu de test réel vierge : 41 images, campagnes et parcs variés, ouvert après gel des modèles. Trois de ces machines figurent aussi dans le jeu de développement, sur une autre date.

| Approche | Médiane | MAE | ≤ 10° | Inversions | Entraînement | Inférence CPU |
|---|---|---|---|---|---|---|
| Géométrique (segmentation + profils projetés) | 14,2° | 56,7° | 46 % | 29 % | aucun | 12 ms |
| CNN, simulation seule, v1 | 2,8° | 20,9° | 78 % | 10 % | 12 min | 26 ms |
| CNN, simulation enrichie, v2 | 2,4° | 20,7° | 83 % | 10 % | + 9 min | 26 ms |
| **CNN, v2 + 91 images réelles, v3** | **2,3°** | **12,6°** | **85 %** | **5 %** | + 3 min | 26 ms |
| v3, confiance ≥ 0,6 (90 % des images) | 1,8° | 3,3° | 95 % | 0 % | | |

CNN : 2,2 M de paramètres, vignette de 128 px à 0,8 m, moyenne sur 8 symétries (3,3 ms par passe). Durées sur 4 vCPU.

Avec 41 images, les écarts entre v1, v2 et v3 restent dans la marge d'erreur ; l'écart avec la méthode géométrique, lui, est net. Intervalles à 95 % dans `results/final.json`.

### Ce que les essais ont appris

- **Classer l'angle, ne pas régresser (sin, cos).** À réseau et données identiques, la régression reste à 65-90° de médiane sur simulation après 4 à 6 époques (deux pas d'apprentissage essayés), alors que 72 classes de 5° sont à 3,2° après 5 époques et 1,3° après 10. Face à deux réponses opposées plausibles, la régression fait la moyenne et s'annule. Une étude de 2026 sur l'angle de rotation d'images trouve aussi la classification la plus précise sur les réseaux adaptés [1].
- **La simulation suffit pour l'axe.** Sans une seule image réelle annotée, la médiane est déjà de 2,8°.
- **Les images réelles servent surtout au sens.** Les inversions restantes viennent de formes de nacelle mal couvertes par la simulation (Siemens effilées, Enercon ovoïdes).
- **La confiance aide, sans garantir.** Sur le test, les 2 inversions de v3 ont une confiance inférieure à 0,6. Mais 0 inversion sur 37 images confiantes reste compatible avec un taux réel d'environ 8 %, et v2 garde 7 % d'inversions parmi ses images confiantes sur les 132 images annotées.

## Quelle résolution acheter

Images de test dégradées puis réévaluées avec le modèle v3 :

| Pas | Capteur type | Médiane | ≤ 10° | Images confiantes |
|---|---|---|---|---|
| ≤ 0,8 m | WorldView, Pléiades | 2,3° | 85 % | 90 % |
| **1,5 m** | **SPOT 6/7** | **2,9°** | **90 %** | **85 %** |
| 3 m | PlanetScope | 6,2° | 66 % | 51 % |
| 5 m | | 35° | 29 % | 2 % |
| 10 m | Sentinel-2 | 98° (hasard) | 5 % | 0 % |

C'est une **borne optimiste** : la dégradation ne reproduit ni l'optique réelle du capteur, ni l'atmosphère, ni le bougé des pales. Le modèle n'a pas été entraîné au-delà d'environ 3 m, donc les lignes 5 m et 10 m mesurent ce modèle, pas une limite physique. Un essai sur une vraie image SPOT est nécessaire avant tout achat en volume.

**Ordre de grandeur des prix** : Pléiades Neo 30 cm en archive à partir de 22,50 $/km² [2], avec un minimum de commande de 5 à 25 km² selon le revendeur [2][3], soit environ 110 à 560 $ par scène. SPOT est moins cher au km², mais son minimum d'archive serait de 100 km² [4] ; je n'ai pas de prix fiable.

## JEPA et modèles de fondation

| Famille | Atout | Risque pour cette tâche |
|---|---|---|
| **I-JEPA** (ViT-H) | prédit des représentations sans augmentations artisanales ; annoncé meilleur que DINO et iBOT en comptage et profondeur sur Clevr [5] | 630 M de paramètres pour lire un angle ; aucun résultat publié trouvé en régression d'angle |
| **LEPA** | JEPA satellite dont le prédicteur est conditionné par la rotation : l'idée la plus proche du besoin [6] | recherche récente ; poids non vérifiés |
| **DINOv3 satellite** | pré-entraîné sur 493 M d'images Maxar à 0,6 m [7], notre domaine exact | licence spécifique à faire relire |
| **DINOv2** | licence Apache 2.0, version légère (22 M) | pré-entraîné sur photos ordinaires |

Deux points de prudence :

- Une étude comparative de 2026 conclut que le pré-entraînement satellite n'est **pas** un gage de qualité : il aide trois encodeurs et en dégrade deux [8].
- Ces modèles brillent quand les étiquettes manquent. Ici, la simulation en fournit à volonté, ce qui réduit leur avantage.

**Hypothèse à tester** : à précision égale, ils coûteraient 10 à 300 fois plus de paramètres. Leur intérêt serait plutôt la robustesse à des paysages nouveaux et la réduction des inversions. Ils passeront le même test que le CNN.

## Validation par le vent, sans annotation

Une éolienne en marche fait face au vent. Seules deux campagnes ont été volées en un jour, ce qui permet la comparaison avec ERA5 à 100 m :

| Vol | Machines retenues | Azimut moyen estimé | Vent ERA5 | Écart |
|---|---|---|---|---|
| 1ᵉʳ mars 2022 | 19 / 30 | 113° | 117° (3,0 m/s) | 4° |
| 9 décembre 2018 | 20 / 31 | 283° | 299° (3,2 m/s) | 16° |

Le vent était faible, proche du seuil de démarrage, donc certaines machines pouvaient être arrêtées. Les campagnes de plusieurs jours (2015, 2019) ne permettent pas de conclure. Avec des images satellite, dont l'heure est connue à la seconde, ce contrôle deviendra bien plus fort.

## Limites

- **Images aériennes, pas satellite.** Le pas est comparable, mais ni l'optique, ni l'angle de visée, ni l'atmosphère ne le sont. C'est la première chose à vérifier.
- **Annotation par Claude, pas par un expert.** Répétabilité mesurée en aveugle : 1,8° de médiane, 2,6° en moyenne, jusqu'à 13° sur les nacelles ovoïdes, aucune inversion.
- **Un seul pays** (Nouvelle-Zélande), quelques modèles de machines.
- **Position supposée connue.** La détection des éoliennes n'est pas traitée. Le moyeu doit rester dans le cadre de 102 m, ce qui échoue parfois pour les très hautes machines vues de biais.
- **Rejet des images sans éolienne** : non évalué. Seize vignettes négatives sont déjà étiquetées pour cela.

## Suite proposée

1. Mesurer I-JEPA, DINOv2 et DINOv3 satellite avec le protocole prêt.
2. Tester sur quelques vraies images satellite d'un parc dont on possède l'azimut SCADA : c'est la seule vérité terrain indiscutable.
3. Lever les inversions par le consensus du parc et le vent ERA5 à l'heure de prise de vue.
4. Ajouter une seconde passe à 0,4 m centrée sur le moyeu, pour l'imagerie à très haute résolution.

## Travaux voisins

Deux posters WindEurope 2025 utilisent de l'imagerie à 1 m ou mieux pour recaler l'azimut des nacelles, l'un validé sur 10 éoliennes et 3 sites [9][10]. Je n'ai trouvé ni chiffre de précision ni jeu de données public pour cette tâche.

## Références

Consultées par leurs résumés ou extraits de recherche, pas en texte intégral : à relire avant toute citation.

1. [Image Rotation Angle Estimation: Comparing Circular-Aware Methods](https://arxiv.org/abs/2603.25351)
2. [Land Info, tarifs](https://landinfo.com/satellite-imagery-pricing/) et [Apollo Mapping, Pléiades Neo](https://apollomapping.com/pleiades-neo-satellite)
3. [SkyWatch, Airbus](https://skywatch.com/geospatial-data-providers/airbus/)
4. [CZDTS, référentiel d'achat EO](https://czdts.com/eo)
5. [I-JEPA](https://arxiv.org/pdf/2301.08243)
6. [LEPA](https://arxiv.org/html/2603.07246)
7. [DINOv3 ViT-L SAT-493M](https://huggingface.co/facebook/dinov3-vitl16-pretrain-sat493m)
8. [Satellite Pretraining Is Not One Thing](https://arxiv.org/html/2611.13849v1)
9. [WindEurope Technology Workshop 2025, PO017](https://windeurope.org/tech2025/programme/posters/PO017/)
10. [WindEurope Annual Event 2025, PO195](https://windeurope.org/annual2025/conference/posters/PO195/)

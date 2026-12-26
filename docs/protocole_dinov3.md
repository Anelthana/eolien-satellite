# DINOv3 dans la chaîne complète : protocole

Écrit et publié avant l'apprentissage du réseau candidat et avant toute lecture des photos d'examen par ce réseau.

## Pourquoi

Sur 132 vignettes aériennes, un encodeur DINOv3 affiné lit l'azimut mieux que le petit réseau ([étude](etude.md), « Encodeur affiné »). La chaîne livrée lit
en deux étages, avec l'ombre et de vraies images : une partie de l'avantage peut y être déjà acquise. On le mesure ici.

## La candidate

La 1.4.0, où **un seul réseau change** : `yaw`, qui lit l'azimut de la machine. Il devient un DINOv3 ConvNeXt-T (28 M de paramètres au lieu de 2,2 M), affiné sur
la simulation, les photos aériennes LINZ et des images IGN étiquetées sans annotation. **Aucune image fMoW ni Maxar** ne sert à l'apprentissage.
Localisation, ombre et règles de la chaîne sont inchangées.

Se règlent sur les seules parts de réglage (France, et 603 photos du monde) : la durée d'apprentissage, une température sur les probabilités, les intervalles.
Une seule candidate passe l'examen.

## Mesure

Comparaison à la 1.4.0 sans option, sur les mêmes fichiers.

1. **Photos** : les 2 344 de l'examen du gros plan ([protocole](protocole_gros_plan.md)). Les réseaux du paquet et la candidate ne les ont jamais vues. Les
   lectures de la 1.4.0 y sont déjà connues, et 153 cas déjà annotés : la candidate ne sera pas modifiée d'après elles.
2. **Cas à juger, à l'aveugle** : ceux où les deux versions diffèrent de plus de 30°, ceux que la candidate accepte loin d'un vent établi (plus de 45°), et
   120 tirés au sort parmi ses lectures acceptées. Au-delà de 200 cas, un tirage au sort dans chaque groupe, dont le taux est pondéré.
3. **Finesse** : 60 cas tirés au sort parmi ceux où les deux versions acceptent et diffèrent de 8 à 30°, annotés à l'aveugle. On compte laquelle est la plus proche.
4. **Non-régression** : banc France, et 15 lectures contre capteurs.
5. **Vitesse** : machines par seconde sur 4 cœurs, ombre comprise.

Erreur franche : plus de 30° d'écart à l'annotation, ou pas d'éolienne. Annotations faites par une IA (Claude), pas par un expert.

## Critères

1. **Justesse** : au plus 1 % d'erreurs franches parmi les lectures acceptées, et pas plus que la 1.4.0.
2. **Un vrai gain**, l'un des deux suffit : 3 points de machines acceptées en plus, ou la plus proche de l'annotation dans au moins 65 % des cas du point 3.
3. **France** : au plus 1 erreur franche connue, et au moins 880 lectures acceptées (892 aujourd'hui).
4. **Capteurs** : écart médian d'au plus 1° de plus que la 1.4.0, dans chacun des deux parcs.
5. **Vitesse** : au moins 2 machines par seconde (19 aujourd'hui).

Si l'un manque, la candidate n'est pas livrée et le résultat est publié tel quel. S'ils sont tous tenus, elle est proposée **en option**, jamais par défaut avant
qu'un juriste ait relu la licence de DINOv3 (propre à Meta).

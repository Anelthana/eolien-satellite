# Essai contre un relevé laser : règle fixée avant de comparer

Écrit le 26 décembre 2026, avant d'avoir fait lire une seule de ces photos à l'outil.

## Pourquoi

Presque tous nos examens comparent l'outil à des lectures faites à l'œil sur la même image. Ici, la référence est une mesure physique : un relevé laser par avion, qui touche les pales et la nacelle. Il est gratuit, comme les photos.

## Données

Environment Agency (Angleterre), Open Government Licence, dalle `TA3520`, parc d'Out Newton : 5 éoliennes d'environ 47 m de rotor. On garde les dates où photos et points laser portent **exactement le même jour**.

## Mesure laser (`scripts/46_laser_truth.py`)

- Points à plus de 30 m du sol, à moins de 40 m de la machine, séparés par passage de l'avion.
- Un gabarit en T (disque du rotor vu de dessus, et nacelle derrière lui) est ajusté à ces points. Il donne l'azimut de la nacelle vers le rotor.
- Passage gardé : au moins 25 points et 65 % des points expliqués. Avant et arrière ne sont jugés que si le gabarit retourné explique au moins 20 points de pourcentage de moins, et si les passages du jour sont d'accord entre eux.
- Plusieurs passages le même jour : moyenne. L'écart entre eux est publié, car la machine a pu tourner.

La méthode a été mise au point sur les points laser et sur un coup d'œil aux photos du 6 novembre 2014 (le rotor est bien du côté annoncé), sans aucune lecture de l'outil. Elle ne change plus.

## Lecture par l'outil

- Version 1.4.0, réseaux du paquet, aucun réglage adapté à ces photos.
- **Mesure principale** : photos ramenées à 50 cm par pixel, comme un satellite très fin. Machine seule : ni ombre (heure des photos inconnue), ni parc, ni vent (`--image-only --no-shadow`).
- À titre d'information : 20 cm et 80 cm par pixel, `models/monde`, et l'option `--close-up 1.7`.
- Chaque machine est une scène à part, car sur une photo d'avion les mâts ne penchent pas tous du même côté.

## Ce qui sera publié, quel que soit le résultat

Machines lisibles, machines acceptées, écart médian et à 90 % entre l'outil et le laser (axe, modulo 180°), inversions avant/arrière, chaque ligne dans un fichier.

## Limites connues d'avance

Un seul parc, un seul modèle d'éolienne, petite. Photos d'avion et non de satellite. L'heure des photos n'est pas donnée : photo et laser peuvent être séparés de quelques minutes ou plus, pendant lesquelles la machine tourne. Cet écart s'ajoute à l'erreur de l'outil. Les machines d'une même date ne sont pas indépendantes.

# Second essai : d'autres parcs, règle fixée avant de comparer

Écrit le 26 décembre 2026, avant d'avoir fait lire à l'outil une seule photo de ces parcs.

## Quels parcs

- **France** : les 9 570 éoliennes couvertes par le LiDAR HD de l'IGN ont été croisées avec les dates de vol de la BD ORTHO. Dix machines du Puy-de-Dôme ont des points laser et une photo du même jour, le 9 juillet 2022.
- **Angleterre** : les 9 216 éoliennes connues d'OpenStreetMap ont été croisées avec le catalogue de l'Environment Agency. On garde **toutes** les machines, hors Out Newton, qui ont des points laser et une photo du même jour, sans trier sur l'aspect des photos. Machine à moins de 35 m du sol, ou moins de 25 points au-dessus de cette hauteur : écartée.

## Mesure laser

Même principe que le premier essai, avec deux changements, réglés sur les seuls points laser des dix machines françaises, sans lecture de l'outil :

- trois tailles de gabarit, de la petite machine à la grande ;
- l'inclinaison du rotor vers l'arrière (1 à 9°) est ajustée avec les hauteurs. Sans elle, une pale de grande machine paraît tournée quand on la voit de dessus.

Contrôle : deux passages à moins d'une minute l'un de l'autre s'accordent à 1,0° en médiane (12 couples), contre 2,9° sans l'inclinaison. Passage gardé et sens jugé : mêmes seuils que le premier essai (65 % des points expliqués ; 20 points d'écart avec le gabarit retourné ; passages du jour d'accord).

## Lecture

Version 1.4.0, réseaux du paquet. **Mesure principale** : 50 cm par pixel, machine seule, comme au premier essai. En France, l'heure des photos se déduit des ombres (vers 15 h 00 UTC pour le parc ouest, 15 h 40 pour le parc est) : la lecture avec l'ombre est donnée en plus.

## Référence quand la photo et le laser ne sont pas simultanés

- **Angleterre** : moyenne des passages du jour, comme au premier essai.
- **France, parc ouest** : interpolation entre les passages de 13 h 47 et 17 h 43 UTC, entre lesquels les machines ont tourné de 10 à 40°. **Parc est** : seul passage, 17 h 44, deux heures après la photo. Ces dix machines servent donc à juger **le sens** ; leur écart d'angle est publié, mais n'entre pas dans la précision.

## Ce qui sera publié

Comme au premier essai, parc par parc puis tous parcs réunis (Out Newton compris et à part). Les machines d'un même parc et d'une même date ne sont pas indépendantes : l'écart médian est aussi donné avec un poids égal par parc et par date.

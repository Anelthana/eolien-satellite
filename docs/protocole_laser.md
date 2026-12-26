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

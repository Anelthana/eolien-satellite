# La Haute Borne, seconde comparaison : règle fixée avant d'ouvrir les capteurs

Écrit et publié le 24 décembre 2026, avant de lire la moindre position de nacelle de 2016 ou de 2017.

**Pourquoi recommencer.** La première comparaison (2014-2015) était non concluante : nacelles mal calées au nord, deux ans de
mesures seulement. Une copie publique plus longue, du 1er janvier 2013 au 12 janvier 2018, a été trouvée dans le dépôt GitHub
`travisdesell/exact` (données ouvertes d'Engie). Elle couvre deux scènes SPOT 6 jamais comparées, datées à la seconde par l'IGN.

**Lectures figées.** `results/scada_haute_borne_lectures_1.2.0.csv` : version 1.2.0 livrée, chaîne complète, réglages par défaut,
heure de prise fournie. Les 16 lectures (4 scènes × 4 machines) sont acceptées. Scènes neuves : 17 mars 2016 et 21 juin 2017.
Celles de 2014 et 2015 sont refaites pour information : leurs mesures ont déjà été vues.

**Nacelle de référence.** Colonne `Ya_avg`, moyenne circulaire des deux enregistrements de 10 minutes qui encadrent la prise.
L'heure écrite est prise comme UTC, ce qu'avaient montré les années 2014-2015 ; c'est à revérifier sur 2016 et 2017 contre ERA5.

**Recalage du nord**, machine par machine, sans utiliser les images :

1. *Par les sillages (référence principale)* : quand une machine en masque une autre, la puissance de la seconde chute quand la
   première regarde exactement dans l'axe des deux. Cet axe est connu par les coordonnées ; l'écart avec la nacelle est l'erreur
   de nord. Retenu si l'incertitude (rééchantillonnage par jours) ne dépasse pas 3°.
2. *Par ERA5* : écart médian entre nacelle et vent à 100 m au-dessus de 6 m/s, dans les 45 jours autour de la prise. Sert de
   référence si les sillages ne tranchent pas, et à repérer un changement de calage au cours du temps.

**Ce qui sera publié, quel que soit le résultat** : l'écart de chaque lecture, brut et recalé, avec les deux méthodes ; le nombre
d'inversions (écart de plus de 90°) ; la médiane et le maximum sur les huit lectures neuves. Une machine qui a tourné de plus de
15° entre les deux enregistrements est signalée, pas retirée.

**Précision ajoutée avant l'ouverture.** Machine par machine, les creux de sillage se superposent (les quatre mâts sont presque
alignés). Le recalage se fait donc avec un modèle de sillage de tout le parc (`scripts/33_north_by_wakes.py`), sur la période de
calage stable qui contient chaque scène. Résultat figé dans `results/scada_haute_borne_nord.json` : décalages de −9,5° à −31,5°,
incertitude de 0,4 à 1,5°. Horloge revérifiée sur 2016-2017 contre ERA5 : l'heure écrite est de l'UTC, à 10 minutes près.

## Résultat

Ouvert après le commit `c8a3563`, sans rien changer aux lectures ni au calage.

| Scène | Machine | Lu | Nacelle recalée | Écart | Écart avec le calage ERA5 | Écart brut |
|---|---|---|---|---|---|---|
| 17 mars 2016 | R80711 | 70,9° | 73,4° | −2,5° | 4,6° | 10,5° |
| | R80790 | 67,5° | 68,8° | −1,3° | 3,1° | 8,2° |
| | R80721 | 68,0° | 72,6° | −4,6° | −0,3° | 14,4° |
| | R80736 | 81,8° | 81,5° | 0,3° | 3,6° | 22,3° |
| 21 juin 2017 | R80711 | 88,3° | 87,7° | 0,6° | 4,9° | 19,1° |
| | R80790 | 78,7° | 74,5° | 4,2° | 5,7° | 17,2° |
| | R80721 | 66,5° | 61,1° | 5,4° | 8,8° | 33,4° |
| | R80736 | 60,4° | 63,4° | −3,0° | 1,6° | 25,0° |

**Huit lectures neuves : médiane 2,8°, maximum 5,4°, aucune inversion.** R80721 commençait à pivoter en 2017 (19° sur dix minutes).

Scènes de 2014 et 2015, déjà vues : quatre machines immobiles entre 5,0° et 7,4°, quatre en rotation entre 16° et 38° de la moyenne
sur dix minutes, mais dans l'arc balayé. Photos aériennes de 2014 (heure tirée de l'ombre, à quelques minutes près) : 6,3°, 1,5°,
−11,4° et 13,1°, trois des quatre machines pivotant de 32 à 52° à ce moment-là.

Non exploité : les scènes SPOT de 2018 à 2020 et la photo aérienne de 2018 sont lisibles (16 lectures), mais les mesures
s'arrêtent le 12 janvier 2018 malgré un fichier nommé « 2017-2020 ». Les vues Pléiades de 2013 et 2014 n'avaient pas
de date connue. Elle a été retrouvée depuis, et ces vues ont été lues : [essai 11](protocole_solutions.md).

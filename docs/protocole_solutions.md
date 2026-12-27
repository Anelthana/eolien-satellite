# Solutions aux points 1 et 2 : protocole

Écrit et publié le 27 décembre 2026, avant de lire les parcs ci-dessous. Étude de faisabilité : l'outil livré ne change pas.

## L'idée à vérifier

[`blocages.md`](blocages.md) dit qu'il faut des dizaines de dates par machine pour trouver un défaut d'alignement, et que les images fines gratuites n'en donnent que 1 à 4.

**Des satellites moins fins repassent bien plus souvent, et gratuitement** : Sentinel-2 (10 m, monde entier), VENµS (5 m, 39 zones, 2017 à 2024), CBERS-4A (2 m, surtout l'Amérique du Sud). Une seule de leurs images dit
peu de chose. Des dizaines, sur la même machine, peuvent suffire.

- **Sentinel-2 et VENµS** : l'outil livré ne lit pas ces images. Un autre lecteur calcule l'ombre que ferait la machine pour chaque orientation, et garde celle qui explique le mieux l'image, une fois le fond du terrain retiré.
- **CBERS-4A** : l'outil livré (1.5.1), sans rien changer d'autre que sa limite de finesse, portée de 1,6 à 2,5 m.

On compare ensuite chaque machine à son propre parc, sur toutes les dates : c'est son **écart persistant**.

## Déjà regardé, donc hors jugement

| Parc | Satellite | Rôle |
|---|---|---|
| Klim (Danemark) | Sentinel-2 | réglage |
| Oklahoma (site ARM), 22 machines | VENµS, puis Sentinel-2 | réglage de VENµS |
| La Haute Borne (France), contre les capteurs de nacelle | Sentinel-2 | **échec** : pas mieux que le hasard |
| Penmanshiel (Écosse) | Sentinel-2 | **échec** : direction du parc souvent fausse |
| Un parc du désert d'Atacama (−68,96 ; −22,89), 11 machines | CBERS-4A, Sentinel-2 | mise au point de la chaîne |

Ces échecs seront publiés avec le reste.

## Essai 1 : sept parcs VENµS jamais lus

Règle : au moins 8 machines dans un carré de 4 km et au moins 40 dates à 2 % de nuages au plus. Sept zones y répondent, hors Oklahoma : ES-IC3XG (Portugal), DUOLUN3 et ANJI (Chine), OSTERILD (Danemark), FR-LQ1 et FR-LUS (France), ANANTAP (Inde).
Les 20 premières machines du carré le plus peuplé, d'ouest en est.

Réglages figés : ceux d'Oklahoma. Hauteur, rayon et position du mât sont retrouvés par l'image, sans intervention.

Critères :

1. Axe du parc à 20° ou moins du vent d'ERA5 en médiane (vent d'au moins 5 m/s), et bon sens au moins 8 fois sur 10, dans au moins 5 parcs sur 7.
2. Écart persistant retrouvé à 3° près en médiane des parcs, entre les dates paires et les dates impaires.

## Essai 2 : les mêmes parcs, vus par Sentinel-2

Autres images, autres dates, réglages de Klim. Hauteur, rayon et position viennent de l'essai 1.

3. Les écarts persistants des deux satellites concordent : corrélation positive, avec moins d'une chance sur 100 d'être due au hasard (permutations à l'intérieur de chaque parc).

## Essai 3 : douze parcs CBERS-4A

Règle : au moins 8 machines dans une case de 4 km et 20 jours de prise ; un seul parc par degré carré. Douze cases y répondent (longitude, latitude) :
−38,38 −3,87 ; −50,79 −30,27 ; −68,59 −22,10 ; −69,09 −22,50 ; −37,90 −4,35 ; −38,08 −4,19 ; −69,89 −24,95 ; −69,85 −25,09 ; −42,59 −11,43 ; −57,56 −34,34 ; −42,53 −10,99 ; −51,71 −26,60.
Positions tirées de Global Renewables Watch : certaines cases peuvent ne contenir aucune éolienne. L'outil doit alors les refuser.

4. Sur les parcs qui ont au moins 10 dates lisibles, 8 lectures acceptées sur 10 à moins de 20° de la direction du parc.
5. Écart persistant retrouvé à 3° près en médiane des parcs, entre dates paires et impaires.

## Essai 4 : des défauts cachés dans de vraies images

Aucun défaut connu n'existe sur nos images. On en fabrique : l'ombre d'une éolienne simulée est ajoutée dans de vraies images, là où il n'y a pas de machine, avec une orientation qui suit le parc, un écart naturel de 9° d'une date à l'autre et un défaut connu
de 0, 5, 10 ou 15°. Le simulateur du dépôt fait l'ombre ; le lecteur ne le connaît pas.

6. Un défaut de 10° est retrouvé au moins 8 fois sur 10, avec 5 % de fausses alertes au plus, en utilisant toutes les dates disponibles.

## Essai 5 : prouver la précision sans capteur ni laser

Trois mesures de la même machine au même instant : son rotor vu directement, son ombre, et la direction de ses voisines. Si leurs erreurs sont indépendantes, comparer les trois deux à deux donne l'erreur de chacune, sans connaître la vérité
(« triple comparaison »).

On vérifie d'abord la méthode là où la vérité est connue : les photos du cinquième essai laser, déjà jugées.

7. L'erreur annoncée par la triple comparaison est à 1° près celle que mesure le laser, pour le rotor et pour l'ombre.

Si ce critère tient, la méthode est appliquée aux 1 179 vues satellite fines de `data/satellite_vues.csv`. Sinon, elle ne prouve rien et on le dit.

## Ce que ces essais ne prouveront pas

- Qu'un écart persistant est un défaut : le relief et le sillage des voisines dévient aussi le vent.
- La justesse absolue : si tout un parc est décalé du même angle, le comparer à lui-même ne le montre pas.

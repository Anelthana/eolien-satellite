# Banc d'essai « vent » : protocole

Écrit et publié avant toute lecture des parcs de test. Les critères ne changent plus ensuite.

## Pourquoi un nouveau banc d'essai

Les contrôles précédents avaient deux faiblesses :

- **« 1 erreur sur 499 »** (version 1.2.0, 1,5 m) ne comptait que les images lisibles à l'œil. Les 86 autres lectures acceptées, trop
  floues pour être jugées, étaient justement les plus risquées. Le chiffre était trop flatteur.
- **Les capteurs** ne couvrent que deux parcs et 15 lectures, le plus souvent machines à l'arrêt.

Une éolienne en marche se tourne face au vent. En datant les images à la seconde, on peut donc contrôler des centaines de parcs, sur
des machines qui travaillent, sans annotation et sans choisir les images faciles.

## Matériel

- **Images** : mosaïques IGN – ORTHO-SAT SPOT de 2014 à 2017 (1,5 m, Licence Ouverte). Le graphe de mosaïquage donne la scène
  d'origine de chaque point, et son nom contient l'heure de prise à la seconde.
- **Vent** : ERA5 à 100 m, interpolé à l'endroit et à l'heure de la prise. Il est lui-même juste à une dizaine de degrés près : ce banc
  repère les erreurs franches, il ne mesure pas la précision fine.
- **Machines** : positions Overture / OpenStreetMap, sans tri. Beaucoup ne sont pas encore construites à la date de l'image : c'est
  voulu, un parc absent doit être déclaré absent.
- **Prises retenues** : vent d'au moins 5,5 m/s. Une scène = un parc et une date.

## Séparation

Mailles géographiques de 0,5° (`scripts/27_fetch_ign.py`, fonction `split`), les mêmes que pour la 1.2.0 : 75 % apprentissage, 10 %
réglage, 15 % test. Les mailles des parcs à capteurs restent à part. Les parcs de test n'ont servi ni à étiqueter, ni à
entraîner, ni à choisir un seuil de la version candidate.

## Versions comparées

La 1.2.0 livrée et la version candidate, chacune par sa ligne de commande, sur les mêmes fichiers, avec les mêmes réglages :
heure de prise fournie, angle de visée inconnu.

## Mesure

1. Pour chaque version : nombre de lectures acceptées (`ok`) sur les prises retenues, écart médian au vent, part au-delà de 45°.
2. **Jugement à l'aveugle de tous les cas suspects.** Toute lecture acceptée par l'une ou l'autre version et à plus de 45° du vent est
   mise en planche, dans le désordre, sans les azimuts lus ni le nom de la version. L'azimut est annoté à l'œil sur l'image et sur
   l'ombre redressée, ou bien la prise est notée « pas de machine » ou « illisible ». Une vingtaine de lectures sans rien de suspect
   sont mêlées aux planches, pour mesurer la précision de l'annotation elle-même.
3. Une lecture est une **erreur franche** si elle s'écarte de plus de 30° de l'annotation, ou s'il n'y a pas de machine. Une machine
   vraiment tournée ailleurs (arrêt, mise en service) n'est pas une erreur. Les cas illisibles sont comptés à part, puis comme
   erreurs dans un second taux, pessimiste.
4. Une erreur au hasard a une chance sur quatre de tomber à moins de 45° du vent : le taux publié est donc aussi donné multiplié
   par 4/3.

## Critères de livraison

La candidate remplace la 1.2.0 si, sur les parcs de test :

1. son taux d'erreurs franches parmi les lectures acceptées est **au plus la moitié** de celui de la 1.2.0, et au plus 1,5 % ;
2. elle accepte **au moins autant** de lectures, sur les mêmes prises ;

et si, sans rien changer :

3. sur les 99 images Maxar de test, angle de visée fourni, ni la part de lectures à moins de 10° ni les inversions ne se dégradent de
   plus de 2 points, et le nombre d'erreurs acceptées de plus de 30° n'augmente pas ;
4. sur les mêmes images **sans** angle de visée, la part d'erreurs acceptées de plus de 30° baisse ;
5. à La Haute Borne et à SMARTEOLE, aucune erreur franche parmi les lectures acceptées, et un écart médian aux nacelles qui
   n'augmente pas de plus de 1°.

Sinon, elle n'est pas livrée et le résultat est publié tel quel.

## Candidate figée (25 décembre 2026, version 1.3.0rc1)

| Réseau | sha256 |
|---|---|
| `hub.onnx` | `b6287e78b16bd6b8157aa8eadb692359adebc39340ad1165aa2449a1488ee099` |
| `yaw.onnx` | `5f92758c3c3231c38caef39e284728e70603545116bf91217edfb2da6c9e4c7e` |
| `shadow_hub.onnx` | `0eb2efce578fc63e591c89b9ac7e507f719792f1112c7b4d2112ca4a4a00ad97` |
| `shadow_yaw.onnx` | `728630086d51fcaeae4879c7135ef128178d93d5a205f8fd25ed84c589b15896` |

Règles choisies sur les parcs d'apprentissage et de réglage :

- machine et ombre réunies : confiance d'au moins 0,7, et 0,9 si elles se contredisent de plus de 30° ;
- machine seule (soleil inconnu, ou ombres illisibles dans toute la scène) : 0,8 ;
- aucune ombre de mât là où le soleil en impose une : à vérifier, quelle que soit la confiance.

Sur les parcs de **réglage** (421 scènes, 3 120 positions), chiffres flatteurs par construction pour la candidate :

| | 1.2.0 | candidate |
|---|---|---|
| lectures acceptées, tous vents | 1 400 | 1 469 |
| lectures acceptées, vent ≥ 5,5 m/s | 470 | 492 |
| écart médian au vent | 8,9° | 8,0° |
| à plus de 45° du vent | 25 | 13 |
| dont machine et ombre ne disent pas la même chose | 17 | 1 |

Défaut déjà connu de la candidate : un mât dont le rotor n'est pas encore monté, pales au sol, est lu comme une éolienne complète (un cas,
accepté à tort).

Les positions et les heures de prise des parcs de réglage et de test sont dans `data/spot_dates.csv`. Les parcs des mailles à capteurs
seront lus aussi, pour information.

## Résultat de la première candidate : non livrée

Lue une seule fois, le 25 décembre 2026, sur 754 scènes de test. Deux critères sur cinq ne sont pas tenus.

| Critère | 1.2.0 | 1.3.0rc1 | |
|---|---|---|---|
| 1. erreurs franches parmi les lectures acceptées | 14 sur 887 (1,6 %, intervalle 0,9 à 2,6) | 0 sur 893 (moins de 0,5 %) | tenu |
| 2. lectures acceptées | 887 | 893 | tenu |
| 3. Maxar, angle fourni : lectures à moins de 10° | 95 sur 99 | 91 sur 99 | **non tenu** |
| 3. inversions ; erreurs acceptées de plus de 30° | 0 ; 1 sur 97 | 0 ; 0 sur 81 | tenu |
| 4. Maxar sans angle : erreurs acceptées de plus de 30° | 2 sur 72 | 0 sur 78 | tenu |
| 5. La Haute Borne, écart médian de 8 lectures | 2,7° | 1,7° | tenu |
| 5. SMARTEOLE, écart médian de 7 lectures | 1,9° | 3,6° | **non tenu** |

- 11 des 14 erreurs de la 1.2.0 sont des machines imaginaires : fondations, chantiers, parcs pas encore construits. Les 3 autres sont des
  azimuts faux. Le « 1 sur 499 » annoncé avec la 1.2.0 était donc bien trop flatteur : le taux juste est voisin de 1,6 %, et de 2 % si l'on
  compte les erreurs que ce banc ne peut pas voir.
- 23 lectures de la 1.2.0 et 21 de la candidate sont à plus de 45° du vent, et pourtant justes : la machine était vraiment tournée ailleurs.
- 16 témoins jugés : aucune fausse alerte, 3° d'écart médian entre l'annotation et la lecture.
- La candidate perd sur les images fines (0,3 à 0,5 m). Explication la plus probable : ses réseaux n'avaient presque rien appris à cette
  résolution.

La suite : apprendre aussi sur des images fines du monde entier, et juger la candidate suivante sur un examen neuf
([protocole_monde.md](protocole_monde.md)). Elle devra aussi tenir les cinq critères ci-dessus, inchangés. Ce sera un second regard sur ces
jeux-là, à lire comme tel.

## Résultat de la deuxième candidate, 1.3.0rc2 : non livrée

Second regard, annoncé comme tel, le 25 décembre 2026. Mêmes scènes, mêmes critères. Deux sur cinq ne sont pas tenus.

| Critère | 1.2.0 | 1.3.0rc2 | |
|---|---|---|---|
| 1. erreurs franches parmi les lectures acceptées | 14 sur 887 (1,6 %) | 1 sur 894 (0,1 %, intervalle 0,02 à 0,6) | tenu |
| 2. lectures acceptées | 887 | 894 | tenu |
| 3. Maxar, angle fourni : lectures à moins de 10° | 95 sur 99 | 89 sur 99 | **non tenu** |
| 3. inversions ; erreurs acceptées de plus de 30° | 0 ; 1 sur 97 | 1 ; 0 sur 79 | tenu |
| 4. Maxar sans angle : erreurs acceptées de plus de 30° | 2 sur 72 | 0 sur 79 | tenu |
| 5. La Haute Borne, écart médian de 8 lectures | 2,7° | 1,9° | tenu |
| 5. SMARTEOLE, écart médian de 7 lectures | 1,9° | 3,7° | **non tenu** |

**D'où viennent les deux pertes** (examiné une fois la décision prise) : de l'ombre, et non de la machine.

| Écart médian aux nacelles ou part à moins de 10° | machine seule | ombre seule | les deux réunies |
|---|---|---|---|
| SMARTEOLE | 2,3° | 5,5°, toujours du même côté | 3,7° |
| La Haute Borne | 2,1° | 1,2° | 1,9° |
| Maxar, 99 images | 94 | | 89 |

**Explication essayée, puis écartée** : une erreur commune à toutes les ombres d'une scène, due à la pente du sol ou à l'heure de prise, que
la fusion ignorerait. Vérification sur les parts de réglage :

- l'erreur commune à une scène n'est que de 2° (189 scènes d'au moins trois machines nettes) ;
- quand machine et ombre, toutes deux lisibles, diffèrent de 8 à 30°, le vent donne raison à l'ombre au moins aussi souvent qu'à la machine
  (101 lectures, en France et dans le monde).

Atténuer l'ombre ferait réussir ces deux petits jeux et dégraderait le reste. La fusion n'est donc pas modifiée.

**Sur Maxar, la perte vient surtout des vues très obliques** (détail ajouté ensuite, `results/maxar_1.3.0rc2.json`) :

| Angle de visée fourni | 1.2.0 | 1.3.0rc2 |
|---|---|---|
| test principal, 54 images : écart médian ; à moins de 10° | 3,2° ; 53 | **2,5°** ; 51 |
| Caraïbes, visée de 27 à 39°, 45 images | **2,7°** ; 42 | 3,6° ; 38 |

Ce n'est pas pour autant un défaut des vues obliques en général : sur les 77 machines de l'examen mondial vues à plus de 25°, acceptées par les
deux versions et annotées, 99 % des lectures de la candidate sont à moins de 10° de l'annotation, contre 84 % pour la 1.2.0.

**La perte est-elle réelle ?** Le contrôle neuf annoncé dans [protocole_monde.md](protocole_monde.md), les « duels », répond non : sur 57 photos
jamais regardées, la candidate est la plus proche de l'annotation 50 fois. La décision ne change pas pour autant : la règle était écrite d'avance.

## Pour information : la 1.3.0rc3

Le code de la deuxième candidate avec les réseaux de la première, qui n'ont vu aucune image à usage non commercial. Zéro erreur franche sur 892 lectures
acceptées (moins de 0,5 %). Les critères 3 et 5 resteraient manqués : 91 lectures Maxar sur 99 à moins de 10°, 3,6° d'écart médian à SMARTEOLE.
Tableau complet dans [protocole_monde.md](protocole_monde.md).

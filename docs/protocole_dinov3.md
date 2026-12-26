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

## Candidate figée

Écrit le 26 décembre 2026, après le réglage et avant l'examen. Empreintes SHA-256 (début) : poids `61a3883b76ccc728`, réseau ONNX `aba700e2cf7b2315`.

- **Apprentissage** : 4 000 pas, comme prévu. Il a été coupé par un redémarrage de la machine après le pas 3 000, puis repris avec les mêmes poids et la même cadence,
  mais un autre tirage au sort et des moyennes d'optimiseur remises à zéro. Seul le réseau final a été réglé.
- **Température** : 1,15 (essais : 1 et 1,15). L'ombre sert d'arbitre. Au seuil de confiance de 0,8, la machine lue seule s'écarte de plus de 30° de son ombre dans 6 cas
  sur 417 dans le monde (1.4.0 : 5 sur 378) et 11 sur 1 203 en France (1.4.0 : 15 sur 1 149).
- **Intervalles** : ceux de la 1.4.0, inchangés ; ils couvrent encore 90 % des écarts à l'ombre, à moins de 1° près.
- **Ce que le réglage montre déjà** : la machine lue seule fait 35 erreurs franches au lieu de 59 (monde, 505 machines) et 36 au lieu de 69 (France, 1 303). Avec l'ombre,
  2 % de lectures acceptées en plus dans le monde, 0,6 % en France. Presque aucun écart de 8 à 30° entre les deux versions : le point 3 pourrait compter moins de 60 cas.
  Il se fera alors sur tous ceux qui existent.
- **En plus, hors critères** : les photos de Tehachapi et d'Out Newton, sans ombre. Elles ne comptent pas dans le verdict.

## Résultat : non livrée

Examen du 26 décembre 2026. **Deux critères sur cinq échouent**, donc la candidate n'est pas livrée, même en option. La 1.4.0 ne change pas.

| Critère | Demandé | Mesuré | |
|---|---|---|---|
| 1. Erreurs franches parmi les lectures acceptées | 1 % au plus, et pas plus que la 1.4.0 | 2,2 % (intervalle à 95 % : 0,5 à 6,9 %) ; 1.4.0 : 2,3 % | échec |
| 2. Gain : machines acceptées en plus | 3 points | 2,7 points (1 992 contre 1 929 sur 2 344) | échec |
| 2 bis. Gain : la plus proche de l'annotation | 65 % des cas de finesse | 0 sur 1 | échec, sans valeur statistique |
| 3. France : lectures acceptées | 880 | 895 (1.4.0 : 890 dans la même comparaison) | tenu ; erreurs franches non recomptées |
| 4. Capteurs, 5. Vitesse | | non mesurés | le verdict était déjà acquis |

- **Les deux versions se trompent presque au même endroit.** Les 2 erreurs du tirage au sort sont communes aux deux, et leurs lectures y diffèrent de moins de 3°.
  Ces 2 cas suffisent à dépasser 1 % : le tirage est petit, et l'intervalle va de moins de 1 % à près de 7 %.
- **Ce qui est réellement mieux** : aucune des 23 lectures suspectes annotables n'est fausse, ni aucune des 26 lectures gagnées annotables. C'est un petit gain, pas celui demandé.
- **Beaucoup de photos ne se jugent pas** : 31 cas tirés sur 120, et 51 lectures gagnées sur 77, sont illisibles à l'œil. Si toutes étaient fausses, le taux monterait à 28 % pour les deux versions.
- **Finesse** : 4 cas seulement existaient, au lieu de 60. L'écart médian à l'annotation est le même (3,8° et 3,7°).

**Annotation** : trois regards à l'aveugle par une IA (Claude), chaque fois mélangés et renumérotés ; la réponse retenue est celle donnée deux fois. Quand les deux premiers
regards donnent un angle, ils diffèrent de 3° en médiane et jamais de plus de 30°. Un fichier du premier regard contenait 27 valeurs différentes de celles notées devant
les images ; il a été remplacé par les valeurs notées, avant le second regard et avant toute comparaison avec les lectures.

**Explication probable, non démontrée** : l'ombre et les deux étages de lecture donnaient déjà à la chaîne presque tout ce que le gros encodeur apportait sur la machine seule.

```bash
python scripts/50_dinov3_exam.py bilan --work examen --avant sorties/v140 --apres sorties/dinov3 --jugements r1.csv r2.csv r3.csv --out examen_dinov3
```

Cas et annotations : `data/dinov3_jugements.csv`. Chiffres : `results/dinov3_bilan.json`. Les images fMoW ne sont pas redistribuées.

# Seconde lecture en gros plan : protocole

Écrit et publié avant toute lecture des photos d'examen, par un modèle ou à l'œil. Les règles et les critères ne changent plus ensuite.

## Pourquoi

Les réseaux voient toutes les machines à la même échelle. Les petites, fréquentes en Inde, y sont mal lues et partent en vérification.
La candidate (1.4.0rc1) relit donc une seconde fois, cadrées 1,7 fois plus serré, **les seules machines que la 1.3.1 refuse**. Aucun réseau ne change.

Une machine est repêchée si elle passe toutes les règles d'acceptation habituelles et si, de plus :
son ombre est trouvée, le moyeu est à 20 m de haut au moins, la confiance atteint 0,9, et la machine ne contredit pas nettement son ombre.
Sans heure de prise, ou au-delà de 0,94 m par pixel, il n'y a pas de seconde lecture : le banc France à 1,5 m n'est donc pas concerné.

Ces règles ont été choisies sur les 603 photos de la part de **réglage** de l'archive mondiale. Chiffres flatteurs, donc : 518 acceptées au lieu de 493 ;
en Inde, 34 sur 40 au lieu de 21.

## Matériel

La part « apprentissage » de l'archive mondiale ([protocole_monde.md](protocole_monde.md)) : 2 543 photos, 1 174 lieux, 50 pays. Elle a servi aux réseaux
« monde », **jamais** à ceux du paquet, ni à leurs seuils, ni à la règle ci-dessus. L'examen ne vaut donc que pour les réseaux du paquet.
Les lieux à moins de 10 km d'un lieu de réglage sont écartés. Seule compte, dans chaque photo, la machine photographiée.

## Mesure

1. **Lectures** : sans seconde lecture (`--close-up 1`, c'est la 1.3.1) et avec (`--close-up 1.7`, la candidate), sur les mêmes fichiers.
2. **Cas à juger** : les machines repêchées, toutes s'il y en a 150 au plus. Sinon, toutes celles qui s'écartent de plus de 45° d'un vent établi (5,5 m/s ou
   plus, stable), et 120 des autres tirées au sort. On y mêle 40 lectures déjà acceptées par la 1.3.1, comme témoins.
3. **Jugement à l'aveugle**, dans le désordre, sans azimut lu, ni vent, ni version. Second et troisième regards comme dans l'examen mondial.
4. **Erreur franche** : plus de 30° d'écart à l'annotation, ou pas d'éolienne. Les cas illisibles sont comptés à part, puis comme erreurs dans un taux pessimiste.
5. **Lieux vides** : dans chaque photo assez grande, un point tiré au sort à plus de 150 m de toute machine connue et à plus de 110 m du bord est ajouté à la
   liste. On compte ceux que la seconde lecture accepte, vérifiés à l'œil un par un : une vraie machine absente de la liste n'est pas une erreur.

Les annotations sont faites par une IA (Claude), pas par un expert.

## Critères de livraison

La seconde lecture est activée par défaut si, sur l'examen :

1. aucune lecture acceptée par la 1.3.1 n'est perdue ni modifiée ;
2. au plus **3 %** d'erreurs franches parmi les machines repêchées ;
3. au moins **3 points** de machines acceptées en plus, et au moins **15 points** en Inde ;
4. au plus **0,5 %** des lieux vides acceptés à tort par la seconde lecture.

Sinon, elle n'est pas activée par défaut et le résultat est publié tel quel. Sont donnés aussi, sans critère : l'écart à l'annotation, et la part des
intervalles à 90 % qui la contiennent.

Le code de la candidate est celui du commit `dca4cf6`. Tant que l'examen n'est pas réussi, la seconde lecture reste éteinte par défaut.

## Résultat : examen manqué, sur un critère

Lu une seule fois, le 26 décembre 2026 : 2 344 photos utilisables, 1 101 lieux.

| Critère | Mesure | Tenu ? |
|---|---|---|
| 1. lectures acceptées perdues ou modifiées | 0 et 0, sur 1 929 | oui |
| 2. erreurs franches parmi les machines repêchées | **0 sur 113**, toutes jugées (taux réel : moins de 3,2 %) | oui |
| 3. machines acceptées en plus, dans le monde | 1 929 → 2 042 (82,3 → 87,1 %) : 4,8 points | oui |
| 3. machines acceptées en plus, en Inde | 130 → 146 sur 196 (66,3 → 74,5 %) : 8,2 points, pas 15 | **non** |
| 4. lieux vides acceptés par la seconde lecture | 0 sur 877 | oui |

**La seconde lecture reste donc éteinte par défaut**, comme la règle le prévoyait. Elle s'emploie avec `--close-up 1.7`.

- **Le gain en Inde avait été surestimé** : 32 points sur les 40 photos de réglage, 8 points sur 196 photos neuves. C'est ce que l'examen devait vérifier.
- **Les lectures repêchées sont justes, mais un peu moins fines** : 4,3° d'écart médian à l'annotation, 81 % à moins de 10°.
- **Leur intervalle à 90 % est trop étroit** : il contient l'annotation dans 82 % des cas.
- **Cinq machines repêchées s'écartaient de plus de 45° d'un vent établi.** Les cinq lectures sont confirmées à l'œil.
- **Témoins** : sur 40 lectures de la 1.3.1, une s'écarte de 32,6° de l'annotation, juste au-delà de la limite. Elle n'a rien à voir avec la seconde lecture.
- **Annotation** : le premier regard a demandé des agrandissements répétés pour les cas difficiles. Au second, 21 cas ont été relus dans le désordre, sans
  désaccord. La relecture mêlant autant de cas neufs que de cas en doute, avec 20 au moins, l'annotateur pouvait deviner qu'un seul au plus était en doute.

```bash
python scripts/45_close_up_exam.py bilan --lectures results/gros_plan_lectures.csv --jugements data/gros_plan_jugements.csv --out bilan
```

Cette commande refait les chiffres ci-dessus sans image ni réseau, sauf ceux des lieux vides, qui sont dans `results/gros_plan_bilan.json`.

## Refait avec la 1.6.0

Le 28 décembre 2026, sur les mêmes 2 344 photos. Ce n'est plus un examen : ces photos ont déjà servi, et aucun critère n'est rejugé.

| Mesure | 1.4.0 | 1.6.0 |
|---|---|---|
| Machines acceptées à la première lecture | 1 929 (82,3 %) | 2 003 (85,5 %) |
| Machines repêchées en gros plan | 113 : 4,8 points | **77 : 3,3 points** |
| En Inde, sur 196 | 130 → 146 | 141 → 147 |
| Erreurs franches parmi les repêchées, toutes jugées à l'œil | 0 sur 113 | **0 sur 77** (taux réel : moins de 4,7 %) |
| Écart médian à l'annotation ; à moins de 10° | 4,3° ; 81 % | 4,0° ; 87 % |
| Lectures acceptées perdues ou modifiées | 0 | 0 |
| Lieux vides acceptés par la seconde lecture | 0 sur 877 | 0 sur 877 |

**Les réseaux de la 1.5.0, que la 1.6.0 garde, refusent moins de machines d'emblée : il en reste moins à repêcher.** La seconde lecture reste éteinte par défaut.

- La marge de 14,4° contient l'annotation dans 92 % des cas. Mais 48 de ces 77 machines avaient servi à la régler.
- Sur les 77, 48 avaient déjà leur annotation ; 29 ont été jugées cette fois, avec le même repérage, moyeu et bouts de pales. Pour deux d'entre elles, l'azimut lu avait été vu avant, par erreur (colonne
  `lecture_vue_avant` de `data/gros_plan_jugements_1.6.0.csv`). Six machines déjà annotées étaient glissées parmi elles : les deux annotations diffèrent de 1 à 13°.
- Chiffres : `results/gros_plan_1.6.0.csv` et `.json`, étape `refaire` du script 45.

**Après l'examen** : la marge à 90 %, trop étroite pour les machines repêchées (82 %), est passée à 14,4° pour toutes, réglée sur ces 113 cas. En laissant chaque lieu de côté tour à tour, elle contient l'azimut dans 90 % des cas. Les azimuts et les statuts ne changent pas.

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

Le code de la candidate est celui du commit qui contient ce texte. Tant que l'examen n'est pas réussi, la seconde lecture reste éteinte par défaut.

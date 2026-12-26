# Réseaux appris sur des images libres : protocole

Écrit et publié avant l'apprentissage et avant toute lecture des examens par les réseaux candidats.

## Pourquoi

Les réseaux « monde » acceptent 9 points de machines en plus, mais une partie de leurs images d'apprentissage ne peut être copiée que pour un usage non commercial. On cherche le même gain avec
des images libres, et moins d'erreurs sur les petites machines.

## Apprentissage

Mêmes réseaux, même taille, mêmes règles de décision que la 1.4.0. On repart de ses poids et on ajoute :

- **NAIP**, photos aériennes des États-Unis (0,6 à 1 m, domaine public), autour de machines de la base publique USWTDB, qui donne leur taille. La moitié au moins des vues : des pales de moins de 20 m.
  L'heure n'est pas publiée : elle se déduit de l'ombre des mâts, commune à toute une photo ;
- **Satellogic EarthView** (satellite, 1 m, CC BY 4.0).

Étiquettes sans annotation, comme pour « monde » : la machine et son ombre concordent, ou l'une des deux concorde avec les voisines. Aucune image fMoW ni Maxar.

**Jamais utilisés pour apprendre ni pour régler :**
- toute machine à moins de 15 km d'une machine des essais laser américains (Tehachapi compris) ;
- toute machine à moins de 10 km d'un lieu fMoW des examens ;
- Satellogic : 40 % des mailles de 1°, tirées par empreinte de leur nom ; SpaceEye-T en entier.

Une seule candidate passe l'examen. Durée d'apprentissage et seuils ne se règlent que sur les parts de réglage (France, et 603 photos du monde).

## Examen, contre la 1.4.0 sur les mêmes fichiers

1. **Justesse**, monde : les 2 344 photos de l'examen du gros plan, avec l'heure. Cas jugés à l'aveugle comme dans `protocole_dinov3.md` (une IA, Claude, pas un expert). Au plus autant d'erreurs franches
   que la 1.4.0, en taux.
2. **Un vrai gain**, l'un des deux suffit :
   a. au moins 3 points de machines acceptées en plus sur ces photos ;
   b. Tehachapi sans l'heure, pales de moins de 18 m : part des lectures acceptées à plus de 90° du laser au moins divisée par deux (1.4.0 : 16 sur 88), avec au moins 70 acceptées.
3. **Pas de recul contre le laser**, Estonie, jeu principal, avec l'heure : au moins 180 acceptées (185), écart médian d'au plus 3,0° (2,7°), au plus 2 écarts de plus de 30° (1).
4. **Satellite jamais vu**, mailles Satellogic réservées, avec l'heure : au moins autant de machines acceptées, et pas plus de lectures où la machine et son ombre diffèrent de plus de 30°, en taux.
5. **France** : au moins 880 lectures acceptées (892).
6. **Capteurs** : écart médian d'au plus 1° de plus que la 1.4.0 dans chacun des deux parcs.

Tous tenus : la candidate est proposée comme prochaine version. Un seul manque : elle n'est pas livrée, et le résultat est publié tel quel. SpaceEye-T est lu à part, sans critère.

**Limites connues d'avance.** Tehachapi, l'Estonie et les photos du monde ont déjà servi à examiner d'autres versions : leurs défauts ont inspiré cet essai, même si aucune de leurs images ne sert à apprendre.

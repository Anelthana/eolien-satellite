# Petites éoliennes sans l'heure de la photo : règle fixée avant l'essai

Écrit le 26 décembre 2026, après l'essai de Tehachapi et avant toute mesure sur les images de contrôle ci-dessous.

## Le problème

Sans l'heure de la photo, l'ombre n'est pas lue. À Tehachapi, 16 des 88 lectures acceptées sur des pales de moins de 18 m étaient alors à l'envers du laser. La taille de la machine n'est pas connue de l'outil.

## Deux idées écartées

- **Relire en gros plan et refuser si les deux lectures se contredisent** : 5 erreurs attrapées sur 27, toutes tailles confondues. Le gros plan se trompe de la même façon.
- **Deviner la taille par un modèle réglé sur les scores des réseaux** : n'apporte rien de plus que la règle suivante, et se transporte mal en Estonie.

## La règle à l'essai

Quand aucune ombre n'est lue pour une machine, elle part en vérification si son score de présence est **inférieur à 0,90** (0,50 aujourd'hui, avec une exception pour les angles très nets). Rien ne change quand l'ombre est lue.

Le seuil a été choisi sur Tehachapi : 14 erreurs attrapées sur 16 petites machines, contre 56 bonnes lectures perdues sur 72, et 30 sur 230 pour les machines plus grandes. En Estonie, déjà regardée elle aussi, 6 bonnes lectures perdues sur 262.
Ces chiffres sont donc flatteurs : ils ne comptent pas comme preuve.

## Contrôle

Réseaux de la 1.4.0, **sans heure**, sans parc ni vent, sur les images satellite du monde déjà annotées à l'aveugle (`data/monde_jugements.csv`, Inde et Chine surtout, 317 machines). La règle est livrée si :

1. la part d'erreurs de plus de 30° est au moins **trois fois plus forte** parmi les lectures qu'elle refuse que parmi celles qu'elle garde ;
2. elle fait perdre **10 % au plus** des bonnes lectures.

Le résultat est publié ici, bon ou mauvais. Le seuil ne sera pas retouché après coup.

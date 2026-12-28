# Deux corrections proposées : protocole

Écrit et poussé avant la mesure de contrôle. Les règles et les critères ne changent plus ensuite.
Ces corrections ne sont pas dans la 1.6.0 : elles attendent l'accord du responsable.

## 1. Bord blanc

**Le défaut.** Certaines photos ont un bord blanc que leur fichier ne déclare pas. Une machine placée tout près de ce bord était déclarée « aucune éolienne visible » : trois des quatorze machines
signalées comme disparues en Allemagne et en Wallonie venaient de là.

**La correction.** Si du blanc pur et uni, sur 10 m et plus, couvre un cinquième du milieu de la vignette, et qu'aucune machine n'y est vue, la machine est « à vérifier », motif « image blanche à cet
endroit ». C'est la mesure déjà employée là où l'image n'a pas de données.

**Déjà vu, hors jugement** : sur les 28 machines du contrôle de présence, les trois fausses disparitions partent « à vérifier », et les 25 autres réponses ne changent pas.

**Contrôle** : les 877 scènes à point vide de l'[examen du gros plan](protocole_gros_plan.md), relues avec et sans la correction.

1. Aucune lecture acceptée ne change, ni en statut ni en azimut.
2. Au plus **1 %** des réponses « aucune éolienne visible » deviennent « à vérifier ».

## 2. Fausses machines de `find`

**Le défaut.** Dans les parcs serrés, `find` réunit parfois le moyeu d'une machine et l'ombre d'une autre : 7 fausses machines sur 229 annoncées par la 1.6.0, soit 2,3 pour 10 km².

**La correction.** La hauteur trahit ces paires. Quand des paires d'une même scène s'accordent sur la hauteur du moyeu, à un quart près, une paire dont la hauteur ne revient chez aucune autre n'est
plus confirmée. Elle reste dans la liste de `--all`.

Règle choisie sur 400 images de la part « apprentissage » de l'archive mondiale, une par lieu (70 km², 620 machines confirmées). Elle y retire une quinzaine de machines, dont près de la moitié loin de
toute position connue.

**Contrôle** : 330 images de la part « test », une par lieu, dans des lieux où `find` n'a jamais été essayé. Les deux versions lisent les mêmes images. Sont jugées à l'œil, sans savoir laquelle des deux
versions les annonce : toutes les machines confirmées à plus de 60 m d'une position connue, et toutes celles que la correction retire.

1. Moins de fausses machines qu'avec la 1.6.0, et au plus **une pour 10 km²**.
2. Part retrouvée des machines que `run` accepte avec leur position : au plus **1 point** de moins qu'avec la 1.6.0.

Si l'un des critères manque, le résultat est publié et la correction n'est pas proposée telle quelle.

# Résultats, 28 décembre 2026

## 1. Bord blanc : deux critères tenus sur deux

| Critère | Seuil | Mesuré |
|---|---|---|
| 1. Lectures acceptées qui changent | aucune | **0 sur 1 439** |
| 2. « Aucune éolienne visible » devenues « à vérifier » | 1 % au plus | **0,25 %** : 2 sur 796 |

Aucune autre valeur ne change dans les 877 scènes. Les deux endroits signalés ont bien un sol saturé, tout blanc.

**La correction est prête, sur la branche `claude/vigilant-curie-a34xwr`.** Elle change des statuts : elle demande donc une nouvelle version, et l'accord du responsable.

## 2. Fausses machines de `find` : zéro critère tenu sur deux

| Critère | Seuil | 1.6.0 | Avec la règle |
|---|---|---|---|
| 1. Fausses machines pour 10 km² | moins qu'avant, et 1 au plus | 2,95 (19 sur 483) | **2,49 (16 sur 470) : manqué** |
| 2. Machines retrouvées, sur 375 lues avec leur position | 1 point de moins au plus | 341, soit 90,9 % | **337, soit 89,9 % : manqué**, de peu (1,07 point) |

**La règle est abandonnée.** Elle retire 3 fausses machines et 10 vraies. Sur 64 km² et 330 lieux neufs, elle n'a pas l'effet vu à l'apprentissage.

Ce que le contrôle apprend, après coup :

- **La cause était mal comprise**, et la règle visait donc à côté. Le moyeu annoncé n'est celui d'une machine dans aucun des 19 cas : c'est un croisement de chemins, un bord de route, un bâtiment.
  L'ombre qui le confirme est celle d'un arbre ou d'un buisson, ou une route sombre, dans 17 cas ; celle d'une vraie machine dans 2 seulement. Les 7 fausses d'avant, revues de la même façon, donnent la
  même chose : aucun vrai moyeu, une seule vraie ombre.
- 17 des 19 nouvelles sont en Inde, une en Chine, une au Japon.
- **Un moyeu inventé se voit** : sa vraisemblance est de 0,58 en médiane, contre 0,97 pour les vraies. Un seuil seul ne suffit pas : sur les images d'apprentissage, exiger 0,3 retire 10 des 40 machines annoncées
  loin de toute position connue, et 6 des 580 autres.
- **La piste** : montrer aux deux réseaux qui cherchent, celui des moyeux et celui des ombres, ce qui les trompe ici : croisements de chemins, pylônes et bâtiments pour l'un, arbres isolés pour l'autre.
- **Le taux de `find` est mieux connu.** Avec les 150 lieux d'avant : 26 fausses sur 712 machines annoncées, soit **3,7 %** ; 505 machines retrouvées sur 565, soit **89 %**.

Les 34 cas ont été jugés à l'œil par une IA, avant de voir quelle règle les annonçait. Données : `results/find_annonces.csv`, `find_positions.csv`, `find_regles.json` ; script 84.

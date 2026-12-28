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

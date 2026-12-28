# De nouveaux réseaux, appris sur de vraies orientations

**Résultat, le 28 décembre 2026 : essai manqué, l'outil garde ses réseaux.** Les deux candidats gagnent 6 à 9 % sur le cinquième essai laser, pour 10 % demandés, et ce gain n'est pas sûr. La réserve reste fermée. Détail [à la fin](#résultat).

Écrit le 28 décembre 2026, **avant d'ouvrir la réserve laser**. Version visée : 1.7.0, si tous les critères sont tenus. Sinon l'outil ne change pas, et le résultat est publié ici.

## Pourquoi

Les réseaux livrés ont appris sur des simulations, sur des annotations à l'œil et sur leurs propres lectures corrigées. Jamais sur une orientation mesurée. Le laser aérien en donne maintenant : `data/laser_points_orientations.csv`, part « apprentissage ». Sur ces photos, le réseau livré est à 2,6° du laser pour la machine et à 5,3° pour l'ombre, en médiane. Le laser a lui-même du bruit : deux passages sur la même machine diffèrent de 3° en médiane, rotation entre les deux comprise (46 couples, `results/laser_points_bilan.json`).

## Ce qui change, ce qui ne change pas

- **Changent** : les deux réseaux qui lisent l'angle, celui de la machine (`yaw`) et celui de l'ombre (`shadow_yaw`). Repris des réseaux livrés, puis affinés.
- **Ne changent pas** : les deux réseaux qui disent s'il y a une machine et où elle est, les seuils, les règles, les marges annoncées, les commandes.
- **Deux sortes de vérités pour apprendre.** *Le laser* : 720 photos d'Espagne et des Canaries prises au même instant. *Les voisines* : des milliers de machines de France, sur les images de la [recherche en France](protocole_france.md). Sur une photo, une machine regarde presque toujours comme ses voisines. La direction moyenne de quatre à six voisines bien lues, d'accord entre elles à 6° près, sert donc de vérité, à quelques degrés près. La lecture de la machine elle-même n'y entre pas. La moitié des exemples sont des lectures que l'outil refuse aujourd'hui : c'est là qu'il y a à apprendre.
- **Pour ne rien oublier** : sur 1 000 images Satellogic à 1 m, sans vérité, le nouveau réseau doit répondre comme l'ancien.
- **Un parc de France sur cinq n'apprend rien au réseau** (numéro de case dont le reste par 5 vaut 3) : il sert à le juger.

Programme : `scripts/79_laser_nets.py`.

## Les essais, où l'on a le droit de choisir

- **Validation croisée** sur la part « apprentissage » : les lieux sont partagés en cinq, les parcs voisins restant ensemble. Chaque lieu est jugé par un réseau qui ne l'a pas vu. Elle sert à choisir la durée de l'apprentissage, la part de chaque sorte d'images, et si l'on garde le nouveau réseau seul ou sa moyenne avec l'ancien.
- **Cinquième essai laser**, déjà ouvert : l'outil complet, réseaux livrés contre candidat.

Un seul candidat en sort, figé : l'empreinte de ses deux réseaux est notée ici avant la suite. **La réserve n'est ouverte que si ce candidat a au moins 10 % d'écart médian en moins dans les deux essais**, sans perdre plus d'une machine acceptée sur cent. Sinon on s'arrête là, et la réserve reste fermée pour une autre fois.

## Le jugement, une seule fois

L'outil 1.6.0 et le candidat lisent les mêmes images, dans les mêmes conditions. Réserve laser : mêmes règles qu'au cinquième essai (photo et laser à moins de 10 minutes, passages d'accord à 10° près), avec l'heure.

1. **Un vrai gain, sur la réserve.** Sur les machines que les deux acceptent, l'écart médian au laser baisse d'au moins 0,3°, et l'intervalle à 95 % de cette baisse ne touche pas zéro (tirage des lieux au sort).
2. **Pas moins de lectures, sur la réserve.** Le candidat accepte au plus 1 machine de moins sur 100.
3. **Pas plus d'erreurs franches, sur la réserve.** Parmi les lectures acceptées, pas davantage à plus de 30° du laser, en taux.
4. **Les marges tiennent, sur la réserve.** Au moins 88 % des lectures acceptées sont dans la marge annoncée à 90 %.
5. **De vraies photos d'avion et de vraies images SPOT, en France.** Cent parcs tirés au sort parmi le cinquième qui n'apprend rien au réseau : pour chacun, la dernière photo d'avion et la dernière image SPOT. Il n'y a pas de vérité, mais les machines d'un parc regardent presque toutes au même endroit, et la vraie dispersion est la même pour les deux versions : si l'écart d'une machine à son parc grandit, c'est la lecture qui est moins bonne. Sur les machines que les deux acceptent, l'écart médian au parc ne monte pas de plus de 0,1°, et le désaccord médian entre le rotor et l'ombre pas de plus de 0,2°. Au plus 1 machine acceptée de moins sur 100.
6. **De vraies images satellite, sur le monde entier.** 2 664 photos de l'examen mondial : au plus 1 machine acceptée de moins sur 100. Les lectures où les deux versions diffèrent de plus de 30° sont regardées à l'aveugle : le candidat n'a pas plus souvent tort que la 1.6.0. Et 99 images Maxar annotées à l'œil : l'écart médian des lectures acceptées ne monte pas de plus de 0,3°.
7. **Deux images satellite prises à quelques minutes l'une de l'autre** (essai 2 de `protocole_solutions.md`) : l'écart médian entre les deux lectures ne monte pas de plus de 0,2°.
8. **Capteurs, sur satellite SPOT** (La Haute Borne et SMARTEOLE) : l'écart médian ne monte pas de plus de 0,5°.

*Corrigé le 28 décembre à 5 h 20 UTC, avant qu'un candidat existe et sans rien avoir ouvert : le critère 5 devait reprendre l'essai estonien, mais les serveurs de l'Estonie sont fermés à notre machine de calcul. Les cent parcs français le remplacent ; les 99 images Maxar ont été ajoutées au critère 6. À 6 h 20, toujours avant tout candidat : l'apprentissage par les voisines a été ajouté, car un premier essai croisé sur le laser seul ne gagnait rien de sûr (réseau de la machine : 2,4° puis 2,5° ; ombre : mieux dans une part, moins bien dans l'autre).*

*À 7 h 35, premiers chiffres des essais. Validation croisée, trois parts sur cinq, laser et 3 657 photos de machines voisines, 400 pas : réseau de la machine 2,68 → 2,47° en moyenne des trois parts, réseau de l'ombre 5,11 → 4,67°. Cinquième essai laser, outil entier, avec un premier candidat (600 pas) : 2,46 → 2,25° sur les 384 machines acceptées par les deux, 392 machines acceptées dans les deux cas. C'est 8 à 9 % de mieux, sous les 10 % demandés : la réserve reste fermée. Suite : davantage de photos de voisines et un apprentissage plus long.*

**Tous tenus : la 1.7.0 est livrée.** Un seul manque : l'outil garde ses réseaux, et le résultat est publié tel quel.

## Résultat

Cinquième essai laser, outil entier, avec l'heure. 437 machines ; comparaison sur celles que les deux versions acceptent.

| | Réseaux livrés | Candidat 1 | Candidat 2 |
|---|---|---|---|
| Apprentissage | | laser, 3 657 photos de voisines, 600 pas | laser, 10 813 photos de voisines, moyenne de deux réseaux à 900 pas |
| Machines acceptées | 392 | 392 | 390 |
| Écart médian au laser, face aux réseaux livrés | | 2,46 → 2,25° (384 machines) | 2,46 → 2,30° (382) |
| Gain | 10 % demandés | 9 % | 6 % |
| Gain, intervalle à 95 % (tirage des lieux, 380 machines acceptées par les trois) | | 0,22° (−0,27 à 0,64) | 0,16° (−0,17 à 0,54) |
| Plus de 30° d'écart | 3 | 2 | 2 |
| Dans la marge annoncée à 90 % | 95 % | 96 % | 96 % |

- **Le gain n'est pas sûr** : les deux intervalles contiennent zéro.
- **Il disparaît là où la vérité est la plus nette.** Quand le laser passe à moins de 4 minutes de la photo (138 machines), les réseaux livrés sont à 2,1° et les candidats à 2,7 et 2,6°. Tout le gain vient des couples séparés de 4 à 10 minutes, où la machine a pu tourner entre-temps. Regardé après coup.
- La validation croisée du candidat 2 a été arrêtée avant la fin : l'autre essai était déjà manqué.

**Ce que cela suggère, sans l'établir : la précision de l'angle n'est peut-être plus le frein.** Une partie des 2,5° viendrait de la machine, qui tourne entre la photo et le laser. Plus les deux sont proches, plus les réseaux livrés le sont aussi, mais la différence reste dans le hasard : 0,5° entre moins et plus de 4 minutes (−0,55 à 1,1 à 95 %).


| Temps entre la photo et le laser | Machines | Écart médian |
|---|---|---|
| moins de 2 minutes | 45 | **1,9°** |
| 2 à 4 minutes | 99 | 2,3° |
| 4 à 7 minutes | 150 | 2,4° |
| 7 à 10 minutes | 98 | 2,75° |

Un prochain apprentissage gagnerait donc sans doute plus à faire accepter les machines refusées (une sur quatre dans l'examen mondial) qu'à affiner l'angle.

## Limites connues d'avance

- Les photos du laser sont recomposées à partir des couleurs des points : ce ne sont pas de vraies photos, encore moins des images satellite. Les critères 5 à 8 sont là pour ça, mais leurs images ont déjà servi à juger d'autres versions.
- L'apprentissage vient d'Espagne et des Canaries. Cinq machines sur six de la réserve aussi, ailleurs dans ces pays ; les 250 autres sont en Flandre et au Luxembourg, et leur résultat sera donné à part.
- Les images à 30 cm n'entrent pas dans l'apprentissage : elles ne sont protégées que par le critère 6.
- La direction des voisines vient des réseaux livrés : une erreur qu'ils font tous dans le même sens, sur tout un parc, serait apprise aussi. Le laser et les capteurs sont là pour la voir.

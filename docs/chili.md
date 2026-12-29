# L'éolienne du Chili

**Une éolienne tournée de travers depuis des années, trouvée depuis l'espace, avec des images gratuites.**

![L'écart de la suspecte, date par date de 2020 à 2026, et celui des 17 machines du secteur](chili_neuf.png)

| | |
|---|---|
| Où | désert d'Atacama, −22,88479 ; −68,96099, parc Sierra Gorda Este (Enel) |
| Son nom | **SGE-39** sur le plan officiel du parc |
| Machines | le parc en compte 56, raccordées en décembre 2016, en exploitation officielle depuis avril 2018 ; 17 ont été lues |
| Écart | **13,5° à gauche** de ses quatre plus proches voisines (17,5 à 11,2°, à 95 %) |
| Depuis | début 2020 au moins sur nos images, 2017 d'après Google Earth |
| Images | satellite CBERS-4A, 2 m par pixel, INPE, [CC BY 4.0](https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L4-DN-1), gratuites et sans compte |

## Comment elle a été trouvée

1. **Repérée.** Sur 342 machines d'Amérique du Sud lues en 2025 et 2026, deux remplissaient toutes les conditions. Celle-ci en était une. L'autre, au Brésil, [n'a pas été confirmée](protocole_solutions.md#essais-23-et-24-résultat--léolienne-du-brésil-nest-pas-confirmée).
2. **Revue sur d'autres satellites.** Lue à l'œil par une IA sur Google Earth, sans savoir laquelle était suspecte : −10°, sept dates sur sept du même côté, de 2017 à 2023 ([essai 23](protocole_solutions.md#essai-23-résultat--léolienne-du-chili-est-retrouvée)).
3. **Retrouvée sur cinq ans d'images neuves.** Règle et seuils publiés avant d'ouvrir les images : quatre critères, quatre tenus ([essai 56](protocole_solutions.md#essai-56-résultat--tenu-léolienne-du-chili-est-de-travers-depuis-des-années)).

## Pourquoi on y croit

| On pourrait dire... | Ce que montrent les 40 dates neuves |
|---|---|
| « C'est un hasard » | 36 dates sur 40 du même côté ; aucun des 20 000 tirages au sort n'atteint cet écart |
| « C'est le relief : le vent y est dévié » | l'écart tient par vent d'est (−17,0°, 20 dates) et par vent d'ouest (−13,5°, 15 dates). Une colline dévie rarement les deux du même côté |
| « C'est une voisine qui est de travers » | il existe face à chacune des quatre : −6,4°, −13,6°, −14,1° et −18,3° |
| « Toutes les machines font ça » | parmi les 16 autres, la plus écartée est à 8,3° |
| « Il n'y avait pas de vent » | à 5 m/s ou plus : 19 dates sur 19, en comptant 2025 et 2026 *(vu après coup)* |
| « L'outil lit mal » | le rotor seul donne −14,2°, l'ombre seule −13,0° *(vu après coup)* |

![Les dates superposées, le vent en haut : le trait de la suspecte penche](chili_superposition.png)

*Les images de 2020 à 2025 superposées et tournées pour que le vent vienne toujours du haut. Cette vue aide à comprendre ; elle est trop floue pour servir de preuve.*

## Ce qu'on peut dire, et ce qu'on ne peut pas

**On peut dire** : cette éolienne est durablement orientée autrement que ses voisines. L'outil l'a trouvée par l'image seule, puis retrouvée sur des images jamais vues.

**On ne peut pas dire qu'elle est mal réglée comme un fait établi.**

- **Rien n'a été mesuré au sol.** Une girouette mal calée est l'explication la plus simple, pas la seule possible. [Aucun document public trouvé](#ce-que-disent-les-documents-publics-du-parc) ne parle d'un défaut.
- **L'énergie perdue n'est pas connue.** Pour une éolienne type décalée en permanence de 10 à 15°, le [calcul](solutions.md#ce-que-rapporte-une-machine-réalignée) donne 1 à 7 % de production par an.
- **La taille exacte est incertaine** : 6° face à la voisine la plus proche, 18° face à une autre.
- **C'est un cas sur environ 37 000 machines lues**, dont 23 000 vues à assez de dates. Il montre que c'est possible, pas que l'outil trouve toutes les machines mal alignées.

## Ce que disent les documents publics du parc

Cherché le 29 décembre 2026 : registre du gestionnaire du réseau électrique, registre de contrôle environnemental, presse, thèses. **Rien ne confirme un défaut, rien ne l'écarte non plus.**

| Trouvé | Source | Ce que ça apporte |
|---|---|---|
| **Son nom officiel : SGE-39** | plan et coordonnées officiels du parc | sa position officielle est à 7 m de la nôtre, la machine suivante à 541 m : aucun doute sur l'identité. Le plan n'indique rien de particulier pour elle |
| Elle tournait en novembre 2017 | [essai de puissance d'Enel](https://api-infotecnica.coordinador.cl/v1/unidades-generadoras/1969/documentos/), capture d'écran du système du parc | 119,9 kW, dans la fourchette des autres ; quatre machines n'affichaient rien, pas elle |
| Des inspecteurs sont passés à son pied presque chaque mois | [suivi des oiseaux](https://snifa.sma.gob.cl/UnidadFiscalizable/Ficha/11655), seize passages datés entre avril 2018 et février 2020 | aucune remarque sur elle. Le dernier rapport écrit « en maintenance » pour trois autres machines (SG15, SG16, SG23) ; les premiers n'emploient jamais ces mots |
| Ni contrôle, ni sanction | [registre de l'autorité environnementale](https://snifa.sma.gob.cl/UnidadFiscalizable/Ficha/11655) | zéro inspection, zéro procédure. Ce registre suit l'environnement, pas les réglages |
| Le parc est surveillé à distance | [KK Wind Solutions, 2021](https://www.bindt.org/News/November-2021/enel-strikes-agreement-with-kk-wind-solutions/) | site pilote d'Enel pour surveiller multiplicateurs, roulements et génératrices. L'orientation n'est pas citée |
| Deux capteurs de vent par machine | description du constructeur, au même registre | l'orientation suit ces capteurs, posés sur la nacelle : s'ils sont mal calés, la machine se tourne mal sans le savoir. Mais deux capteurs en désaccord peuvent aussi se remarquer |

**Pas trouvé** : un relevé de production machine par machine, un rapport de maintenance, un article sur cette machine. Les mesures brutes des essais de 2017 étaient en ligne ; leurs liens ne marchent plus. Le dossier d'étude environnementale refuse les visites automatiques et n'a pas été ouvert.

### Ce que ces documents ont fait vérifier

Les relevés de vent du parc montrent un creux chaque jour en fin de matinée, **à peu près quand le satellite passe** : le vent d'est de la nuit laisse la place au vent d'ouest. La machine était-elle seulement en retard sur ses voisines ? Non, d'après ce contrôle fait après coup, avec un vent calculé par modèle (ERA5) :

| Vent autour du passage | Dates | Écart | À gauche |
|---|---|---|---|
| stable | 9 | −18,2° | 8 |
| tourne vers la gauche | 39 | −13,1° | 36 |
| tourne vers la droite | 11 | −20,7° | 10 |

Une machine en retard serait à droite quand le vent tourne à gauche. Elle reste à gauche dans tous les cas. Le vent stable ne compte que neuf dates : c'est un indice de plus, pas une preuve.

## Les leçons

1. **Un seul vent ne prouve rien.** À Taïwan, deux machines passaient notre règle. La première ne s'écartait que par vent du nord, la seconde changeait de côté d'un vol à l'autre : ni l'une ni l'autre n'est un défaut ([essai 53](protocole_solutions.md#essai-53-résultat--deux-machines-passent-la-règle-aucune-nest-mal-réglée)). `eolien offsets` peut maintenant le vérifier seul ([essai 57](protocole_solutions.md#essai-57-résultat--tenu-la-commande-distingue-un-gros-défaut-dun-vent-local)).
2. **Il faut des dizaines de dates**, donc un satellite qui repasse souvent, même moins fin : 2 m par pixel ont suffi.
3. **Il faut regarder à quelle heure passe le satellite.** Ici, il passe quand le vent bascule. Sans vérifier, on peut prendre une machine lente pour une machine de travers.
4. **Il faut garder des images jamais regardées** pour le contrôle. C'est ce qui sépare une trouvaille d'une coïncidence.
5. **Le compteur ne remplace pas l'image** : les machines de Taïwan qui perdent de la production ne sont pas plus souvent de travers que les autres ([essai 54](protocole_solutions.md#essai-54-résultat--les-pertes-de-production-ne-viennent-pas-de-lorientation)).

## Refaire le calcul

Sans télécharger d'image, depuis les lectures publiées :

```bash
python scripts/131_chile_unread_years.py juger     # les quatre critères
```

```bash
python scripts/131_chile_unread_years.py figure    # le graphique
```

```bash
python scripts/133_chile_public_papers.py juger    # le numéro officiel, et le vent qui tourne
```

Pour relire les images elles-mêmes (environ 9 Go) : [`reproduire.md`](reproduire.md).

# Marge d'erreur : protocole

Écrit et publié le 27 décembre 2026, avant de mesurer le résultat. La règle, les marges et les critères ne changent plus ensuite. Marges livrées dans la **1.5.1**, sur décision du responsable.

## Le problème

Chaque lecture porte une marge (`half_width_90_deg`) qui doit contenir la vraie orientation 9 fois sur 10. Celles de la 1.5.0 ont été réglées sur d'anciens réseaux.
Contre le laser, en Estonie, elles tiennent dans 95 % des cas. Sur les photos du monde annotées à l'œil, 78 %.

L'œil se trompe aussi. Avant de corriger, il faut savoir qui est en cause.

## Deux moitiés, fixées avant de regarder

Les lieux des 2 344 photos sont coupés en deux par l'empreinte SHA-256 de leur nom : premier octet pair, **réglage** ; impair, **contrôle**. Un lieu n'est donc jamais des deux côtés.

- Le diagnostic et le réglage ci-dessous n'utilisent que la moitié réglage : 132 photos annotées, 120 lieux.
- La moitié contrôle (105 photos, 98 lieux) et l'Estonie servent à juger, une seule fois.

Trois séances d'annotation à l'aveugle existent sur ces photos (`data/libre_jugements.csv`, `dinov3_jugements.csv`, `gros_plan_jugements.csv`). Toutes servent, avec tous leurs regards. On garde les
cas tirés au sort et les lectures suspectes, chacune comptée pour sa vraie part.

**Ce que je savais déjà de la moitié contrôle** : le chiffre publié de 78 % portait sur les deux moitiés. Par soustraction, les anciennes marges y font donc moins bien que dans la moitié réglage.

## D'où vient l'écart

Quand on regarde deux fois la même photo, les deux réponses diffèrent de 3° en médiane, et de plus de 7° une fois sur cinq. Ce désaccord mesure le bruit de l'œil. En le retirant, on obtient l'erreur de l'outil.

| Moitié réglage | Ensemble | Lectures nettes (marge de 5 à 8°) | Autres (marge de 11 à 13°) |
|---|---|---|---|
| la marge actuelle contient l'annotation | 81 % | 72 % | 92 % |
| **la marge actuelle contient le vrai axe**, bruit de l'œil retiré | **90 %** (85 à 95) | **86 %** (78 à 94) | **96 %** (91 à 99) |
| 9 erreurs de l'outil sur 10 sont sous | | 8° | 9° |

- **La moyenne basse vient surtout de l'œil.** Neuf erreurs de l'œil sur dix sont sous 6°. Même un outil parfait n'obtiendrait que 94 %.
- **L'outil a quand même un défaut, que la moyenne cache** : ses marges sont mal réparties. Trop étroites pour les lectures nettes, plus de la moitié du total, et trop larges pour les autres.
  Une lecture très nette n'est presque pas plus précise qu'une autre.
- **Contrôle de la méthode.** Les mêmes réseaux (1.4.0), avec les mêmes marges, ont été annotés à deux séances. L'annotation tombait dans la marge 93 fois sur 100 à la première, 74 à la seconde. Bruit retiré :
  94 % (90 à 97) et 88 % (81 à 94). L'essentiel de l'écart entre les deux venait donc de l'œil ; il en reste peut-être une partie.
- **Ce partage dépend d'une hypothèse** sur la forme des erreurs. Celle retenue (souvent petites, parfois grandes) décrit nettement mieux les données. Avec une loi normale, les marges actuelles tomberaient à
  84 % : jusqu'à 6 des 9 points manquants viendraient alors de l'outil.

## La règle

1. Deux classes au lieu de cinq : lectures nettes (confiance d'au moins 0,9925 quand machine et ombre concordent), et les autres.
2. Pour chacune, la plus petite marge, par demi-degré, qui contient le vrai axe dans 90 % des cas, bruit de l'œil retiré. Moyenne sur 1 000 rééchantillonnages des lieux, pour tenir compte du petit nombre de cas.
3. Le calcul est fait avec les deux formes d'erreur, et **la marge la plus large est gardée** : 4 cas tirés au sort sur 10 sont illisibles à l'œil, et là rien ne se vérifie.
4. Une lecture seule, sans ombre, n'est jamais annoncée plus fine que deux lectures qui concordent.

| Marge à 90 % | Avant | Après |
|---|---|---|
| machine et ombre concordent, lecture nette | 5,7 à 7,6° | **9,5°** |
| machine et ombre concordent, autres | 12,9° | **11°** |
| une seule lecture, les deux classes nettes | 5,4 et 7,1° | **9,5°** |
| une seule lecture, autres | 11,4° | 11,4° |
| repêchées par `--close-up` | 14,4° | 14,4°, non réexaminée |
| moyenne sur les 2 003 lectures acceptées du monde | 9,4° | 10,2° |

Seul `calibration.json` change. Aucun réseau, aucun seuil, aucune ligne de calcul : les directions et les statuts restent identiques, ce qu'un test vérifiera.

## Les critères

Jugement sur la moitié contrôle et sur l'ensemble principal estonien (mêmes couples que [protocole_laser.md](protocole_laser.md), lectures de la 1.5.0 ; un demi-tour compte comme un raté).

1. **Monde** : le vrai axe est dans la marge, bruit de l'œil retiré, dans au moins **87 %** des cas.
2. **Monde, chaque classe** : au moins **83 %** pour les lectures nettes, et autant pour les autres.
3. **Estonie, avec l'heure** : au moins **90 %** des écarts au laser sous la marge.
4. **Estonie, sans l'heure** : au moins **90 %**.
5. **Directions et statuts identiques**, scène par scène, avec l'ancien et le nouveau fichier.

Les seuils 1 et 2 sont sous 90 % parce que l'échantillon est petit : à 2 ou 3 points près, le hasard seul fait varier la mesure. D'après des simulations sur ce plan, des marges justes passent presque toujours. Si l'outil se
trompait de 50 % de plus que dans la moitié réglage, elles échoueraient 3 fois sur 4 ; de 30 % de plus, 3 fois sur 10 seulement.

**Tous tenus** : les nouvelles marges sont proposées au responsable. **Un seul manque** : elles ne sont pas livrées, et le résultat est publié tel quel.

Sont donnés aussi, sans critère : la part des annotations dans la marge (la mesure publiée jusqu'ici), la même analyse avec une loi normale, et un score qui pénalise autant les marges trop larges que les ratés.

## Limites connues d'avance

- **Une marge énorme passerait ces critères.** C'est pourquoi les largeurs sont écrites ici, avant.
- **Une erreur que l'œil refait à chaque regard** est comptée à l'outil : cela élargit la marge. Une erreur que l'œil et l'outil font ensemble reste invisible : cela la rétrécirait. Seul un laser ou un capteur la verrait.
- **Les images illisibles à l'œil ne sont pas jugées**, alors que l'outil en accepte. Son erreur y est peut-être plus grande.
- L'annotateur est une IA (Claude), pas une personne.
- L'Estonie est photographiée d'avion. Les anciennes marges y tenaient déjà : ces critères vérifient surtout qu'on n'abîme rien.
- Les réseaux `models/monde/` et les machines repêchées par `--close-up` gardent leurs marges, non vérifiées avec la 1.5.0.

```bash
python scripts/58_margins.py regler --out results/marges_reglage.json      # diagnostic et marges, moitié réglage seulement
python scripts/58_margins.py juger --out results/marges_jugement.json      # moitié contrôle et Estonie
python scripts/58_margins.py verifier                                      # rien d'autre que la marge ne change
```

## Résultat : les cinq critères sont tenus, le gain est modeste

Mesuré une seule fois, le 27 décembre 2026, après la publication de ce qui précède (commit `7d893dd`). Entre parenthèses, l'intervalle à 95 %.

| Critère | Demandé | Avant | Après | |
|---|---|---|---|---|
| 1. Monde, moitié contrôle : vrai axe dans la marge, bruit de l'œil retiré | 87 % | 90 % (83 à 94) | **92 %** (85 à 96) | tenu |
| 2. Idem, lectures nettes | 83 % | 90 % (82 à 95) | **95 %** (91 à 98) | tenu |
| 2. Idem, autres lectures | 83 % | 90 % (74 à 97) | **86 %** (69 à 96) | tenu, à la limite |
| 3. Estonie, laser, avec l'heure (189 lectures) | 90 % | 95 % (92 à 97) | **96 %** (94 à 99) | tenu |
| 4. Estonie, laser, sans l'heure (198 lectures) | 90 % | 89 % (84 à 93) | **95 %** (91 à 98) | tenu |
| 5. Directions, statuts, motifs : 50 scènes simulées, 450 machines | identiques | | **0 différence** | tenu |

Sans critère, la mesure publiée jusqu'ici, annotation à l'œil prise au mot :

| L'annotation est dans la marge | Avant | Après |
|---|---|---|
| moitié contrôle, 93 cas tirés au sort | 83 % | 87 % |
| les 89 cas du chiffre de 78 %, deux moitiés mêlées, dont une a servi au réglage | 78 % | 84 % |

**Ce que cela montre :**

- **Le 78 % venait surtout de l'œil**, avec l'hypothèse retenue sur la forme des erreurs. Bruit retiré, les anciennes marges contenaient déjà le vrai axe dans 90 % des cas, dans les deux moitiés.
- **Là où le laser donnait un peu moins de 90 %, on est au-dessus** : sans l'heure de la photo, 95 % au lieu de 89 %.

**Ce que cela ne montre pas :**

- **Le défaut de répartition ne se confirme pas nettement.** Dans la moitié contrôle, les anciennes marges tiennent aussi bien pour les lectures nettes que pour les autres (90 %).
- **Passer de 12,9 à 11° pour les lectures moins nettes n'y est pas confirmé non plus** : 86 % au lieu de 90. Le hasard suffit à l'expliquer (41 photos), et les deux moitiés réunies donnent 92 % (86 à 96). Garder 12,9° serait plus
  prudent, mais ce choix viendrait après avoir vu le résultat : il revient au responsable.
- **Les nouvelles marges sont plus larges que nécessaire en Estonie avec l'heure.** Le score qui pénalise largeur et ratés y est un peu moins bon : 45,0 au lieu de 43,9 (sans l'heure : 67,7 au lieu de 65,3).
- **Trois lectures de la moitié contrôle s'écartent de 55 à 89° de l'annotation**, toutes dans la classe la moins nette. Une marge de 11° ne protège pas de ces erreurs franches, l'ancienne non plus.
- **Avec une loi normale**, on trouve 81 % avant et 83 % après. Elle décrit mal ces trois grands écarts.

**Correction après la mesure.** Le calcul avec la loi normale, donné sans critère, échouait sur un des grands écarts : une densité trop petite pour la machine. Il a été refait en logarithmes. Aucun critère, aucune marge et aucun
chiffre de la loi principale n'en dépend : ils sont identiques avant et après.

**Une erreur publiée, trouvée en chemin.** Le « 71 % avec la 1.4.0 » du README et du protocole des images libres était calculé avec les marges de la 1.3.1, restées dans le fichier de lectures. Avec celles que la 1.4.0 livrait
vraiment, c'est 77 %. La 1.5.0 n'avait donc pas amélioré ce chiffre.

**Confirmé ensuite sur 458 machines jamais vues**, en Espagne surtout, contre le laser, critères fixés d'avance : 94 % avec l'heure (92 à 96), 93 % sans (90 à 95), et 92 % pour les lectures moins nettes. Les anciennes marges y donnaient 93 et 87 % ([cinquième essai laser](protocole_laser.md)).

Chiffres : `results/marges_reglage.json`, `results/marges_jugement.json`. `tests/test_published.py` les recalcule à chaque modification du dépôt.

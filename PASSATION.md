# Passation

Mis à jour le 27 décembre 2026, version 1.5.0, `main` au commit `05865c8`.

## Objectif

Lire vers où sont tournées les éoliennes sur des images satellite ou aériennes, pour des milliers de machines, sur un ordinateur ordinaire.
Projet personnel, gratuit et ouvert (MIT). **La priorité est le fond : un modèle performant et robuste, avec des preuves.** La vitrine passe après.

## En cours

| Tâche | Branche | Depuis |
|---|---|---|
| Demandé par le responsable : inventaire approfondi de toutes les données gratuites utilisables (images, positions, orientations vraies) | `claude/vigilant-curie-a34xwr` | 27 décembre 2026 |
| Demandé par le responsable, point choisi par Claude : cinquième essai laser, en Espagne, aux Canaries, en Flandre, au Luxembourg et au Japon. Photo et laser du même vol, pays jamais lus par l'outil. But : juger contre une mesure physique, sur des images neuves, la 1.5.0, ses nouvelles marges et les réseaux `models/monde/` (suite des points 1, 5 et 7) | `claude/vigilant-curie-a34xwr` | 27 décembre 2026 |

**En attente du responsable** : la demande de fusion des nouvelles marges d'erreur, même branche. Ni fusionnée, ni numéro de version changé.

## État actuel

- **Version 1.5.0 livrée** et fusionnée dans `main`.
- **Marges d'erreur refaites, pas encore fusionnées** (`docs/protocole_marges.md`) : 9,5° pour les lectures nettes, 11 à 11,4° sinon. Cinq critères tenus sur cinq, gain modeste. Le 78 % venait surtout du bruit de l'annotation à l'œil.
- **Fonctionnement** : quatre petits réseaux, deux pour la machine, deux pour son ombre. Les deux lectures sont réunies ; si elles se contredisent, la machine part « à vérifier ».

| Ce qui est mesuré avec la 1.5.0 | Résultat |
|---|---|
| Monde, 2 344 photos de 0,3 à 0,6 m | 85 % acceptées ; environ 2 % d'erreurs franches (0,6 à 7,0) |
| Estonie, photos d'avion contre laser, avec l'heure | 189 acceptées sur 226 ; écart médian 2,7° |
| Californie, laser, beaucoup de petites machines | 454 acceptées sur 586 ; 7,3° ; 14 lectures à l'envers |
| France, satellite à 1,5 m | 898 acceptées sur 1 869 (48 %) |
| Capteurs des machines, satellite à 1,5 m | 18 lectures seulement ; 2,6° et 3,5° selon le parc |
| 877 endroits sans éolienne | 0 machine inventée ; 133 « à vérifier » |
| Marge à 90 %, nouvelles valeurs | laser estonien 96 % avec l'heure, 95 % sans ; monde, moitié contrôle : 92 % (85 à 96), bruit de l'œil retiré |

Détail et réserves : `docs/protocole_libre.md`. Vue d'ensemble : `README.md`, `docs/etude.md`.

**Pas remesuré avec la 1.5.0** : examen des 40 pays (1.3.0), 99 images Maxar, `eolien find`, justesse de `--close-up`, vitesse.

## Reste à faire, par priorité

1. **Marge d'erreur : ce qui reste après la refonte.**
   - *Décision du responsable* : fusionner, et sous quel numéro. Deux « 1.5.0 » auraient sinon des marges différentes.
   - Lectures les moins nettes : 86 % dans la marge au lieu de 90 sur la moitié contrôle, 41 photos seulement. Garder 12,9° au lieu de 11 serait plus prudent, mais ce serait un choix fait après coup.
   - Marges de `--close-up` et de `models/monde/` : non vérifiées avec la 1.5.0.
   - Piste : l'écart entre la machine et son ombre, propre à chaque lecture, prédit sans doute mieux l'erreur que la netteté. Il n'est pas dans les fichiers publiés : il faudrait relire les photos en le gardant.
   - La moitié contrôle a maintenant servi : un prochain réglage devra se juger sur d'autres photos.
2. **Lire un parc entier d'un coup**, pour les images à 1,5 m où la moitié des machines sont refusées. C'est un pari. Danger : masquer la machine mal orientée, celle qu'on cherche. Lire d'abord
   « Règles de conception à ne pas défaire » dans `docs/exploitation.md`.
3. **Prouver la précision sur satellite fin (50 cm).** *Bloqué : demande au responsable.* Trois images existent aux dates où les capteurs mesuraient : Kelmarsh (5 juin 2016), La Haute Borne (3 août 2015 et 24 août 2016).
   Elles ne sont pas gratuites. Autre voie : un exploitant qui partage ses mesures. Voir « Autres mesures publiques examinées » dans `docs/etude.md`.
4. **Tester `eolien offsets` sur un vrai défaut d'alignement connu.** Jamais fait. Il faut un exploitant.
5. **Remesurer avec la 1.5.0** ce qui ne l'a pas été (liste ci-dessus).
6. **Faire annoter un échantillon par des personnes.** Tout est annoté par une IA, et plus d'un tiers des cas du dernier examen sont illisibles.
7. **Confirmer ailleurs le gain sur les petites machines**, mesuré seulement en Californie. L'Espagne conviendrait, mais les fichiers laser sont à télécharger à la main (voir les pièges).
8. **Petites retouches de `docs/etude.md`** : la section « Suite proposée », point 2, date d'avant la 1.5.0 ; « Limites » parle de 15 lectures de capteurs, il y en a 18.

À faire par le responsable : rendre le dépôt public (Settings → General → Change visibility). Il était encore privé le 27 décembre 2026.

## Décisions prises, et pourquoi

| Décision | Pourquoi |
|---|---|
| **Règle et critères écrits et poussés avant de mesurer**, résultat publié même s'il est mauvais | Sinon les chiffres se choisissent tout seuls. Voir `docs/protocole_*.md` |
| **Le responsable décide** de toute nouvelle version et de toute fusion | Il a adopté la 1.3.0 malgré trois critères manqués, en le sachant |
| **Les images à usage non commercial sont utilisables, apprentissage compris** (27 décembre 2026 ; remplace la règle inverse) | Le responsable : pas d'usage commercial, rien à vendre. Des réseaux appris dessus portent la mention « non commercial » ; le code et les autres réseaux restent sous MIT |
| Petits réseaux, pas DINOv3 ni JEPA | Essayés : pas de gain suffisant dans la chaîne complète (`docs/protocole_dinov3.md`, `docs/etude.md`) |
| 1.5.0 : le premier réseau (`hub`) est la moyenne de l'ancien et du nouveau | Le nouveau seul croyait voir des machines sur du terrain nu |
| `--close-up` éteint par défaut | Un critère manqué sur quatre : le gain en Inde |
| Pas de refus automatique des petites machines sans l'heure | Essayé : 13 % de bonnes lectures perdues, 10 % permis (`docs/protocole_petites.md`) |
| Données gratuites d'abord ; pas de dossier à l'ESA | Projet personnel, sans budget |
| Le voisinage et le vent choisissent entre deux sens opposés, jamais l'angle | Un parc turc avait de vraies machines opposées ; un consensus les aurait « corrigées » |

## Lancer et tester

Python 3.11 ou plus. Pour utiliser l'outil seulement :

```bash
pip install .
eolien selftest
eolien run scene.tif --positions parc.csv --acquired 2024-03-07T17:32:00Z --out resultats/
```

Pour développer :

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[train,dev]"
ruff check . && mypy && pytest -q      # moins de deux minutes
```

GitHub refait ces contrôles à chaque envoi, exige 90 % de couverture, et vérifie l'image Docker sans PyTorch.

Refaire les chiffres du dernier examen mondial, sans image :

```bash
mkdir -p runs && python scripts/57_open_exam.py --out runs/bilan.json
```

Apprentissage et examens complets : `docs/reproduire.md`. Les commandes de sa section 7 (réseaux 1.5.0) regroupent celles réellement lancées, mais **n'ont pas été rejouées d'un bout à l'autre sous cette forme**.

Retrouver les réseaux de la 1.4.0, pour comparer :

```bash
mkdir -p runs/poids140      # runs/ est ignoré par git
for n in hub.onnx yaw.onnx shadow_hub.onnx shadow_yaw.onnx calibration.json; do git show 9b88907:src/eolien/weights/$n > runs/poids140/$n; done
eolien run scene.tif --positions parc.csv --models runs/poids140 --out runs/r140/
```

## Pièges connus

**Travail à deux comptes**
- **Une tâche « en cours » n'est visible de l'autre compte qu'une fois committée et poussée.** Pour voir celles des autres branches :
  ```bash
  git fetch origin
  for b in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin | grep -v 'HEAD\|^origin$'); do echo "== $b"; git show "$b:PASSATION.md" 2>/dev/null | sed -n '/^## En cours/,/^## État/p'; done
  ```
- **Les images ne sont pas dans le dépôt.** Celles des examens (plusieurs dizaines de Go) étaient dans une machine temporaire et seront perdues. Seules les lectures et annotations restent, dans `results/` et `data/`.
  Relire une image avec un nouveau modèle demande donc de la retélécharger (`docs/reproduire.md`).
- La branche `claude/great-archimedes-dhsb6m` est ancienne et entièrement contenue dans `main`.

**Mesures**
- **Une annotation à l'œil n'est pas la vérité** : deux regards sur la même photo diffèrent de 3 à 4° en médiane. Tout pourcentage « dans la marge » jugé à l'œil doit être corrigé de ce bruit (`scripts/58_margins.py`).
- Dans `results/libre_lectures.csv`, `avant_marge` contient les marges de la 1.3.1 et `apres_marge` celles d'avant décembre 2026, pas celles livrées aujourd'hui.
- **Changer un réseau** oblige à mettre à jour ses empreintes dans `docs/protocole_libre.md` : `tests/test_published.py` les compare. Il faut aussi remplacer le `.pt` correspondant dans `models/`.
- **Tester les endroits vides à chaque nouveau réseau** (`scripts/45_close_up_exam.py vides`). Cet oubli a failli faire livrer un modèle qui doutait trois fois trop.
- Les photos du monde, la Californie et l'Estonie ont déjà servi à plusieurs examens. Plus on y choisit de versions, plus leurs chiffres deviennent flatteurs.
- **Recopier des annotations à la main crée des erreurs** : c'est arrivé trois fois. Les écrire une seule fois, dans un fichier.
- En Californie, la photo et le laser ont 1 h 30 d'écart en moyenne : cet essai juge le sens, pas la précision en degrés.
- Dans les fichiers `results/libre_*`, `v150` est la 1.5.0, et `candidate` la première version, **non livrée**.

**Usage**
- Sans l'heure de la photo, l'ombre n'est pas lue : moins de machines acceptées, et de petites machines lues à l'envers.
- Ne pas mélanger deux versions dans une même série de dates pour `eolien offsets`.
- `eolien run` refuse d'écraser un résultat : ajouter `--resume` ou `--overwrite`.

**Données extérieures**
- Le site espagnol du laser (CNIG) est protégé contre les robots : ne pas contourner, le téléchargement se fait à la main.
- Les images fMoW ne doivent pas être redistribuées. Les réseaux appris dessus sont utilisables, avec la mention « non commercial » (voir les décisions).

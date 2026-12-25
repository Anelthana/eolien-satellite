# Journal des versions

## 1.3.0rc3 (candidate, non livrée)

La version livrée reste la 1.2.0, au commit `ab8704e`. La décision revient au responsable du projet : voir le tableau du README.

- **Les réseaux du paquet n'ont plus rien appris d'images à usage non commercial.** Ce sont ceux de la 1.3.0rc1, avec le code de la 1.3.0rc2. Aucune erreur franche sur les deux bancs d'essai, un intervalle à 90 % qui tient dans le monde (93 %), mais 68 % de machines acceptées au lieu de 77 %.
- Les réseaux de la 1.3.0rc2, appris aussi sur fMoW, sont dans `models/monde/` : `--models models/monde`.
- Les lectures des trois versions sur les deux bancs d'essai sont publiées. Un test refait les taux annoncés à partir d'elles, à chaque modification du dépôt.
- Corrigé : l'écart médian de la 1.2.0 à SMARTEOLE est de 1,9°, et non 1,8°, qui ne portait que sur six des sept machines. Les conclusions ne changent pas.

## 1.3.0rc2 (candidate, non livrée)

Cette candidate manque deux des huit critères fixés d'avance ; un contrôle fait ensuite sur des photos neuves montre pourtant qu'elle est plus précise que
la 1.2.0.

### Modifié
- **Machine et ombre sont réunies en une seule lecture**, au lieu d'un simple contrôle. Erreurs franches parmi les lectures acceptées : 0 % au lieu de 4,0 % dans le monde, 0,1 % au lieu de 1,6 % en France.
- **L'angle de visée n'est plus nécessaire** : l'inclinaison des mâts est mesurée sur l'image. Un écart de calage de 12 à 25 m entre l'image et les positions est corrigé aussi.
- **Quatre réseaux neufs**, appris aussi sur des machines de 50 pays. 77 % des machines acceptées dans le monde, au lieu de 61 %.
- Sans ombre là où le soleil en impose une, la machine part en vérification.
- Seuils d'acceptation : confiance de 0,7 pour les deux lectures réunies, 0,8 pour la machine seule (0,6 auparavant).

### Ajouté
- `eolien sheet` : planches des machines à vérifier à l'œil.
- `eolien offsets` : défauts d'alignement persistants, sur plusieurs dates.
- `eolien find` : recherche des machines sans liste de positions, **à l'essai** (78 % retrouvées, 90 % attendus).
- Lecture automatique des métadonnées Airbus, Maxar, Planet et STAC (`--no-metadata` pour s'en passer).
- Champs `machine_yaw_deg`, `machine_confidence`, `shadow_presence`, `hub_height_m`, `read_from`.
- Colonne `hub_height` facultative dans la liste des positions.
- Deux bancs d'essai à règles publiées d'avance, annotations et chiffres compris : `docs/protocole_vent.md`, `docs/protocole_monde.md`.
- Seconde validation sur capteurs, à La Haute Borne (`docs/protocole_haute_borne.md`), et calage du nord des nacelles par les sillages (`scripts/33_north_by_wakes.py`).

### À savoir avant de mettre à jour
- **Donnez l'heure de prise** : sans elle, pas d'ombre, donc moins de machines acceptées.
- Les confiances ne se comparent pas à celles de la 1.2.0.
- L'intervalle à 90 % est un peu étroit : 87 % mesurés sur l'examen mondial, 80 % sur 99 images Maxar.
- Les réseaux ont en partie appris sur l'archive fMoW, à usage non commercial : point de droit à vérifier avant un usage commercial (README).

## 1.3.0rc1 (candidate, non livrée)

Commit `c579b70`. Même méthode, sans les images fMoW ; ses réseaux sont repris par la 1.3.0rc3. Elle manque deux critères sur cinq de `docs/protocole_vent.md`.

## 1.2.0

### Modifié
- **Nouveaux réseaux de lecture**, appris aussi sur 7 300 machines réelles vues par satellite (IGN – ORTHO-SAT Pléiades et SPOT, Licence Ouverte) et 3 800 lieux sans éolienne. À 1,5 m : 59 % de lectures acceptées au lieu de 34 %, 1 erreur franche sur 499 lectures jugées au lieu de 5 sur 311. *(Chiffre trop flatteur, corrigé depuis : environ 1,6 %, voir `docs/protocole_vent.md`.)*
- **Beaucoup moins de machines vues à tort** sur un emplacement vide : 2 % au lieu de 14 % à 0,5 m, 1 % au lieu de 6 % à 1,5 m.
- Marges d'erreur recalculées sur 432 images annotées, dont Pléiades et SPOT.
- Rien ne change dans les commandes, les champs de sortie ni les seuils.

### À savoir avant de mettre à jour
- Les confiances sont plus élevées qu'en 1.1.0 : ne comparez pas les deux versions sur ce champ.
- Vues très obliques : une erreur de 65° acceptée sur 99 images Maxar. Sans angle de visée, 14 % d'inversions parmi les lectures acceptées, contre 8 %.
- Version adoptée par décision du responsable du projet, après l'échec d'un critère fixé d'avance et la réussite d'un second test : `docs/protocole_images_reelles.md`.

## 1.1.0

### Corrigé
- **Image Docker inutilisable depuis la 1.0.0** : une bibliothèque système manquait et aucune scène ne pouvait être lue. L'intégration continue y lance maintenant `eolien selftest`.
- Azimut de visée fourni à l'envers (conventions opposées selon les fournisseurs) : la chaîne le détecte sur l'image, corrige et prévient. Auparavant, des azimuts faux pouvaient être acceptés.
- Angle de visée incohérent avec l'image : toute la scène part en vérification. Si seule la distance diffère, la hauteur de moyeu est signalée et le décalage mesuré est utilisé.
- Une position en double comptait deux fois dans la direction du parc.
- Surveillance : un lot sans aucune machine dans l'image levait une fausse alerte.

### Ajouté
- **Lecture de l'ombre** comme second avis indépendant (`--acquired`, ou `--sun-azimuth` et `--sun-elevation`) : dénonce les lectures contredites et retrouve des machines peu visibles. Débit : 26 éoliennes/s au lieu de 45 sans ce contrôle.
- Champs `shadow_yaw_deg`, `shadow_confidence`, `shadow_deviation_deg`.
- Statut `invalid` pour les positions impossibles ou en double ; réglages hors bornes refusés avant calcul.
- Champ `warnings` dans le rapport et dans la sortie de `eolien run`.
- `eolien selftest` : contrôle d'une installation, sans réseau.
- `requirements.lock` : versions figées avec empreintes, utilisées par l'image Docker.
- Écriture atomique des résultats ; `*.report.json` est écrit en dernier.
- Analyse statique, typage et seuil de couverture (90 % du code de production) en intégration continue.

## 1.0.1
- Règle « contredit le parc », après validation sur les nacelles SMARTEOLE.

## 1.0.0
- Première version complète : deux réseaux, contexte de parc et de vent, intervalles, traitement par lots.

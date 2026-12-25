# Journal des versions

## 1.3.0rc2 (candidate, non livrée)

Évaluation en cours, selon `docs/protocole_monde.md` et `docs/protocole_vent.md`. Les chiffres du README décrivent la 1.2.0, livrée au commit
`ab8704e`. La 1.3.0rc1 (commit `c579b70`) n'a pas tenu deux critères sur cinq : elle n'est pas livrée.

### Ajouté
- **Seconde validation sur capteurs** : La Haute Borne, 8 lectures à l'aveugle de la 1.2.0 à 1,5 m, écart médian de 2,8°, maximum de 5,4°, aucune inversion (`docs/protocole_haute_borne.md`).
- `scripts/33_north_by_wakes.py` : calage du nord des nacelles par les sillages, à partir des seules données SCADA.

## 1.2.0

### Modifié
- **Nouveaux réseaux de lecture**, appris aussi sur 7 300 machines réelles vues par satellite (IGN – ORTHO-SAT Pléiades et SPOT, Licence Ouverte) et 3 800 lieux sans éolienne. À 1,5 m : 59 % de lectures acceptées au lieu de 34 %, 1 erreur franche sur 499 lectures jugées au lieu de 5 sur 311.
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

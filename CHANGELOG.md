# Journal des versions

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

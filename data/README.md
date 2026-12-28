# Données : annotations, listes et vérités

Aucune image ici. Provenance et licences : [donnees.md](../docs/donnees.md).

| Fichier | Contenu |
|---|---|
| `catalogue_donnees.csv` | toutes les sources gratuites trouvées : licence, accès, nombre d'éoliennes |
| `satellite_vues.csv` | 1 179 vues satellite fines, orientations **à annoter** |
| `laser_points_machines.csv` | machines des relevés laser, et leur rôle. **`reserve` ne s'ouvre qu'une fois**, pour juger une version candidate |
| `laser_points_orientations.csv` | vraies orientations au laser, pour apprendre |
| `laser_points_jugements.csv` | gros désaccords du cinquième essai laser, regardés à l'aveugle |
| `etats_georisques.csv` | essais 21 et 22 : 16 accidents et 18 arrêts longs d'éoliennes, lus dans les documents publics de l'État, avec dates et adresse du document |
| `google_earth_cle.csv` | essai 16 : quelle machine de Wallonie se cache derrière chaque lettre. **Ne pas la donner au lecteur** |
| `google_earth_cle_sud.csv` | essai 23 : la même chose pour le Chili et le Brésil. **Ne pas la donner au lecteur** |
| `libre_jugements.csv`, `monde_jugements.csv`, `monde_duels.csv`, `vent_jugements.csv`, `gros_plan_jugements.csv`, `dinov3_jugements.csv` | lectures jugées à l'œil, à l'aveugle, pour l'examen du même nom |
| `real_labels_dev.csv`, `real_labels_test.csv` | photos aériennes annotées (LINZ) ; `dev` sert à régler, `test` à juger |
| `real_labels_satellite.csv`, `real_labels_oblique.csv` | images Maxar annotées |
| `ign_test_annotations.csv`, `ign_test2_annotations.csv` | images IGN annotées |
| `ign_turbines.csv`, `ign_parcs.csv`, `nz_turbines.csv` | positions d'éoliennes : France, parcs de France et années d'image disponibles, Nouvelle-Zélande |
| `spot_dates.csv` | heure de prise et vent de vues SPOT françaises |
| `annotation_repeatability.json` | la même vignette annotée deux fois : 1,8° d'écart médian |

**Toutes les annotations à l'œil sont faites par une IA (Claude)**, pas par un expert.

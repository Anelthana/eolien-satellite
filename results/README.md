# Résultats : quel fichier vient d'où

Aucune image ici : des lectures (une ligne par machine et par photo) et des bilans (`*_bilan.json`). Les bilans récents se refont depuis les lectures, sans rien télécharger, et `tests/test_published.py` le vérifie à chaque envoi.

| Fichiers | Contenu | Script | Texte |
|---|---|---|---|
| `libre_*` | examen de la 1.5.0 : monde, lieux vides, laser, capteurs, satellite à 25 cm | 55, 56, 57 | [protocole_libre](../docs/protocole_libre.md) |
| `monde_*`, `trois_versions.json` | essai mondial, versions 1.2.0 et 1.3.0 ; `monde_1.6.0.json` et `recherche_1.6.0.json` : le même et `eolien find`, refaits avec la 1.6.0 | 42 | [protocole_monde](../docs/protocole_monde.md) |
| `vent_*`, `maxar_1.3.0rc2.json`, `maxar_1.6.0.json` | essai France, par vent établi ; images Maxar, avec chaque version | 38, 25 | [protocole_vent](../docs/protocole_vent.md) |
| `find_*` | deux règles pour confirmer les machines de `eolien find`, sur 330 lieux neufs : la nouvelle n'est pas retenue | 84 | [protocole_corrections](../docs/protocole_corrections.md) |
| `gros_plan_*` | option `--close-up` ; `gros_plan_1.6.0.*` : refait avec la 1.6.0, une ligne par machine repêchée | 45 | [protocole_gros_plan](../docs/protocole_gros_plan.md) |
| `petites_sans_heure.*` | parade pour les petites machines, non retenue | 52 | [protocole_petites](../docs/protocole_petites.md) |
| `dinov3_bilan.json` | essai d'un grand réseau, non retenu | 50 | [protocole_dinov3](../docs/protocole_dinov3.md) |
| `marges_*` | marges d'erreur | 58 | [protocole_marges](../docs/protocole_marges.md) |
| `laser_passages.csv`, `laser_lectures.csv` | premier essai laser, Out Newton | 46, 47 | [protocole_laser](../docs/protocole_laser.md) |
| `laser_us*` | deuxième et troisième essais, Angleterre et Californie | 48, 49 | idem |
| `laser_estonie*` | quatrième essai, Estonie | 51 | idem |
| `laser_points*`, `laser_japon*` | cinquième essai, machines jamais vues | 59 | idem |
| `scada_*` | comparaison aux capteurs de nacelle, La Haute Borne et SMARTEOLE | 21 à 23, 33, 34 | [etude](../docs/etude.md), [protocole_haute_borne](../docs/protocole_haute_borne.md) |
| `meteo_seule*` | l'outil contre la météo seule | 66 | [etude](../docs/etude.md) |
| `blocages.json` | ce que l'outil ne sait pas faire | 61 | [blocages](../docs/blocages.md) |
| `moment_*`, `triple_lectures.csv` | deux images à quelques minutes | 62 | [solutions](../docs/solutions.md) |
| `cbers_reste_*` | les 86 parcs d'Amérique du Sud vus de 14 à 19 jours, lus pour chercher un autre exemple | 96 | [essai 25](../docs/protocole_solutions.md) |
| `cbers_*` | beaucoup de dates, satellite à 2 m ; `cbers_relief.csv` et `cbers_voisines.csv` viennent du script 65 | 63, 65 | idem |
| `grossier_*` | Sentinel-2 et VENµS | 64 | idem |
| `sans_exploitant_bilan.json` | relief, sillages, garde-fous de `eolien offsets` | 65 | idem |
| `annuel_*` | photos d'avion refaites chaque année, et contrôle au laser | 67, 69 | idem |
| `voisines_bilan.json` | comparer une machine à ses voisines du même jour, au lieu du parc entier | 70 | idem |
| `perte_annuelle.json` | ce que coûte un défaut sur un an | 68 | idem |
| `seule_*` | une machine seule dans son image, sans angle de visée ; `seule_oeil.csv` : 516 lectures de France jugées à l'œil par l'IA | 71 | idem |
| `pleiades_haute_borne_*` | deux images Pléiades à 0,5 m face aux capteurs de La Haute Borne | 72 | idem |
| `photo_haute_borne_*` | deux vols de 2014 face aux capteurs de La Haute Borne | 75 | idem |
| `haute_borne_girouettes.json`, `haute_borne_openoa.json` | les quatre machines étaient mal alignées jusqu'à l'automne 2014 : puissance selon la girouette, sans image | 76, 77 | idem |
| `france_lectures.csv.gz`, `france_machines.csv`, `france_vols.csv`, `france_bilan.json`, `france_relecture.json` | toute la France : 128 057 vues de 6 776 machines ; et ce que la relecture a demandé de recalculer | 74 | [protocole_france](../docs/protocole_france.md) |
| `france_disparues.json`, `france_presence.*` | machines signalées comme disparues, et leur contrôle à l'œil, à l'aveugle | 74, 80 | idem |
| `france_oeil.*`, `france_laser.*` | les trois machines les plus proches des conditions : à l'œil, puis au laser de l'IGN | 80, 81 | idem |
| `france_communes.csv`, `france_accidents.json` | les accidents publics se voient-ils sur les images ? | 82 | idem |
| `arretees_*`, `georisques_documents.csv.gz` | éoliennes arrêtées de France : candidates, hasard, lectures à l'œil et leur clé, témoins, documents lus, bilan ; liste des documents publics de tous les parcs suivis | 91 | [essai 20](../docs/protocole_solutions.md) |
| `bresil_*` | la machine du Brésil et une voisine, relues à l'œil et à l'aveugle sur CBERS-4A : clé, lectures, bilan (`apres_coup` : avec Google Earth, avant et depuis 2021) | 95 | [essai 24](../docs/protocole_solutions.md) |
| `danemark_*` | éoliennes danoises dont la production publique saute face à leurs voisines, et leur direction sur les photos de 2017 à 2025 | 97, 98 | [essai 27](../docs/protocole_solutions.md) |
| `etats_bilan.json`, `une_image_*` | pannes et accidents écrits par l'État, face aux images : bilans, vignettes lues à l'aveugle et leur clé (`controle` : après coup) | 92, 93 | [essais 21 et 22](../docs/protocole_solutions.md) |
| `pays_*` | Wallonie et Mecklembourg-Poméranie : lectures, voisines, bilan, machines disparues, contrôles à l'œil ; `pays_laser.*` : modèle d'altitude wallon ; `pays_relief.csv` : relief autour de la machine suspecte | 78, 80, 83 | [essais 14 et 15](../docs/protocole_solutions.md) |
| `google_earth_*` | les machines suspectes de Wallonie, de l'Illinois, du Chili et du Brésil, lues à l'aveugle sur Google Earth par Claude dans Chrome ; celle d'Allemagne, lue par l'outil | 88, 100 | [essais 16, 18, 23 et 26](../docs/protocole_solutions.md) |
| `pays_bas_*` | Pays-Bas : machines, lectures du laser et des photos prises une par une, écarts aux voisines, bilan, simulation. `pays_bas_suspectes.*` : liste faite après coup, qui ne prouve rien. `pays_bas_exemple.json` : photos de l'illustration | 99, 104 | [essai 28](../docs/protocole_solutions.md) |
| `britanniques_*` | Kelmarsh, Penmanshiel et Hill of Towie : lectures d'images, machines désignées, nord des nacelles, défaut par la puissance, écarts, bilan ; `britanniques_annees*` : Penmanshiel et Kelmarsh année par année | 100, 101, 103 | [essais 29 et 30](../docs/protocole_solutions.md) |
| `britanniques_controles.csv` | Penmanshiel et Kelmarsh : le défaut recalculé de sept façons, une ligne par année ; après coup | 107 | [essai 30, la cause](../docs/protocole_solutions.md) |
| `images_fines_prises.csv`, `images_fines_capteurs.csv` | les images Pléiades déjà prises sur quatre parcs à capteurs publics, et combien de nacelles y étaient immobiles | 108 | [solutions](../docs/solutions.md) |
| `suisse_defaut_impose.json`, `smarteole_defaut_impose.json` | deux éoliennes mises de travers exprès : ce que retrouvent le calcul par la puissance et `eolien offsets` | 109, 111 | [essais 33 et 35](../docs/protocole_solutions.md) |
| `danemark_alertes_*` | machines danoises jamais vues : alertes « à l'arrêt » et « disparue » face aux registres de l'État, contrôle à l'aveugle | 110 | [essai 34](../docs/protocole_solutions.md) |
| `danemark_disparues.csv` | machines danoises comparées entre 2017 et 2021 : vues ou non, date de radiation | 110 | [essai 36](../docs/protocole_solutions.md) |
| `danemark_commande_*`, `danemark_corrigee_*` | la commande `eolien stopped` jugée au Danemark : un verdict par photo, contrôle à l'aveugle, bilan ; avant et après sa correction | 113 | [essais 38 et 39](../docs/protocole_solutions.md) |
| `satellite_arret_*` | la même règle « à l'arrêt » sur des images satellite de 50 pays, lecture à l'aveugle | 112 | [essai 37](../docs/protocole_solutions.md) |
| `grand_parc_*` | un parc chinois de 134 machines : défaut de chacune par la puissance, bilan, essai sur un parc inventé ; `_trimestres.*` : après coup | 105 | [essai 31](../docs/protocole_solutions.md) |
| `deux_parcs_*` | un parc grec et un parc d'Irlande du Nord : défaut de chaque machine par la puissance, bilan, essai sur un parc inventé ; `_apres_coup.csv` : horloges et nord corrigés | 106 | [essai 32](../docs/protocole_solutions.md) |
| `kelmarsh_laser.csv` | le laser public du 30 novembre 2018 face aux nacelles de Kelmarsh | 102 | [essai 30](../docs/protocole_solutions.md) |
| `indiana_*` | l'éolienne de Hoosier et ses voisines sur les photos de l'État d'Indiana | 89 | [essai 19](../docs/protocole_solutions.md) |
| `usa_*` | États-Unis : machines, lectures des photos d'avion, passages du laser, machines retenues, relief, contrôle à l'œil, bilan | 85, 86, 80 | [essai 17](../docs/protocole_solutions.md) |
| `vitesse_1.6.0.json` | vitesse, mêmes images pour la 1.3.0 et la 1.6.0 | commande de `eolien run` | [mode d'emploi](../docs/exploitation.md) |
| `donnees_*`, `satellogic_vues.csv` | inventaire des données gratuites | 60, 53 | [donnees](../docs/donnees.md) |

**Fichiers d'origine, 24 décembre 2026.** Ils ne se refont qu'au commit `66c7a54` (version 1.2.0) :

| Fichiers | Contenu |
|---|---|
| `probe_*`, `cnn_132.json`, `geometric.json`, `final.json`, `tiny_*`, `gsd_v3.json`, `wind_v3.json`, `latences.json` | comparaison des approches, dont JEPA et DINOv2 |
| `v1_*`, `v1_2_*`, `ombre_test.*`, `visee_verifiee*`, `images_reelles_*` | versions 1.0 à 1.2 |

**Colonnes courantes** : `lu` ou `yaw_deg`, direction lue en degrés depuis le nord ; `statut`, `ok` si la lecture est acceptée ; `marge`, demi-largeur à 90 % ; `presence`, note de 0 à 1 qu'une éolienne soit là ; `ecart_outil`, écart à la direction du parc ; `accord`, part du parc d'accord avec cette direction ; `raisons`, motif du statut.

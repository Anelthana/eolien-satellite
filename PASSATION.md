# Passation

Mis à jour le 29 décembre 2026, version 1.9.0.

## Objectif

Lire vers où sont tournées les éoliennes sur des images satellite ou aériennes, pour des milliers de machines, sur un ordinateur ordinaire.
Projet personnel, gratuit et ouvert (MIT). **La priorité est le fond : un modèle performant et robuste, avec des preuves.** La vitrine passe après.

## Travail en parallèle

Le responsable prépare le **graphisme** dans une autre conversation, à partir de `main` (1.9.0). Pour ne pas se gêner : le graphisme travaille sur sa propre branche et peut toucher à l'illustration du haut du README et aux images de présentation. Il ne change ni les chiffres, ni les réserves, ni les crédits des photos, ni les graphiques de résultats. La relecture finale corrige les textes.

## En cours

| Tâche | Branche | Depuis |
|---|---|---|
| **Ouverture au public** : copie propre dans un dépôt neuf, d'un autre nom | `claude/vigilant-curie-a34xwr` | 30 décembre 2026 |

**Faits le 29 décembre 2026, pour « détecter les problèmes d'éoliennes depuis l'espace »** (essais 33 à 57, `docs/protocole_solutions.md`) :

- **L'exemple à montrer : l'éolienne du Chili. Tout est dans [`docs/chili.md`](docs/chili.md)** : preuves, réserves, leçons, commandes (essai 56, `scripts/131_chile_unread_years.py`). Sur 40 dates neuves de 2020 à 2025, −13,5°, 36 fois du même côté, par vent d'est comme d'ouest. Quatre critères écrits d'avance, quatre tenus. **Dire « durablement tournée autrement que ses voisines », jamais « mal réglée, prouvé » : rien n'est mesuré au sol.**
- **Pourquoi elle est de travers** (essai 58, `scripts/135_chile_causes.py`) : son capteur de vent est **probablement** décalé, sans doute depuis ses débuts (fin 2017 au plus tard). Elle suit le vent degré pour degré, avec un écart fixe ; blocage, panne intermittente, usure et relief sont écartés, la vallée est peu probable. Pas prouvé : il faudrait un laser ou un technicien sur place. Cherché aussi en espagnol : aucun document ne parle de cette machine. **Un argument faux corrigé partout** : une colline douce dévie deux vents opposés du même côté, donc « tient par deux vents » ne l'écarte pas. Le texte de la page Release 1.9.0 contient encore la phrase fausse : à corriger par le responsable (sessions refusées).
- **Relecture finale avant ouverture, faite** : toutes les versions de tous les fichiers et tous les messages de commit fouillés, **aucun mot de passe, aucune clé, aucun jeton**. Installation depuis une copie neuve, exemple en ligne et commandes : bons. Chiffres phares du README recalculés depuis les lectures : bons. Corrigés : crédits des photos danoises et néerlandaises, sources manquantes, liens morts, précisions sur les lieux vides et les lectures illisibles.
- **Copie propre prête pour l'ouverture.** L'adresse du responsable est dans 9 commits d'ici, et GitHub les garde dans les demandes de fusion 2 à 9 : ce dépôt-ci reste donc privé. `scripts/134_public_copy.py` en fabrique une copie identique, dates comprises, sans l'adresse, en 2 secondes. **La refaire juste avant l'ouverture**, après le graphisme, et l'envoyer dans un dépôt neuf. Il faut un clone complet (`git fetch --unshallow`). **Le dépôt public doit porter un autre nom que `eolien`** : sinon une session branchée sur `Anelthana/eolien` y enverrait l'ancien historique, avec l'adresse (copie propre).
- **Images sur Zenodo : les deux brouillons sont complets**, en CC BY 4.0, à relire et publier par le responsable : [Espagne](https://zenodo.org/deposit/25754705), 1 663 photos, et [Danemark](https://zenodo.org/deposit/25763992), 45 265 photos. **Ne jamais publier depuis une session.** La version 1 de l'Espagne ([25754190](https://zenodo.org/records/25754190)) a été publiée trop tôt, avec un morceau sur 27 : le brouillon la remplace.
- **Documents publics du parc chilien : lus, aucun ne parle d'un défaut, aucun ne l'écarte** (`docs/chili.md`, `scripts/133_chile_public_papers.py`). La machine s'appelle **SGE-39**. Le satellite passe quand le vent bascule ; contrôle après coup : l'écart reste à gauche, vent stable (9 dates, −18,2°) ou non (50 dates, −13,7°). Non ouverts : le dossier d'étude environnementale (refuse les visites automatiques) et les mesures brutes de 2017 (liens morts).
- **Un seul vent ne prouve rien** (essai 57, `scripts/132_two_winds.py`) : un défaut de 15° ajouté est reconnu dans 84 % des alertes, un vent local passe pour un défaut dans 8 %. À 10° : 74 et 21 %. Toute recherche future doit exiger des vents opposés dès la règle.
- **Pour trouver d'autres cas** : le catalogue de l'INPE (STAC, sans compte, CC BY 4.0) garde des années d'images de 2020 à 2025 jamais lues, pour 117 parcs d'Amérique du Sud déjà lus une fois. Compter 150 Mo par parc et par date. Commencer par le désert d'Atacama : beaucoup de dates, et deux vents opposés.
- **Taïwan par l'image seule** (essai 53, `scripts/128_taiwan_askew.py`) : photos d'État de 15 cm, 119 machines mesurées, 4 désignées. Deux passent la règle, les deux sont écartées : l'une ne s'écarte que par vent du nord (bout de digue), l'autre change de côté d'un vol à l'autre (colline). **Ne pas les présenter comme des défauts.**
- **Taïwan par le compteur** (essai 54, `scripts/129_taiwan_meters.py`) : 123 pertes de production désignées, six jugeables sur photo, aucune de travers. Les machines en perte ne sont pas plus souvent de travers que les autres (9,3 % des vols contre 8,7 %).
- **Essai 55 arrêté** : ne jamais parcourir Google Earth par programme, rangée après rangée. Quelques images d'une machine déjà désignée, oui.
- **Un parc français au défaut de 8,8° mesuré au laser puis corrigé** (essai 52, `scripts/127_corrected_farm.py`) : manqué, le défaut ne se voit pas. Comparer un parc à ses voisins à 10 km donne un changement ordinaire de 16°.
- **Machines à l'arrêt, Danemark, 2 971 machines jamais vues** (essai 34, `scripts/110_danish_alerts.py`) : 48 alertes sur 48 vraies à l'œil et à l'aveugle, 18 sur 22 confirmées par la production de l'État. Images à montrer : `docs/arretees_danemark.jpg`. **C'est la meilleure preuve du projet pour « détecter un problème ».** Limites : photos d'avion réduites à 50 cm ; 12 machines sans production sur 25 seulement sont vues, les autres restent face au vent.
- **La même règle sur de vrais satellites, 50 pays** (essai 37, `scripts/112_satellite_stopped.py`) : 18 alertes neuves sur 19 vraies à l'œil. 14 des 40 alertes sont aussi contredites par leurs voisines : les seules solides. 6 viennent sans doute d'un vent faux du modèle. Aucune production en face.
- **Une vraie machine tournée exprès, SMARTEOLE** (essai 35) : signalée 58, 79 puis 91 fois sur 100 avec 10, 15 et 20 dates ; il fallait 80 avec 15. Les erreurs de lecture sont tirées au sort, aucune image n'est lue. Une voisine est accusée à tort dans 16 à 34 % des essais.
- **L'éolienne suisse décalée exprès** (essai 33) : manqué. Le calcul par la puissance sur une machine seule ne doit pas servir de preuve ; la taille des défauts de Penmanshiel et de La Haute Borne n'a jamais été vérifiée sur un défaut connu.
- **Machines disparues, « vue, puis absente », photos de 2017 et 2021** (essai 36) : 90 alertes sur 101 radiées (il en fallait 91), 85 démontées sur 100 trouvées (il en fallait 90). Manqué de peu, surtout à cause du registre, en retard sur la photo.
- **Commande `eolien stopped`, livrée dans la 1.7.0** (`src/eolien/stopped.py`, `tests/test_arret.py`, `scripts/113_judge_stopped.py`, mode d'emploi dans `docs/exploitation.md`, exemple dans `docs/exemple.md`, étape 6). Essai 38, première version : 29 alertes vraies sur 33, il en fallait 30, manqué ; les quatre fausses étaient lues à l'envers. Corrigée, puis essai 39, autres photos : **20 sur 20, aucun témoin de travers**. Limites : 20 alertes seulement, contrôle par une IA ; production connue pour 2 machines, normale les deux fois ; environ 4 lectures sur 10 ne sont pas jugées, surtout faute de vent. Le vent vient d'Open-Meteo, gratuit hors usage commercial, 600 demandes par minute.
- **Le registre danois a des coordonnées fausses** : ne jamais dire « disparue » pour une machine que l'image n'a pas d'abord vue.

**Faits dans la nuit du 28 au 29 décembre 2026 et le matin** (essais 26 et 28 à 32 ; tableau de tous les cas dans `docs/solutions.md`, « Ce que les cas étudiés valent aujourd'hui ») :

- **Penmanshiel, Écosse : 14 éoliennes tournées de 3 à 4° à gauche du vent depuis 2017**, prouvé par les capteurs publics, sur cinq années jamais ouvertes avant la règle, avec un parc témoin à zéro (`docs/penmanshiel_defaut.png`). Critère 58 manqué de peu à cause de 2016. L'image va dans le même sens, mais ne l'aurait pas trouvé seule. **Aucune raison publiée par l'exploitant.** Contrôlé de plusieurs façons (`scripts/107_anemometer_check.py`) : le côté tient, la taille va de 2 à 5,6° ; un calcul plus grossier ne donne que 0,3 à 1,2°, pas compris.
- **Allemagne : la suspecte est retrouvée** sur des images neuves, 17,5° à droite, neuf dates sur neuf. Pas de mesure au sol.
- **41 machines britanniques, image face aux capteurs** : trois critères manqués, une suspecte sur huit confirmée.
- **Pays-Bas, 2 860 machines** : aucun mauvais réglage établi ; 0,5 % au plus des machines à plus de 10°. La liste `results/pays_bas_suspectes.csv` ne prouve rien : on en attend presque autant avec les écarts ordinaires entre voisines.
- **Un parc chinois de 134 machines, lieu secret, capteurs publics** (essai 31) : critère principal manqué. Après coup, neuf machines restent de travers du même côté pendant dix-huit mois : indice fort, pas une preuve.
- **Un parc grec et un parc d'Irlande du Nord** (essai 32) : aucun défaut trouvé, et les données ne permettaient pas d'en voir un. Un défaut de 5° y change la puissance de 1 à 2 %, l'écart ordinaire entre machines est d'environ 30 %.

Problèmes ouverts :

- **`eolien stopped`, règle des machines isolées : livrée dans la 1.8.0** (essai 40), avec un gain petit. Sur satellite, 106 alertes au lieu de 97, les 9 nouvelles vraies à l'œil d'une IA ; 95 sur 98 à la contre-épreuve par les voisines. Preuve par la production : aucune ;
- **L'arrêt vu par Sentinel-2** (essais 43 à 46, `scripts/118` à `121`) : le signal existe, la panne n'est **pas prouvée**, rien n'est livré. Un seul passage trouve 25 arrêts sur 31 sur des machines de 82 à 92 m, avec 17 % de fausses alertes. Sur des machines de 50 à 70 m, rien. En comparant aux voisines (essai 46), les fausses alertes tombent à 3,7 % des mois à Hill of Towie, mais restent à 11 % au Danemark, et trois mois de panne seulement ont été assez vus, dont un signalé. Après coup, 4 longs arrêts sur 5 ressortent si on prend l'arrêt entier. **Essai 48** (`scripts/123`, registre officiel allemand) : pris en entier, les 2 longs arrêts assez vus sont trouvés, 0 voisine sur 6 signalée ; il en fallait 5, donc pas de preuve. Après coup, filtre moins sévère : 4 sur 5, dont un faux (un chantier). **Pour reprendre** : d'autres arrêts datés. Le registre du jour se lit, lui, sur le site public (`www.marktstammdatenregister.de`, tableau des unités, filtre « Vorübergehend stillgelegt » et « Wind ») : 87 machines arrêtées le 29 décembre 2026, dont 7 neuves de 70 m ou plus. Compter les vues nettes **de la machine arrêtée** avant d'écrire les critères, et choisir le filtre de netteté d'avance (0,5 aide en Allemagne, pas au Danemark). Kelmarsh, Penmanshiel, Hill of Towie (tous les mois jusqu'en août 2024) et les machines danoises des essais 43, 45 et 46 ont servi ;
- **Lectures à l'envers** (essai 47, `scripts/122_nacelle_tail.py`) : apprendre l'arrière de la nacelle retire 21 % des erreurs, pour 33 % demandés ; un simple réentraînement sur les mêmes images en retire 34 %. Idée des points abandonnée. **Pour reprendre** : juger ce réentraînement dans l'outil complet, sur d'autres photos que les danoises. Les réseaux ne sont pas gardés ; les réapprendre a pris une vingtaine de minutes ;
- **Le cas « vu par l'image, prouvé au sol », encore cherché** (essais 50 et 51, `scripts/125`, `126`) : toujours pas trouvé.
  - *Danemark* : 97 machines s'écartent du même côté toutes les années ; sur des photos neuves de 2019, 22 y retombent contre 8 de l'autre côté. **Le signal est réel, mais aucune machine ne peut être nommée** (critère manqué d'un centième de degré). Pour aller plus loin : les photos refaites chaque printemps (GeoDanmark), qui demandent une clé gratuite de [datafordeler.dk](https://datafordeler.dk/), différente de la nôtre. 23 des 97 machines ont leur propre compteur.
  - *Allemagne* : **la production de chaque éolienne, mois par mois, est publique** ([netztransparenz.de](https://www.netztransparenz.de/de-de/Erneuerbare-Energien-und-Umlagen/EEG/EEG-Abrechnungen/EEG-Jahresabrechnungen/EEG-Bewegungsdaten)). Mais neuf fois sur dix c'est celle du parc divisée à parts égales, y compris pour la suspecte de Rhénanie : **elle ne peut pas être prouvée ainsi**. Les fichiers restent en ligne jusqu'à la fin de l'année suivante : ceux de 2024 peuvent disparaître le 31 décembre 2026. Sur 120 machines à compteur propre, aucun cas : trop peu d'années de photos utilisables. Les photos de Rhénanie-du-Nord et du Schleswig-Holstein restent injoignables. **Autre usage possible** : ces compteurs donnent enfin des mois d'arrêt vérifiés, ce qui manquait aux essais 46 et 48 ;
- **Éolienne encore debout ou non, par l'ombre du mât sur Sentinel-2** (essai 49, `scripts/124_final_stops.py`) : 47 démontées sur 57 trouvées, 82 % pour 85 % demandés ; 5 fausses alertes sur 235 ; 89 % de machines jugeables. Critère 112 manqué de deux machines, donc rien n'est livré. **Pour reprendre** : lire au registre du jour les machines neuves construites au même endroit, et juger sur un autre pays (le Danemark a les dates et les photos d'avion). Les 81 lieux allemands sont usés ;
- **dater le travail publiquement** (demande du responsable) : pas un brevet, une publication datée. Il faut rendre public un exemplaire du code sans l'historique Git, sur Zenodo par exemple. Le responsable choisit le nom affiché et clique ;
- **essai 42 manqué** : `--close-up` fait juger 19 % de lectures satellite en plus, sans preuve suffisante qu'elles sont justes : 8 nouvelles alertes sur 15 vraies à l'œil d'une IA, les 7 autres illisibles, aucune contredite. Le seuil était mal choisi : à refaire en comparant aux lectures normales, sur des images neuves ;
- le seuil de 5 m/s de vent reste : en dessous, une machine de travers est surtout une machine qui attend (vérifié par la production) ;
- **on ne sait toujours pas dire si une machine est arrêtée depuis une heure ou six mois.** La règle « même position à plusieurs dates » a été essayée puis retirée : deux cas sur satellite (essai 40), aucun sur 2 695 machines danoises (essai 41). Elle est gardée dans `scripts/115_blocked_machines.py`. Pour la prouver, il faut des images de la même machine à quelques semaines d'écart, pas deux ans ;
- sur satellite, 7 lectures sur 10 ne sont pas jugées par `eolien stopped`, surtout faute de vent (moins de 5 m/s) ou de lecture sûre. Aucune règle d'alerte n'y changera rien ;
- 51 machines restent « à vérifier » à l'essai 40, dont 18 en Guadeloupe et 9 en Crimée : des groupes entiers tournés pareil. Arrêtés ensemble, ou modèle à rotor derrière le mât : pas tranché ;
- Open-Meteo répondait « erreur 502 » le 29 décembre 2026 vers midi UTC. `eolien stopped` le dit et n'écrit rien. L'archive publique de Google donne le même vent ERA5 (`eolien.era5.open_store`) ;
- avant de juger un nouveau parc par ses capteurs, regarder l'écart-type de l'angle au vent, la durée, les horloges et le nord des nacelles : l'essai 32 a échoué sur ces quatre points. Pas essayé : les relevés à la minute de T11 (Altahullion), une seule machine, sans voisine à la même cadence ;
- le calage des nacelles par les sillages (`scripts/33_north_by_wakes.py`, `scripts/101_farm_sensors.py`) semble faux d'environ 4° à Kelmarsh, d'après un seul jour de laser. La Haute Borne a été calée de la même façon : ses comparaisons entre l'image et la nacelle peuvent porter la même erreur, pas son défaut par la puissance. Pas creusé ;
- aucun cas n'est encore à la fois trouvé par l'image seule et prouvé par une mesure au sol. Le Chili est le plus proche ;
- les capteurs (Zenodo) et les photos ne sont pas dans le dépôt : `docs/reproduire.md` dit comment les reprendre.

Le but final, dit par le responsable le 28 décembre 2026 : **détecter des éoliennes mal alignées pour servir d'exemple**. Rien n'est plus parlant. **Fait avec La Haute Borne** : un graphique et des images avant et après l'automne 2014 (`docs/solutions.md`, « Un vrai défaut, confirmé sans image » ; `scripts/90_haute_borne_example.py`). La preuve vient des capteurs, pas de l'image. **Fait aussi avec le Chili** (essai 23, `docs/chili_ecarts.png`) : une éolienne tournée de 10 à 15°, trouvée par l'image et confirmée par d'autres images. Il manque la cause, faute de mesure au sol. Pour une **machine en panne**, c'est fait cinq fois : Santilly, Greneville-en-Beauce, Beaucaire (deux machines) et Framerville. L'image à montrer : `docs/arretees_france.jpg`.

Accords donnés le 28 décembre 2026 : pousser sur `main` ce qui est testé ; livrer la 1.6.0 et la 1.6.1 (fait) ; lancer des assistants en parallèle. La 1.7.0 n'était acceptée que si le nouveau réseau tenait tous ses critères : il ne les tient pas. **La 1.7.0 livrée est autre chose** : la commande `eolien stopped`, acceptée le 29 décembre 2026 après avoir vu le résultat.

**Accès internet** : le responsable a ouvert tous les sites publics à l'environnement « eolien » le 28 décembre 2026. Plus besoin de demander site par site. Une session peut donc ouvrir Google Earth elle-même, avec le navigateur Chromium installé. Règles de Google lues le même jour : recherche permise sans demande, « une poignée » d'images fixes peut être exportée hors usage commercial, avec mention de la source ; téléchargement en masse interdit. On publie les directions lues, pas les images.

Avant de commencer autre chose, regarder aussi les autres branches (commande dans « Pièges connus »).

## État actuel

- **Version 1.9.0 livrée** sur `main` le 29 décembre 2026, avec l'accord du responsable : `eolien offsets` dit si un écart tient par des vents opposés (colonnes `winds` et `offset_by_wind`). Rien d'autre ne change. [Release publiée](https://github.com/Anelthana/eolien/releases/tag/v1.9.0) par le responsable le même jour. Pas essayée sur Windows ni Mac.
- **Version 1.8.0 livrée** sur `main` le 29 décembre 2026, avec l'accord du responsable : seule `eolien stopped` change, avec une seconde météo (NASA) pour les machines isolées. [Release publiée](https://github.com/Anelthana/eolien/releases/tag/v1.8.0) par le responsable.
- **Version 1.7.0 livrée** sur `main` le 29 décembre 2026, avec l'accord du responsable : `eolien stopped` en plus, rien d'autre ne change. [Release publiée](https://github.com/Anelthana/eolien/releases/tag/v1.7.0) par le responsable le même jour.
- **Version 1.6.1**, livrée le 28 décembre 2026, avec l'accord du responsable : une machine cachée par un bord d'image blanc est « à vérifier », et non plus dite absente. Rien d'autre ne change. [Release publiée](https://github.com/Anelthana/eolien/releases/tag/v1.6.1) par le responsable le même jour : les sessions Claude Code n'en ont pas le droit.
- **Version 1.6.0**, livrée la même nuit. Mêmes réseaux et mêmes marges que la 1.5.1, donc **mêmes lectures** : tous les chiffres mesurés avec la 1.5 restent valables. `eolien offsets` retire le virage du vent (19 alertes au lieu de 32 en Amérique du Sud) ; dates, tableaux, fiches du fournisseur et fichiers de sortie sont contrôlés, avec une phrase claire au lieu d'une erreur Python. Une vingtaine de défauts trouvés par des relecteurs automatiques, tous reproduits, corrigés et testés (`CHANGELOG.md`).
- **Marges d'erreur refaites** (`docs/protocole_marges.md`) : 9,5° pour les lectures nettes, 11 à 11,4° sinon. Cinq critères tenus sur cinq. Le 78 % venait surtout du bruit de l'annotation à l'œil.
- **Cinquième essai laser** (`docs/protocole_laser.md`) : Espagne, Canaries, Flandre, Luxembourg, Japon, machines absentes de l'apprentissage, critères publiés avant. Cinq critères tenus sur cinq : les nouvelles marges y sont confirmées.
- **Inventaire des données gratuites** (`docs/donnees.md`, `data/catalogue_donnees.csv`, 108 sources) : à lire avant de dire qu'il manque des données.
- **Ce qui bloque, et pourquoi** : `docs/blocages.md`. En bref, le frein n'est plus le modèle : il manque des orientations ou des défauts connus au moment d'une image satellite, et assez de dates sur un même parc.
- **Solutions aux deux premiers blocages** : `docs/solutions.md`. Cinquante-sept essais, 138 critères numérotés, tous publiés, échecs compris (`docs/protocole_solutions.md`). **États-Unis (essais 17 à 19) : 26 684 machines, aucun exemple établi.** La meilleure, dans l'Illinois, est démentie par Google Earth ; la suivante, Hoosier dans l'Indiana (40,718891 ; −87,255592), n'est pas confirmée. Ce qui n'est pas fait : le critère 34, lire trois machines sur Google Earth ; il ne donnerait plus un exemple à lui seul. Le seizième, Google Earth sur la machine de Wallonie, ne tranche pas : +10 et +20° aux deux dates utilisables, quatre demandées.
  - *Trouver une machine mal alignée* : possible pour 10 à 15°, avec 10 à 20 dates gratuites, l'outil livré et `eolien offsets`. Mesuré sur deux continents : satellite CBERS-4A à 2 m en Amérique du Sud ; photos d'avion annuelles aux Pays-Bas, en Flandre, en Wallonie et au Mecklembourg.
  - **Une machine de Wallonie remplit toutes les conditions écrites d'avance** (essai 14) : 50,281731 ; 5,058271, tournée de 13° par rapport à son parc sur 10 dates, retrouvée à l'œil et à l'aveugle (10°). C'est la première. **Une suspecte, pas une preuve** : sa plus proche voisine penche de 11° de l'autre côté (sans elle, l'écart tombe à 10°), il est plus petit depuis 2024, un relevé laser d'un seul jour (4 mars 2022) donne +1°, et rien n'a été mesuré au sol.
  - **Un vrai défaut, prouvé avec l'aide de capteurs** (essai 13) : à La Haute Borne, trois lectures de 2014, sur deux des quatre machines, les montraient 7° à gauche du vent ; la puissance le confirme sans image pour les quatre, 4 à 10° selon la méthode, et montre qu'il a disparu à l'automne 2014.
  - **Une machine du Chili est confirmée sur d'autres images** (essais 23 et 56, `docs/chili.md`, parc Sierra Gorda Este, à Enel, machine SGE-39 ; aucun document public ne parle d'un défaut : −15° avec CBERS-4A, −10° sur Google Earth, sept dates sur sept, à l'aveugle). *Aucun défaut n'est prouvé au sol.* Sur environ 37 000 machines, dont 23 000 vues à assez de dates, une autre est suspecte, en Allemagne. **Celle du Brésil n'est pas confirmée** (essais 23 et 24) : −5° sur Google Earth au lieu de +8°. *Piste vue après coup* : depuis 2021, elle s'écarte de 17 à 55° par vent du nord, sept dates sur sept, et presque pas par vent de nord-est. À revoir quand de nouvelles images CBERS-4A par vent du nord existeront. **Une alerte d'`eolien offsets` n'est pas un défaut** : en France, 62 % seulement des machines signalées par satellite sont du même côté vues d'avion, pour 50 % par hasard ; aux États-Unis, le laser ne retrouve pas les suspectes des photos.
  - **Les machines cassées ou démontées se voient mieux** : 11 disparitions confirmées à l'œil en France, en Wallonie et au Mecklembourg, sur 27 signalées ; 12 accidents publics sur 27 vus en France. **Les six de France sont des accidents officiels** (`data/arretes_georisques.csv`).
  - **Éoliennes arrêtées de France (essai 20)** : Greneville-en-Beauce (48,177757 ; 2,129489) est lue à 41 puis 44°, d'août 2024 à mars 2025, et l'État la déclare arrêtée depuis le 7 novembre 2024. Images dans `docs/solutions.md`. **Mais le tri ne fait pas mieux que le hasard**, et les dossiers n'appuient pas plus nos candidates que des machines prises au sort (2 sur 10 des deux côtés). Pour l'essai 20, les documents de 20 machines seulement ont été lus.
  - **Des dossiers de l'État vers les images (essais 21 et 22)** : `data/etats_georisques.csv` liste 16 accidents et 18 arrêts longs. Trois éoliennes nommées regardent à plus de 80° de leurs voisines : Beaucaire n° 3 et n° 5, Framerville E15. Après un accident, un parc a plus souvent une machine de travers (15 parcs contre 3), mais ce résultat est fragile, et la machine de travers n'est pas toujours l'accidentée (Ambon). Pas fait : toutes les phrases des rapports n'ont pas été lues une à une (746 sur 2 771).
  - **Première panne trouvée par les images seules, puis confirmée par un document** : à Santilly (48,154358 ; 1,892672), la machine brûlée le 16 décembre 2019 est lue bloquée à 132-134° sur trois images, d'avril 2020 à avril 2021, puis disparue. Sa position officielle est à 1 m. Réserve : le critère écrit d'avance demandait deux photos fines, il n'y en a qu'une.
  - *Précision sur satellite fin* : deux images à moins de 5 minutes sont lues à 2,2° près (214 paires). Face à des capteurs, deux images Pléiades à 0,5 m donnent 8,4° sur six lectures, et deux vols d'avion 18,1° sur quatre : critères manqués ; huit nacelles sur dix tournaient.
  - *Abandonné* : Sentinel-2 et VENµS (trop grossiers), comparer aux voisines plutôt qu'au parc (aucun gain en Europe), la triple comparaison.
- **Une machine seule dans son image** (erreur trouvée par l'autre session sur la photo `0.576241, 49.80217`) : cause trouvée, et rare. Sur 587 machines de France tirées au sort, sans l'heure, 4 lectures fausses sur 514 acceptées : trois à l'envers, une sur des traces de tracteur. Ni la correction essayée ni le conseil `--off-nadir 0` n'en évitent une seule. Voir l'essai 9.
- **Un exemple complet** avec de vraies images : `docs/exemple.md`, à refaire avec `scripts/73_example.py`. Ses 192 lectures sur photos aériennes ont toutes été contrôlées à l'œil par une IA : aucune fausse. Tout le parcours a été refait depuis un dépôt et une installation neufs.
- **Les études sont dans `main`** depuis le 28 décembre 2026 (scripts 61 à 84, `docs/`, `results/`, tests), avec l'accord du responsable. Elles ont été faites avec la 1.5.1 et la 1.6.0, qui lisent pareil.
- **Toute la France est lue** (`docs/protocole_france.md`) : 589 parcs, 6 776 machines, 128 057 vues de 2008 à 2026, avec les images gratuites de l'IGN. Deux critères tenus sur six : les images se lisent (89 % des lectures satellite à moins de 20° du parc aux dates où il est d'accord avec lui-même, 85 % à toutes les dates où 4 machines sont lues), mais aucune machine mal alignée n'est établie.
- **Nouveaux réseaux : essai manqué** (`docs/protocole_reseau.md`). Appris sur les orientations du laser et sur 10 813 photos de machines voisines, ils gagnent 6 à 9 % au lieu de 10, et ce gain n'est pas sûr. La réserve laser reste fermée. La précision de l'angle n'est peut-être plus le frein (pas établi) ; il reste les machines refusées, une sur quatre dans l'examen mondial.
- **Fonctionnement** : quatre petits réseaux, deux pour la machine, deux pour son ombre. Les deux lectures sont réunies ; si elles se contredisent, la machine part « à vérifier ».

| Ce qui est mesuré avec les réseaux de la 1.5.0 et de la 1.5.1 | Résultat |
|---|---|
| Monde, 2 344 photos de 0,3 à 0,6 m | 85 % acceptées ; environ 2 % d'erreurs franches (0,6 à 7,0) |
| Estonie, photos d'avion contre laser, avec l'heure | 189 acceptées sur 226 ; écart médian 2,7° |
| Espagne, Canaries, Flandre, Luxembourg, Japon, photos d'avion contre laser, avec l'heure | 405 acceptées sur 458 ; 2,5° ; 3 écarts de plus de 30°, où la photo donne raison à l'outil |
| Idem, sans l'heure | 396 acceptées ; 2,7° ; 10 écarts de plus de 30°, dont 4 vraies erreurs |
| Californie, laser, beaucoup de petites machines | 454 acceptées sur 586 ; 7,3° ; 14 lectures à l'envers |
| France, satellite à 1,5 m, images de 2014 à 2017 | 898 acceptées sur 1 869 positions, dont beaucoup sans machine encore construite. Sur des images de 2023 à 2025 : 80 % (1.2.0) |
| Capteurs des machines, satellite à 1,5 m ; à 0,5 m | 18 lectures ; 2,6° et 3,5° selon le parc. À 0,5 m, 6 lectures : 8,4°, critère manqué |
| Machine seule, sans l'heure, France | 514 acceptées sur 587 ; 4 fausses, jugées à l'œil |
| 877 endroits sans éolienne | 0 machine inventée ; 133 « à vérifier » |
| Même machine, deux images satellite à moins de 5 minutes | 214 paires ; 2,2° en médiane ; aucune à l'envers |
| Défaut ajouté à de vraies lectures, 10 à 19 dates, `eolien offsets` de la 1.6.0 | Amérique du Sud : signalé dans 23 % des cas à 5°, 62 % à 10°, 92 % à 15° ; Pays-Bas et Flandre : 18, 63 et 94 % |
| Alertes sans défaut ajouté, 1.6.0 | Amérique du Sud : 19 machines sur 381 (32 en 1.5.1). Pays-Bas et Flandre : 38 sur 1 842 (42) |
| Marge à 90 %, nouvelles valeurs | laser estonien 96 % avec l'heure, 95 % sans ; cinquième essai 94 et 93 % ; monde, moitié contrôle : 92 % (85 à 96), bruit de l'œil retiré |

Détail et réserves : `docs/protocole_libre.md`. Vue d'ensemble : `README.md`, `docs/etude.md`.

Refait avec la 1.6.0 sur les photos des anciens examens :

| | 1.3.0 | 1.6.0 |
|---|---|---|
| 40 pays, 2 664 photos : machines acceptées ; erreurs franches parmi les lectures jugées | 68 % ; 0 sur 256 | 75 % ; 1 sur 322 |
| 99 images Maxar : acceptées ; à moins de 10° ; dans la marge à 90 % | 80 ; 95 % ; 80 % | 79 ; 92 % ; 95 % |
| `eolien find`, 150 images : machines retrouvées ; fausses | 77 % ; 1 sur 142 | 86 % ; **7 sur 229** |
| `eolien find`, 330 autres lieux | | 91 % ; **19 sur 483** |
| `--close-up 1.7`, 2 344 photos : machines repêchées ; erreurs franches parmi elles | 113 ; 0 (avec la 1.4.0) | 77 ; 0 |
| Vitesse, 4 cœurs | 20 par seconde | 25 par seconde |

## Ce qui manque pour une présentation très sérieuse

Question du responsable, le 27 décembre 2026. Par ordre d'importance :

1. **Un mauvais réglage trouvé par l'image seule, puis prouvé.** C'est la promesse du projet. C'est fait pour des machines arrêtées (Santilly, Greneville-en-Beauce). **Pour un réglage, la moitié est faite** : l'éolienne du Chili est trouvée par l'image et retrouvée sur 40 dates neuves (`docs/chili.md`), mais rien au sol ne le confirme. Celui de La Haute Borne est prouvé, mais il a fallu les capteurs du parc pour connaître le vent.
2. **Une mesure de vérité sur de vraies images fines** : 28 lectures contre des capteurs. Les 10 à 0,5 m sont manquées ; huit nacelles sur dix tournaient.
3. **Un regard extérieur** : personne d'autre n'a refait un essai. Le contrôle à l'œil par une IA suffit : décision du responsable, 28 décembre 2026. Les textes doivent continuer à dire que c'est une IA.
4. **Les supports** : seul l'exemple complet existe. Ni article ni diapositives pour l'instant : décision du responsable, 28 décembre 2026.

Fait depuis : la comparaison avec la météo seule (16,2° contre 2,7° pour l'outil, `docs/etude.md`), et ce que rapporte une machine réalignée (calcul, `docs/solutions.md`).

## Reste à faire, par importance

**Pour pouvoir dire « on détecte par satellite les éoliennes mal réglées »** (demandé par le responsable, 29 décembre 2026) :

1. Fixer la promesse : une machine tournée d'au moins 10 à 15° par rapport à ses voisines, avec 10 à 20 dates. À 5°, l'outil n'en voit que 2 sur 10.
2. Juger la méthode par la puissance sur des défauts connus : **manqué** sur la machine suisse OST (essai 33). Reste Nadara (inscription du responsable à WeDoWind). L'écart aux voisines, lui, voit bien une vraie machine tournée exprès (essai 35).
3. ~~Lire la machine OST sur la photo suisse de 2025~~ : abandonné le 29 décembre 2026. Elle n'enregistre pas la direction de sa nacelle : rien à quoi comparer.
4. Obtenir une machine trouvée par l'image, puis prouvée au sol : beaucoup de dates fines sur les parcs à capteurs publics. Cherché partout le 29 décembre 2026 : 42 images existent, aucune n'est gratuite pour un particulier. Seule voie sans payer : DINAMIS, par un organisme (`docs/solutions.md`).
5. Mesurer combien d'alertes sont vraies, sur un lot jamais vu, règle écrite avant : viser 8 sur 10. **Fait pour les machines à l'arrêt** (48 sur 48, essai 34 ; 18 sur 19 sur satellite, essai 37). Pas pour les machines mal réglées : aucune vérité publique ne le permet.
6. Voir un parc entier tourné pareil : comparer au vent réel, pas aux voisines.
7. Dépôt public, puis essai refait par quelqu'un d'extérieur.

**Dépend du responsable**

1. ~~Regarder les machines suspectes dans Google Earth~~ : fait (Wallonie, Illinois, Chili, Brésil, Allemagne).
2. ~~Faire vérifier un échantillon par des personnes~~ : écarté par le responsable le 28 décembre 2026.
3. **Rendre le dépôt public** (Settings → General → Change visibility), avec une description et des sujets. **Décision du responsable, 29 décembre 2026 : seulement quand tout est bon ; il reste privé d'ici là.** Avant : regarder quelles informations personnelles l'historique git contient, et décider quoi en faire.
4. **Garder les images et les vérités laser** hors de la machine de calcul, effacée après chaque session : Zenodo, 50 Go gratuits, à son nom.
5. ~~Demander la clé gratuite de Dataforsyningen~~ : faite le 28 décembre 2026, enregistrée dans l'environnement « eolien » (en-tête `token`). **Essai 27, Danemark : aucun défaut corrigé trouvé.** 39 machines produisent d'un coup au moins 4 % de plus que leurs voisines
   (données publiques, `scripts/97_danish_power.py`), mais les photos ne les montrent pas de travers avant (`scripts/98_danish_photos.py`). À savoir : l'écart d'une machine à ses voisines ne se répète pas d'une année à l'autre, donc une seule date ne prouve jamais un défaut. Les photos danoises suivantes, attendues en 2027,
   donneront une deuxième année après le saut : l'essai pourra être rejugé avec la même règle.
5 bis. **Écrire à Esri, au choix** : sans accord écrit de son service des contrats, World Imagery est inutilisable, car l'outil devrait tourner dans leurs logiciels et les directions lues ne pourraient sans doute pas être publiées. Jilin-1 est fermée aux étrangers (`docs/donnees.md`, « Une carte du monde complète et fine ? »).
6. **S'il a un lien avec une école, une université ou un service public : demander si l'organisme adhère à [DINAMIS](https://dinamis.data-terra.org/utilisateurs-eligibles/).** Aucun prix annoncé, et cela ouvre les 4 millions d'images Pléiades du CNES (0,5 m, heure exacte) : la meilleure piste pour les deux premiers points ci-dessus. Fermé aux particuliers.

**Peut se faire sans attendre**

1. **Pour une prochaine version** : `eolien find` sur une image prise de biais prévient, mais ne déduit pas encore l'angle de visée tout seul (la colonne `misfit_m` le permettrait).
2. **Fausses machines de `eolien find`**, environ 4 sur 100 annoncées : une règle sur la hauteur a été essayée et abandonnée (3 fausses retirées, 10 vraies perdues). Le moyeu annoncé est un croisement de
   chemins ou un bâtiment, et l'ombre, celle d'un arbre. Deux pistes, pas contrôlées : les montrer aux réseaux comme contre-exemples ; ou réunir en une seule note la netteté du moyeu, la présence de l'ombre et leur écart.
   Il reste 769 lieux de test jamais lus pour juger. Les cas sont dans `results/find_annonces.csv`.
3. **Chercher un défaut sur plus de machines.** Il est rare : moins d'une machine sur cent à 15°. Reste de CBERS-4A : fait pour les parcs vus au moins 14 jours, aucune suspecte (essai 25). France, Wallonie, Mecklembourg, États-Unis (26 684 machines) et Pays-Bas (2 860) sont faits, aucun exemple établi. **La piste qui a marché : les capteurs publics d'un parc entier**, année par année (essai 30). L'Espagne et la Basse-Saxe n'ont que 4 à 7 dates par endroit : trop peu.
4. **Apprendre sur ce que l'inventaire a trouvé** (`docs/donnees.md`), sans rien acheter :
   - du vrai satellite fin : `data/satellite_vues.csv`, 1 179 vues de 696 machines, à annoter. Usage non commercial, donc des réseaux à part. Écarter celles marquées `deja_examinee` ;
   - de vraies orientations : `data/laser_points_orientations.csv`, 982 machines d'Espagne et des Canaries, dont 734 avec la photo du même instant. **Essayé, sans gain sûr** (`docs/protocole_reseau.md`). Écarter celles dont `ecart_passages` dépasse 10°. Les photos se refont avec `scripts/59_laser_points.py`.
   Le juge est prêt : la **réserve** de 1 447 machines, jamais ouverte. Elle ne sert qu'une fois : la garder pour une version candidate, règle écrite avant.
5. **Finir les marges d'erreur** : `--close-up` et `models/monde/`. Piste : l'écart entre la machine et son ombre prédit sans doute mieux l'erreur que la netteté.
6. **Accepter davantage de machines.** Au cinquième essai, 53 refus sur 458 avec l'heure, dont 30 lectures justes à 10° près. Surtout les petites machines et les versants (Canaries, Japon).
7. **Moins de lectures à l'envers sans l'heure** : exiger une confiance de 0,92 pour une machine seule en écarterait trois sur quatre. Vu après coup : à vérifier ailleurs.
8. `CITATION.cff`, guide de contribution, contrôles sur Windows et Mac. **Pas d'article, de diapositives ni de démonstration** : décision du responsable, 28 décembre 2026.
9. **Lire un parc entier d'un coup**, pour les images à 1,5 m. C'est un pari, et moins utile qu'annoncé (`docs/blocages.md`). Danger : masquer la machine mal orientée. Lire d'abord « Règles de conception à ne pas défaire » dans `docs/exploitation.md`.

**Bloqué** : l'essai 10, sur la suspecte d'Allemagne. Le serveur des photos de Rhénanie-du-Nord-Westphalie ne répond pas à la machine de calcul (réessayé le 28 décembre 2026). **Remplacé par l'essai 26**, fait sur Google Earth.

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
| **Rien de payant** (29 décembre 2026) ; pas de dossier à l'ESA | Décision du responsable |
| **Aucune étape ne dépend d'un exploitant** (27 décembre 2026) | Le responsable ne peut compter sur aucun. Un défaut doit se prouver avec des données publiques |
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
- **Pour voir une lecture à l'envers, tourner chaque vignette nez vers le haut** : la nacelle doit être en dessous du rotor. Sur des vignettes nord en haut, l'IA en avait laissé passer une.
- **Deux années de photos peuvent être la même photo** : dans six parcs néerlandais, 2017 reprend 2016. `scripts/67_yearly_photos.py` le détecte.
- **Une moyenne de dix minutes n'est pas la direction à la seconde de l'image** : par vent faible, une nacelle balaie 20 à 60° en vingt minutes. Un capteur de machine arrêtée peut aussi être décalé.
- **Tester les endroits vides à chaque nouveau réseau** (`scripts/45_close_up_exam.py vides`). Cet oubli a failli faire livrer un modèle qui doutait trois fois trop.
- Les photos du monde, la Californie et l'Estonie ont déjà servi à plusieurs examens. Plus on y choisit de versions, plus leurs chiffres deviennent flatteurs.
- **Ne pas ouvrir la réserve pour essayer.** Dans `data/laser_points_machines.csv`, le rôle « reserve » sert une seule fois, à juger une version candidate. Régler sur « apprentissage ». La part « examen » a déjà servi : ne plus juger dessus.
- **Distances entre machines** : ne pas multiplier chaque longitude par le cosinus de sa propre latitude. Loin de Greenwich, cela déforme : au Japon, deux machines distantes de 3 km du nord au sud paraissent à 5 km. Prendre `voisin` de `scripts/60_data_catalogue.py`. `scripts/40_world_archive.py` et
  `scripts/49_laser_us_exam.py` le font encore, l'un pour repérer des doublons, l'autre pour regrouper des voisines et dater la photo : effet non mesuré.
- **Des lectures d'accord entre elles ne prouvent pas qu'elles sont justes.** Sur Sentinel-2 et VENµS, des points sans éolienne s'accordent aussi. Toujours lire des points vides, et comparer au vent.
- **Un script qui télécharge puis calcule à plusieurs** doit lancer ses processus à neuf (`spawn`). Sinon il se bloque sans message : c'est arrivé avec `scripts/64_coarse_shadow.py`, corrigé.
- **Le quota gratuit de tests GitHub est épuisé pour décembre 2026** (415 lancements dans le mois, chacun d'environ 8 minutes). Depuis le 29 décembre 2026, ils ne partent plus à chaque envoi : seulement pour une version (`v*`) ou à la demande. **Lancer tous les tests ici avant de pousser, et regrouper les envois.** Une branche partie d'un ancien `main` a encore l'ancien réglage : y reprendre `main` d'abord, ou écrire `[skip ci]` dans le message.
- **`scipy` et `requests` ne sont pas installés sur GitHub** : un script appelé par les tests ne doit pas les importer en tête de fichier.
- **Recopier des annotations à la main crée des erreurs** : c'est arrivé trois fois. Les écrire une seule fois, dans un fichier.
- En Californie, la photo et le laser ont 1 h 30 d'écart en moyenne : cet essai juge le sens, pas la précision en degrés.
- Dans les fichiers `results/libre_*`, `v150` est la 1.5.0, et `candidate` la première version, **non livrée**.

**Usage**
- Sans l'heure de la photo, l'ombre n'est pas lue : moins de machines acceptées, et de petites machines lues à l'envers.
- Ne pas mélanger deux versions dans une même série de dates pour `eolien offsets`.
- `eolien run` refuse d'écraser un résultat : ajouter `--resume` ou `--overwrite`.

**Données extérieures**
- **Géorisques** donne les parcs autour d'un point, avec leurs arrêtés et leurs inspections : `https://www.georisques.gouv.fr/api/v1/installations_classees?latlon=<longitude>,<latitude>&rayon=5000&page_size=100`, sans compte. Beaucoup d'arrêtés sont des images scannées : à lire à l'œil.
- **La date d'une image Pléiades ou SPOT de l'IGN se retrouve** dans le catalogue public DINAMIS, sans compte, avec l'inclinaison des mâts (`scripts/72_pleiades_sensors.py`).
- Le site espagnol du laser (CNIG) est protégé contre les robots : ne pas contourner. Le miroir ouvert de Flai donne les mêmes fichiers (`docs/donnees.md`).
- **Les dates de construction de Global Renewables Watch sont fausses** : sans lien avec la machine. Ses positions sont justes (`docs/donnees.md`).
- Les images fMoW ne doivent pas être redistribuées. Les réseaux appris dessus sont utilisables, avec la mention « non commercial » (voir les décisions).

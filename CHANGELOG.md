# Journal des versions

## 1.9.0

Seule `eolien offsets` change. Mêmes réseaux, mêmes directions, mêmes marges et **mêmes alertes** que la 1.8.0.

- **Un écart tient-il par des vents opposés ?** Un défaut suit la machine par tous les vents ; une colline ou une voisine ne dévie le vent que d'un côté. Deux colonnes le disent pour chaque machine signalée : `winds` (« tient par deux vents », « change avec le vent », « un seul vent ») et `offset_by_wind`. Le résumé affiche aussi `tiennent_par_deux_vents`.
- **Ce que ça vaut** (essai 57, 227 machines, défauts ajoutés à de vraies lectures) : un défaut de 15° « tient » dans 84 % des alertes, un écart par un seul vent dans 8 %. À 10° : 74 et 21 %, moins sûr. Souvent, les images ne montrent qu'un seul vent, et la réponse est « un seul vent ».
- **Corrigé après la publication** : la phrase sur la colline est fausse. Un relief doux dévie deux vents opposés du même côté ; seuls un sillage ou un obstacle ne gênent que par certains vents. « Tient par deux vents » n'écarte donc pas une colline. L'outil et ses chiffres ne changent pas.

### Études faites depuis la 1.8.0

- **L'éolienne du Chili est retrouvée sur 40 dates neuves, de 2020 à 2025** : 13,5° à gauche de ses voisines, 36 fois du même côté, par vent d'est comme par vent d'ouest. Quatre critères écrits d'avance, quatre tenus (essai 56, `docs/chili.md`). Cause inconnue : rien n'a été mesuré au sol.
- **Taïwan** : aucune machine mal alignée établie, ni par l'image (essai 53), ni en partant du compteur (essai 54). L'essai 55, sur Google Earth, est arrêté : trop d'images pour leurs règles.
- **Autres essais** (42 à 52) : gros plan, arrêts et disparitions vus par Sentinel-2, moyeu, Danemark, Allemagne, un parc français corrigé. Rien n'en est livré ; les résultats, échecs compris, sont dans `docs/protocole_solutions.md`.

## 1.8.0

Seule `eolien stopped` change. Mêmes réseaux, mêmes directions et mêmes marges que la 1.6.1 et la 1.7.0 : les chiffres mesurés avec elles restent valables.

- **Machines isolées** : quand il manque des voisines pour vérifier le vent, la commande demande un second avis à la NASA (MERRA-2, gratuit, sans clé). Sur des images satellite de 50 pays : 106 alertes au lieu de 97. Les 9 nouvelles sont vraies à l'œil d'une IA, et 95 machines sur 98 jugées comme si elles étaient seules sont confirmées par leurs voisines (essai 40).
- **« Vent douteux » moins souvent à tort** : si la seconde météo confirme le vent, un groupe entier tourné pareil devient « à vérifier ».
- Colonne ajoutée : `second_wind_from_deg`. `--offline`, ou un vent donné, coupe aussi la demande à la NASA.
- **Essayé, puis retiré** : dire qu'une machine est bloquée d'une date à l'autre. Deux cas seulement sur satellite (essai 40), aucun sur 2 695 machines danoises (essai 41). La preuve manque.
- **Limites.** Le gain est petit. Aucune production n'est connue pour ces machines : c'est l'œil d'une IA qui confirme. Sur satellite, 7 lectures sur 10 restent « non jugées ».
- Les essais de GitHub exigent maintenant une couverture minimale pour `eolien.stopped` et `eolien.era5` aussi.

## 1.7.0

Une commande de plus, `eolien stopped`. Mêmes réseaux, mêmes directions et mêmes marges que la 1.6.1 : les chiffres mesurés avec elle restent valables, et les autres commandes ne changent pas.

### Ajouté
- **`eolien stopped` cherche les machines à l'arrêt.** Une machine en marche regarde le vent ; une machine arrêtée reste souvent bloquée de travers. Une seule image datée suffit. Entrée : les CSV d'`eolien run`. Chaque lecture a sa ligne et son verdict : « de travers, sans doute à l'arrêt », « de travers, à vérifier », « vent douteux », « pas d'alerte » ou « non jugée », avec la raison ([mode d'emploi](docs/exploitation.md#chercher-les-machines-à-larrêt), [exemple](docs/exemple.md)).
- **Ce qu'elle vaut** : au Danemark, sur des photos d'avion réduites à 50 cm, 20 alertes vraies sur 20 à l'œil d'une IA, aucun des 20 témoins de travers (essai 39). Une première version avait manqué son essai, 29 vraies sur 33 (essai 38). Les quatre fausses étaient lues à l'envers ; ce cas donne maintenant « à vérifier ».
- **Le vent vient d'Internet s'il n'est pas donné** : ERA5, par le service gratuit Open-Meteo, réservé à un usage non commercial. La commande l'annonce et n'envoie que le jour et la position arrondie à 0,25°. `--wind-from` et `--wind-speed` donnent le vent soi-même, `--offline` coupe Internet.

**Limites.** L'image ne dit ni la cause ni la durée de l'arrêt. Une machine en panne restée face au vent n'est pas vue. Environ 4 lectures sur 10 ne sont pas jugées, surtout par vent faible. La commande trouve des machines **à l'arrêt**, pas des machines mal réglées.

### Études faites depuis la 1.6.1

Nouveaux scripts (85 à 113), textes et tests.

- **Éoliennes à l'arrêt, Danemark, 2 971 machines jamais vues** (essai 34, `docs/arretees_danemark.jpg`) : 48 alertes sur 48 confirmées à l'œil et à l'aveugle, 18 sur 22 par la production que publie l'État. La liste des machines disparues, elle, est fausse à moitié : le registre donne de mauvaises coordonnées.
- **« Vue, puis absente », même pays, photos de 2017 et 2021** (essai 36) : 90 alertes sur 101 sont radiées du registre, 85 machines démontées sur 100 sont trouvées. Les deux critères sont manqués de peu.
- **La même règle sur de vraies images satellite, 50 pays** (essai 37) : 18 alertes neuves sur 19 confirmées à l'œil.
- **Une vraie machine tournée exprès, en France** (essai 35) : `eolien offsets` la signale 79 fois sur 100 avec 15 dates, 91 avec 20. Il en fallait 80 avec 15 : manqué de peu. Les erreurs de lecture y sont tirées au sort.
- **Une éolienne suisse décalée exprès** (essai 33) : manqué, le calcul par la puissance ne retrouve pas le décalage.

- **Un parc entier tourné de 3 à 4° à gauche du vent, prouvé par ses capteurs publics** : Penmanshiel, en Écosse, chaque année depuis 2017 (essai 30, `docs/penmanshiel_defaut.png`). L'image va dans le même sens, mais ne l'aurait pas trouvé seule. Contrôlé ensuite de plusieurs façons : le côté tient, la taille va de 2 à 5,6°. L'exploitant n'a publié aucune raison.
- **L'éolienne suspecte d'Allemagne est retrouvée** sur des images neuves : 17,5° à droite de ses voisines, neuf dates sur neuf (essai 26). Cause inconnue : rien n'a été mesuré au sol.
- **Quarante et une éoliennes britanniques, l'image face aux capteurs** (essai 29) : les trois critères sont manqués, une suspecte sur huit est confirmée.
- **Un parc chinois de 134 éoliennes, capteurs publics** (essai 31) : le critère principal est manqué. Neuf machines restent décalées du même côté pendant dix-huit mois, un indice fort trouvé après coup.
- **Un parc grec et un parc d'Irlande du Nord, capteurs publics** (essai 32) : aucun défaut trouvé, mais ces données ne permettaient pas d'en voir un. Six mois, et un signal vingt à quarante fois plus petit que le bruit.
- **Les Pays-Bas, 2 860 éoliennes, photos et laser** (essai 28) : 0,5 % des machines au plus s'écartent durablement de plus de 10° de leurs voisines. Aucun mauvais réglage établi.

- **États-Unis, 26 684 éoliennes**, photos d'avion de 2010 à 2025 et laser public (`docs/protocole_solutions.md`, essai 17) : aucune machine mal alignée n'est établie. Sur 16 suspectes des photos, le laser n'en retrouve que 1,9° en moyenne au lieu de 17°.
- **La meilleure candidate, dans l'Illinois, est démentie** par Google Earth : −2,5° sur six dates neuves (essai 18). La suivante, dans l'Indiana, n'est pas confirmée par les photos de l'État (essai 19).
- **Danemark, production publique et photos à 10 cm** (essai 27) : 39 éoliennes produisent d'un coup 4 % de plus que leurs voisines ou davantage, mais les photos de 2017 à 2025 ne montrent aucun défaut corrigé. L'écart d'une machine à ses voisines ne se répète pas d'une année à l'autre.
- **Reste de l'Amérique du Sud** (essai 25) : 869 éoliennes de plus jugées avec CBERS-4A, aucune mal tournée de 10° ou plus.
- **Un exemple à montrer** : La Haute Borne avant et après l'automne 2014, un graphique et des images satellite (`docs/solutions.md`).
- **Une éolienne mal tournée, trouvée par l'image et confirmée par d'autres images**, au Chili : 10 à 15° à gauche de ses voisines, de 2017 à 2026 (essai 23, `docs/chili_ecarts.png`). Cause inconnue : rien n'a été mesuré au sol.
- **La suspecte du Brésil n'est pas confirmée** : −5° sur Google Earth au lieu de +8° (essai 23). Un changement en 2021 est cherché à l'œil et manqué de peu, 14,5° au lieu de 15 (essai 24).
- **Trois éoliennes en panne, vues sur une seule image et nommées par l'État**, à Beaucaire et à Framerville (essais 21 et 22) : elles regardent à plus de 80° de leurs voisines. Illustration dans `docs/arretees_france.jpg`. Ce sont des pannes, pas des mauvais réglages.
- **Une éolienne arrêtée, vue par l'image et confirmée par l'État**, à Greneville-en-Beauce, selon une règle écrite d'avance (essai 20). Mais le tri qui l'a trouvée ne fait pas mieux que le hasard : chaque machine doit être vérifiée par un document. Deux incendies de 2025, absents de notre liste, se voient aussi.
- **La machine de Wallonie n'est pas tranchée** par Google Earth : deux dates utilisables pour quatre demandées (essai 16).

## 1.6.1

Mêmes réseaux, mêmes directions et mêmes marges que la 1.6.0. **Une seule chose change** : ce que l'outil dit d'une machine cachée par un bord d'image blanc. Les chiffres mesurés avec la 1.6.0 restent valables.

### Corrigé
- **Une machine tout près d'un bord d'image blanc, que le fichier ne déclare pas comme vide, n'est plus dite absente** : elle part « à vérifier », motif « image blanche à cet endroit ». Beaucoup de services de cartes donnent de tels bords. Contrôlé sur 877 scènes, règle et critères écrits avant : aucune lecture acceptée ne change, et 2 des 796 « aucune éolienne visible » deviennent « à vérifier », toutes deux sur un sol vraiment blanc (`docs/protocole_corrections.md`).

### Études faites depuis la 1.6.0

Nouveaux scripts (74, 78 à 84), textes et tests.

- **Toute la France**, 589 parcs et 6 776 machines sur les images gratuites de l'IGN (`docs/protocole_france.md`) : aucune machine mal alignée n'est établie. En revanche, l'outil signale 13 machines disparues, dont 6 confirmées à l'œil : les six sont des accidents officiels, retrouvés dans les dossiers de l'État. L'une d'elles, brûlée, avait été vue bloquée dans la même direction pendant un an. Il voit aussi une machine manquer après 12 accidents publics sur 27.
- **Wallonie et Mecklembourg-Poméranie**, 120 parcs (`docs/protocole_solutions.md`, essais 14 et 15) : une machine de Wallonie remplit toutes les conditions écrites d'avance pour un défaut d'alignement, la première du projet. C'est une suspecte, pas une preuve : sa plus proche voisine penche de l'autre côté, l'écart est plus petit depuis 2024, un relevé laser d'un seul jour ne le montre pas, et aucune mesure au sol n'existe.
- **Nouveaux réseaux, appris sur des orientations mesurées au laser : essai manqué** (`docs/protocole_reseau.md`). 6 à 9 % de mieux au lieu de 10, et le gain n'est pas sûr. La réserve laser reste fermée.
- **Remesuré avec la 1.6.0** : 75 % des machines acceptées dans l'essai des 40 pays (68 % en 1.3.0), une erreur franche sur 322 lectures jugées ; 25 éoliennes par seconde au lieu de 20 ; `eolien find` retrouve 86 % des machines au lieu de 77 %, mais 7 de ses 229 trouvailles sont fausses au lieu d'une sur 142.
- **`eolien find` sur 330 autres lieux** (`docs/protocole_corrections.md`) : 91 % des machines retrouvées, 19 fausses sur 483. Une règle pour écarter les fausses a été essayée et abandonnée : elle retirait aussi 10 vraies machines.
- **`--close-up` refait avec la 1.6.0** : 77 machines repêchées sur 2 344 photos au lieu de 113, car il y a moins de refus au départ. Toujours aucune erreur franche.
- **Textes relus par un relecteur automatique indépendant**, chiffres recalculés : vingt passages corrigés, surtout des phrases trop sûres d'elles. Les principaux : une alerte de `eolien offsets` n'est pas un défaut (62 % seulement sont du même côté vues d'avion, 50 % par hasard) ; la plupart des machines de France sont dans des zones d'apprentissage (ailleurs, même résultat) ; à La Haute Borne, l'image n'avait vu que deux machines sur quatre.

## 1.6.0

Mêmes réseaux et mêmes marges que la 1.5.1. **Aucune direction, aucun statut ni aucune marge ne change** : 1 904 lectures sur 336 vraies images, avec et sans l'heure, sont identiques à la dernière décimale. Seules exceptions : une machine listée deux fois, et une fiche d'Airbus, dont la direction du satellite était mal comprise. Ce qui change : `eolien offsets`, et ce que l'outil fait des fichiers et des réglages qu'on lui donne.

### Changé
- **`eolien offsets` retire le virage du vent.** Dans un grand parc ou en terrain accidenté, le vent tourne d'un bout à l'autre, et les machines des bords paraissaient toutes mal réglées. Ce virage est retiré quand il est net (nouvelle colonne `wind_turn_deg`). En Amérique du Sud, 19 alertes au lieu de 32 ; aux Pays-Bas et en Flandre, 38 au lieu de 42. Un défaut ajouté de 10 ou 15° est retrouvé presque aussi souvent (62 et 92 % au lieu de 65 et 91 % ; 63 et 94 % au lieu de 64 et 95 %). Une machine très à l'écart garde tout son écart : seule au loin, elle fixerait la pente, et son défaut serait pris pour du vent.
- **`eolien offsets` compte les jours, plus les fichiers.** Trois images de la même minute comptaient pour trois dates : sur 30 machines saines simulées, 19 étaient alors signalées à tort. Les images prises à moins de 12 heures d'écart ne font plus qu'une date ; si l'heure manque, un avertissement le dit.
- **Une erreur s'affiche en une phrase**, avant toute lecture, au lieu d'un message Python ; code retour 2. `eolien -v` montre le détail.
- **Rien n'est remplacé sans le demander** : ni un fichier donné à lire, ni une liste faite à la main. `find` s'arrête si sa sortie existe ; `offsets` ne remplace que son propre résultat.
- `eolien sheet` : sans heure de prise, l'image de la machine prend toute la case ; les pages d'un lancement précédent sont retirées ; les statuts mal écrits sont refusés.
- `python -m eolien.monitor` rend le code 2 quand un fichier est illisible, 1 seulement pour une vraie alerte.

### Corrigé
Une lecture pouvait être faussée ou perdue sans prévenir :
- Une date sans heure, ou à la française, était prise pour minuit ou pour un autre jour : l'ombre était cherchée au mauvais endroit. Refusée, avec les formes acceptées. L'heure collée des noms de fichiers d'Airbus est comprise.
- La fiche d'une **autre** image du même dossier pouvait servir. Elle doit porter le nom de l'image, ou l'image être seule. La fiche de Planet, commune aux images d'une prise, est reconnue ; deux fiches de la même prise à une fraction de seconde près ne sont plus écartées.
- **Fiches d'Airbus (Pléiades, SPOT)** : le sens du balayage, presque toujours 180°, était pris pour la direction du satellite. Des machines justes partaient en vérification. La direction est maintenant calculée avec les angles en travers et en long ; vérifiée sur 44 prises dont l'IGN publie la direction : 2° d'écart médian.
- Une machine listée deux fois votait deux fois pour la direction du parc, et pouvait faire retourner une voisine peu nette.
- `eolien offsets` additionnait les écarts de deux machines différentes portant le même numéro (dates lues sans liste) : refusé au-delà de 100 m. Avec `--wind-from` sans vitesse, toutes les dates étaient ignorées.
- Un guillemet jamais refermé, ou des virgules décimales dans un fichier séparé par des virgules, faisaient perdre ou déplacer des machines.
- Un GeoJSON dont l'identifiant est à la fois dans l'objet et dans ses propriétés : c'est celui des propriétés qui compte.
- `--resume` prenait pour faite l'image du même nom d'un autre dossier, ou une scène dont le remplacement avait été interrompu.
- `eolien sheet` avec `--scene` et plusieurs rapports dessinait les lectures d'une image sur une autre.
- Manifeste : `Hub-Height` vaut `hub_height` ; une colonne inconnue est signalée au lieu d'être ignorée.
- Avec `--workers`, un processus arrêté de force faisait perdre tout le compte rendu du lot.
- Images à palette de couleurs ; images plus fines que 0,2 m, qui demandaient trop de mémoire ; textes et sorties sous Windows.

### Signalé par un avertissement
- `find` sur une image prise de biais sans l'angle de visée ; une ou deux machines introuvables quand l'azimut de visée annoncé est peut-être inversé ; `--close-up` sans effet ; identifiants vides ou donnés à plusieurs machines ; fiche du fournisseur laissée de côté.

Ces défauts ont été cherchés par trois relecteurs automatiques indépendants, puis reproduits, corrigés et testés un par un.

### Documentation
- `docs/exemple.md` : un exemple complet, avec de vraies images, de l'image satellite à la machine à inspecter. Ses 192 lectures sur photos aériennes ont toutes été contrôlées à l'œil, sans erreur trouvée. À refaire avec `scripts/73_example.py`.
- `docs/blocages.md` : ce que l'outil ne sait pas encore faire, et le vrai problème derrière chaque point. Chiffres refaits par `scripts/61_blockers.py`.
- `docs/solutions.md` et `docs/protocole_solutions.md` : solutions aux deux premiers points. Treize essais, vingt-deux critères écrits d'avance, quatorze manqués. Scripts 62 à 65, 67 à 72 et 75 à 77.
    - **Un vrai défaut d'alignement**, à La Haute Borne : trois lectures de 2014, sur deux des quatre machines, les montraient 7° à gauche du vent. La puissance le confirme sans image pour les quatre (4 à 10° selon la méthode, dont celle d'un outil public), et montre qu'il a disparu à l'automne 2014.
    - Avec 10 à 20 dates d'images gratuites, `eolien offsets` retrouve le plus souvent un défaut de 10 à 15° : satellite à 2 m en Amérique du Sud (18 parcs), photos d'avion annuelles aux Pays-Bas et en Flandre (120 parcs). Trois machines suspectes sur environ 2 200, aucune confirmée.
    - Deux images à moins de 5 minutes sont lues à 2,2° près. Contre des capteurs, sur deux images Pléiades à 0,5 m : 8,4° ; sur deux vols d'avion : 18,1°. Critères manqués ; huit nacelles sur dix tournaient.
    - Une machine seule dans l'image, sans l'heure : 4 lectures fausses sur 514 acceptées.
    - Ce que rapporte une machine réalignée : environ 1 à 3 % de production par an pour 10° (calcul, pas mesure).
- `docs/etude.md` : l'outil comparé à la météo seule, face au laser. Script 66.
- `docs/exploitation.md` : `eolien offsets` signale à tort des machines quand le vent tourne d'un bout à l'autre du parc ; que faire d'une machine seule dans son image.

### Corrigé
- Documentation : « à 1,5 m, la moitié des machines sont refusées » était faux. Les images dataient de 2014 à 2017, et la plupart des machines « absentes » n'étaient pas encore construites. Sur des images de 2023 à 2025, 80 % sont acceptées (mesuré avec la 1.2.0).

## 1.5.1

Mêmes réseaux que la 1.5.0 : **seule la marge d'erreur change**. Azimuts, statuts et motifs sont identiques.

### Changé
- **Marges d'erreur (`half_width_90_deg`) refaites pour les réseaux de la 1.5.0** : 9,5° pour les lectures nettes (5,4 à 7,6° avant), 11° pour les autres (12,9°), 11,4° inchangé pour une lecture seule peu nette. En moyenne, 10,2° au lieu de 9,4°. Règle publiée d'avance (`docs/protocole_marges.md`). **Aucun azimut, statut ni motif ne change.**
- Part des cas où la marge contient la vraie orientation : en Estonie, contre le laser, 95 → 96 % avec l'heure et 89 → 95 % sans ; sur des photos du monde laissées de côté pendant le réglage, 90 → 92 % une fois retiré le bruit de l'annotation à l'œil.

### Mesuré
- **Des machines jamais vues** (Espagne, Canaries, Flandre, Luxembourg, Japon), photos d'avion contre laser, règle publiée d'avance : 405 machines acceptées sur 458 avec l'heure, écart médian de 2,5°, 3 écarts de plus de 30°. Les nouvelles marges y contiennent la vraie orientation dans 94 % des cas avec l'heure, 93 % sans (anciennes : 93 et 87 %).
- Les réseaux `models/monde` n'y acceptent pas davantage de machines que ceux du paquet.

### Documentation
- `docs/donnees.md` : inventaire des données gratuites, 82 sources avec licences et accès. `data/satellite_vues.csv` : 1 179 vues satellite fines, orientations à annoter. Les images à usage non commercial sont désormais utilisables pour le projet ; des réseaux appris dessus resteraient à part, comme `models/monde/`.

### Corrigé
- Documentation : les 71 % attribués à la marge de la 1.4.0 sur les photos du monde étaient calculés avec les marges de la 1.3.1. C'est 77 %.

## 1.5.0

Nouveaux réseaux : **les azimuts et les statuts changent**. Commandes, champs de sortie, seuils et règles restent ceux de la 1.4.0.

### Changé
- **Un apprentissage de plus, sur des images libres du monde entier** : satellite (Satellogic EarthView, 1 m, CC BY 4.0) et photos aériennes américaines (NAIP, domaine public). Toujours aucune image à usage non commercial.
- **Davantage de machines lues, à justesse égale.** Examen à règles publiées d'avance (`docs/protocole_libre.md`), sept critères tenus sur sept : 2 003 machines acceptées au lieu de 1 929 sur 2 344 photos du monde, 2,3 % d'erreurs franches pour les deux versions.
- **Petites éoliennes** : dans un grand parc californien, avec l'heure de la photo, 169 acceptées au lieu de 53 pour des pales de moins de 18 m, écart médian au laser de 4,8° au lieu de 9,7°. Mesuré en Californie seulement.

### À savoir
- **Ne mélangez pas deux versions dans une même série de dates** (`eolien offsets`) : relisez toutes les images avec `--overwrite`.
- Marges d'erreur (`half_width_90_deg`) : inchangées, réglées sur les réseaux de la 1.4.0. Sur les photos du monde jugées à l'œil, elles contiennent l'azimut dans 78 % des cas, pas 90 % (77 % en 1.4.0 ; 71 % écrit d'abord, par erreur).
- **Lieux sans éolienne** : 133 sur 877 partent « à vérifier », au lieu de 96 en 1.4.0. Aucune machine inventée n'est acceptée. Une première candidate en envoyait 318 ; ce défaut, trouvé juste avant la livraison, a été corrigé.
- Pour retrouver les réseaux précédents : `src/eolien/weights/` au commit `5211c09`, à donner à `--models`.

## 1.4.0

Sans option, les lectures sont celles de la 1.3.1, sauf quand deux positions de la liste mènent à la même machine.

### Corrigé
- **Une machine comptée deux fois** : une position périmée ou en double, près d'une vraie machine, recevait sa direction, et les deux étaient acceptées. La position la plus proche la garde ; l'autre part en vérification, motif « même machine que… », avec un avertissement. Dans l'examen du gros plan, cinq paires sur 2 508 scènes.
- **Heure de prise impossible** (soleil couché) ou soleil trop bas ou trop haut : l'ombre n'était pas lue, sans que rien ne le dise. Un avertissement l'annonce.
- **Marge d'erreur trop étroite** (`half_width_90_deg`). Elle venait du seul écart entre la machine et son ombre, qui ne voit pas une erreur commune aux deux : 4° sont ajoutés en quadrature. Les machines repêchées en gros plan ont leur propre marge, 14,4°. Part des cas où elle contient l'azimut, sur des images laissées de côté pendant le réglage : Maxar 82 → 89 %, gros plan 82 → 90 %. Aucun azimut ni statut ne change.

### Changé
- **`eolien run` n'écrase plus rien sans qu'on le demande.** Si `--out` contient déjà un résultat d'une des scènes, la commande s'arrête avant tout calcul. `--resume` ne lit que les scènes manquantes, `--overwrite` remplace. **Une tâche programmée qui réécrit toujours au même endroit doit ajouter `--overwrite`.**

### Ajouté
- **Alerte de distance** : une machine lue à plus de 40 m de sa position est signalée dans `reasons` et par un avertissement, sans changer son statut. Champ `hub_offset_m` pour toutes. Cela concerne 0,8 % des lectures acceptées de l'examen du gros plan.
- Champ `acquired` : date et heure de prise, en UTC, dans le CSV et le GeoJSON.
- **`--close-up 1.7` : seconde lecture, en gros plan, des machines refusées.** Examen à règles publiées d'avance (`docs/protocole_gros_plan.md`), sur 2 344 photos : 113 machines de plus (82 → 87 %), aucune erreur franche parmi elles, aucune lecture perdue ni modifiée. **Éteinte par défaut** : en Inde, le gain est de 8 points, pas les 15 exigés.
- Champ `close_up` : vrai si la machine a été repêchée ainsi.

## 1.3.1

Aucun réseau ni seuil ne change : les lectures acceptées sont celles de la 1.3.0. Corrige des cas où le résultat était faux ou trompeur sans prévenir.

### Corrigé
- **Machine sous un nuage** : déclarée absente. Elle part maintenant en vérification, motif « sol invisible », avec un avertissement.
- **Bord d'image sans données** déclaré autrement que par zéro (255, 65535, `NaN`...) : les machines y étaient déclarées absentes, ou lues dans le vide. Elles sont maintenant `outside`.
- **Fichiers écrits par Excel** : identifiants perdus en silence (CSV UTF-8), points-virgules et virgules décimales refusés. Ils sont lus, pour les positions comme pour le manifeste.
- **Adresses `https://` dans un manifeste** : elles étaient abîmées.

### Ajouté
- Avertissements : colonne `id` absente, identifiants en double.
- `eolien.monitor` compte à part les positions au sol invisible (`sol_invisible`).

### Documentation
- Essai mondial : 2 664 **photos** de 1 235 machines, et non 2 664 machines. Essai France : borne de 0,7 % au lieu de 0,5 %, car les lectures d'une même image ne sont pas indépendantes.

## 1.3.0

Adoptée par décision du responsable du projet, malgré trois critères manqués sur huit fixés d'avance (`docs/protocole_monde.md`). Mesurée sous le nom de 1.3.0rc3.

### Modifié
- **Machine et ombre sont réunies en une seule lecture**, au lieu d'un simple contrôle. Erreurs franches parmi les lectures acceptées : 0 % (moins de 1,3) au lieu de 4,0 % dans le monde, 0 % (moins de 0,5) au lieu de 1,6 % en France.
- **L'angle de visée devient facultatif** : l'inclinaison des mâts est mesurée sur l'image. Un écart de calage de 12 à 25 m entre l'image et les positions est corrigé aussi.
- **Quatre réseaux neufs**, appris seulement sur des images à licence ouverte. 68 % des machines acceptées dans le monde, au lieu de 61 %.
- Sans ombre là où le soleil en impose une, la machine part en vérification.
- Seuils d'acceptation : confiance de 0,7 pour les deux lectures réunies, 0,8 pour la machine seule (0,6 auparavant).

### Ajouté
- `eolien sheet` : planches des machines à vérifier à l'œil.
- `eolien offsets` : défauts d'alignement persistants, sur plusieurs dates.
- `eolien find` : recherche des machines sans liste de positions, **à l'essai** (77 % retrouvées, 90 % attendus).
- Lecture automatique des métadonnées Airbus, Maxar, Planet et STAC (`--no-metadata` pour s'en passer).
- Champs `machine_yaw_deg`, `machine_confidence`, `shadow_presence`, `hub_height_m`, `read_from`.
- Colonne `hub_height` facultative dans la liste des positions.
- Deux bancs d'essai à règles publiées d'avance, annotations et chiffres compris : `docs/protocole_vent.md`, `docs/protocole_monde.md`.
- Seconde validation sur capteurs, à La Haute Borne (`docs/protocole_haute_borne.md`), et calage du nord des nacelles par les sillages (`scripts/33_north_by_wakes.py`).
- `models/monde/` : seconds réseaux, 77 % de machines acceptées, appris en partie sur l'archive fMoW, à usage non commercial (`--models models/monde`). Avis d'un juriste d'abord : voir le README.
- Licence MIT, sauf pour les réseaux « monde » et les données de tiers (README).
- Lectures et annotations des deux bancs d'essai publiées ; un test refait les taux annoncés à chaque modification du dépôt.

### À savoir avant de mettre à jour
- **Donnez l'heure de prise** : sans elle, pas d'ombre, donc moins de machines acceptées.
- Les confiances ne se comparent pas à celles de la 1.2.0.
- **Moins bonne que la 1.2.0 sur deux petits jeux** : 91 lectures à moins de 10° sur 99 images Maxar, contre 95 ; 3,6° d'écart médian à SMARTEOLE, contre 1,9°.
- L'intervalle à 90 % contient l'azimut annoté dans 93 % des cas de l'examen mondial, mais 80 % sur les images Maxar.

Candidates : 1.3.0rc1 (commit `ba01736`), premier code et réseaux du paquet ; 1.3.0rc2 (commit `c3cf37a`), code actuel et réseaux « monde » ; 1.3.0rc3 (commit `4865537`), identique à cette version.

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

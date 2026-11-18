# S8 — Relecture critique des cas 0, A, B, C, D, E, F (17/11/2026)

Relecture avant envoi aux étudiants, en pommes 0.11.0 / pommes_craft 0.6.0, sur le commit `1d19f64` (dépôt local,
non poussé). Sept relecteurs indépendants (un par cas, lecture seule) ont recalculé les chiffres affichés depuis
`results.json`, relu les modèles contre les textes et cherché ce qui manque ; leurs constats ont été vérifiés par
sondage avant d'être repris ici. Les **corrections mécaniques** (textes, statuts, légendes, un compteur, un défaut de
code) sont appliquées dans le commit `736bbe7` ; les pages, figures et notebooks touchés sont reconstruits dans le
commit suivant. Tout le reste est classé ci-dessous : **bloquant** (à faire avant de montrer le cas), **à corriger**
(avant le cours si possible), **suggestion**.

## Ce qui tient

- **Clone neuf.** `git clone` + venv Python 3.12 (python.org) + `pip install -r requirements.txt` : 35 s à froid,
  `pip check` propre, pommes 0.11.0, pommes_craft 0.6.0, linopy 0.10.1, highspy 1.15.1. Tests prix 5/5 (dont le
  téléchargement contrôlé d'un fichier), météo 6/6, cas 13/13 (3 min 30). Le gabarit tourne tel quel (14 s).
- **Grilles rapides depuis le clone**, sans réseau ni jeton : A 33 s, B 25 s, C 16 s, E 32 s, F 1 min 48, D 5 min 05
  (MacBook Pro M3 Max chargé par d'autres calculs ; compter 2 à 3 fois plus sur un portable). Résultats identiques à
  ceux du dépôt pour tout ce qui est un coût, un gain, un revenu, un verdict ; seules diffèrent des grandeurs de
  dispatch non uniques (flux par frontière en F, heures de délestage en C, pointe de recharge en B).
- **Les chiffres affichés sont ceux des calculs.** Pour chaque cas, 5 à 15 chiffres du README, de la page et du
  notebook ont été retrouvés dans `results.json` (ou recalculés depuis les Parquet pour le cas 0) : aucun écart, hors
  les arrondis listés plus bas. Les annualisations (A : 0,0640 ; C : 0,0578 ; F : 0,0505) et les conversions
  d'unités ont été refaites à la main.
- **Rien d'interne.** Arbre courant : aucun chemin local, aucune mention d'étude commanditée, d'article non publié
  (au-delà de « Girard et al. 2026, en préparation ») ni de nom de personne non créditée volontairement. Historique :
  le commit `2fffb88` (cas Fos, accepté par la décision du 07/11), un crédit nominatif (prix d'une thèse) dans
  d'anciens README (déjà poussés) et des chemins `/Users/…` dans des sorties de notebooks (`c879dc2`, poussé, retirés
  depuis). `interne/` et `VISION.md` ne sont pas suivis. Restaient trois traces de travail dans le README racine
  (nom d'un fichier de plan, identifiant de tâche, nom d'une machine) : retirées.
- **Chaque page** est autonome (aucune ressource distante), imprime « cas d'école, pas une prévision », les jeux de
  prix, leur licence et le commit ; les notebooks n'ont ni erreur ni chemin local dans leurs sorties.

## Transversal

**Bloquant**

- Aucun.

**À corriger**

- **Grilles calculées sur un arbre modifié.** Les six `results.json` portent `commit : « xxx + modifs »` (A :
  `e66df6a`, B et C : `82370b8`, D : `8f67ed2`, E : `ef0a206`, F : `c1bf704`) : le commit inscrit ne contient pas
  le code qui a produit la grille, et pour D, pas même le cas. Les empreintes des fichiers (`model.py`, `grid.py`,
  `hypotheses.yaml`) enregistrées à côté correspondent aux fichiers actuels, sauf `D/model.py` (crochet `drop=True`
  de la montée 0.11, sans effet sur les résultats : revérifié sur 4 sites). À faire avant la publication des pages :
  relancer chaque grille depuis un arbre propre (≈ 1 h 40 en tout, D avec `--workers 6`), écrire dans `meta` les
  versions de pommes et de pommes_craft, et faire lire ces versions par le pied de page (seul le cas A le fait ;
  B, C, D, E les écrivent en dur : « pommes 0.9.0, pommes_craft 0.5.1 », vrai pour la grille, faux pour
  l'environnement que l'étudiant installe). **E fait (18/11)** : grille au commit `b90675d` sans « + modifs », versions
  dans `meta`, lues par le pied ; le cas 0 n'a pas de grille.
- **Hypothèses non lues par le modèle** alors que l'en-tête de chaque `hypotheses.yaml` promet « le modèle les
  lit ». Relevé : A (`plafond`, facteurs BNEF et NREL recopiés, pente des échanges 0,25 et valeur de l'hydrogène 60
  de la calibration) ; B (`pente`, `valeur_h2`, `tailles`, `PENTE_FORTE`, durée des batteries N03, rendements STEP
  et batterie) ; D (part de 42 % en dur) ; E (rendements, coûts, 0,202 et 0,08 recopiés dans le notebook et la page ;
  puissance du stockage libre et gratuite, sans ligne) ; F (`ntc_fr_es`, `ntc_fr_de` non lus ; gaz 30,3 €/MWh, CO₂
  197,5 €/t, nucléaire 15,63 €/MWh, rendements, `HURDLE` sans ligne). Deux voies : lire chaque valeur par `H.value`,
  ou écrire « lu dans `data/…` » dans la source et retirer la promesse de l'en-tête. **E fait (18/11)** (stockage,
  notebook, page, figures) ; le cas 0 a maintenant son `hypotheses.yaml`, lu par `analyse.py`.
- **Statuts à relever** après lecture de la source primaire : `facteur_co2_gaz` 0,202 tCO₂/MWh (D, E : « mémoire »,
  c'est la valeur par défaut du GIEC 2006, vol. 2, tableau 2.2, 56 100 kg/TJ) ; `kg_par_mwh` (D : « mémoire », PCI de
  120 MJ/kg, directive 2018/2001 annexe III) ; `part_rfnbo` 42 % (D : « mémoire » ; RED III art. 22 bis : 42 % en
  2030, **60 % en 2035**, objectif de l'État membre, pas d'un site ; le texte officiel n'a pas pu être relu ici) ;
  les coûts DEA du cas E sont « repris » alors que la fiche est citée à la page près.
- ~~« Jodry et al., Energy Policy 2026 » sans DOI~~ : DOI 10.1016/j.enpol.2026.115258 **ajouté** (datapackage, pieds de
  page, notebooks A et E ; décision du 17/11).
- **README racine** : « Python 3.12 ou 3.13 » n'est vérifié qu'en 3.12.

**Suggestion**

- Le Cerveau n'a de fiche ni sur les coûts de batteries (TYNDP, NREL, BNEF), ni sur l'ETS2, ni sur le golfe de
  Gascogne : les chiffres de filière des cas reposent sur les sources citées dans `hypotheses.yaml`, pas sur une
  seconde lecture. Il confirme le PCI de l'hydrogène (33,36 kWh/kg ; le cas D écrit 33,33) et le GIEC 56,1 tCO₂/TJ.
- `data/construire_*.py` prennent par défaut `~/Documents/Code/Data/…` : préférer une option `--source` obligatoire.

## Cas 0 — les scénarios de prix

Vérifié : les 15 séries centrales françaises recalculées depuis les Parquet collent au centime au notebook et à la
page (2030 : 60,2 / 57,5 / 55,9 / 61,5 €/MWh ; 2040 : 73,3 / 65,3 / 44,0 / 56,9 ; σ 176 ; 42 h ≥ 1 000 ; 681 h < 5).
Figures identiques au pixel une fois régénérées. Page autonome.

**Bloquant**

- ~~**Le cas ne répond pas à « pourquoi ».**~~ **Fait (18/11)** : section « Pourquoi » du notebook, de la page et du
  README (`analyse.pourquoi`, `analyse.paliers`, figure `pourquoi_{fr,en}.png`, valeurs de lecture dans
  `00_prix/hypotheses.yaml`, test). Les chiffres ci-dessous se retrouvent ; s'y ajoutent la trajectoire française
  (PPE contre TYNDP : 42 contre 52 €/MWh en 2030, 35 contre 38 en 2040), l'asymétrie de la demande (+7,5 % crée 27 h
  à 1 000 €/MWh ou plus, ≈ 9 €/MWh de la moyenne) et la pente du gaz (0,83 €/MWh par €/MWh en 2030, 0,47 en 2040).
  Sans ses 42 heures, la moyenne du TYNDP 2024 NT 2040 baisse de 11,6 €/MWh (elles y pèsent 11,9). Paliers de 2030 :
  rendements implicites 0,55 (TYNDP 2024) et 0,60 (TYNDP 2026), cycles combinés du TYNDP 2026 à 90,3-96,6 €/MWh. Texte
  d'origine : Page et notebook dressent le constat et listent les artefacts ; la carte
  promet « gaz et CO₂, parc, demande, météo » puis renvoie la décomposition à un mini-projet. Les données du dépôt
  suffisent, sans optimisation. Chiffres calculés par le relecteur pour la France, à mettre dans une section
  « Pourquoi » (notebook et page) : météo (POMMES, 30 WS) 38-64 €/MWh en 2030 et 16-72 en 2040, soit autant que
  l'écart entre jeux en 2040 ; gaz de 15 à 65 €/MWh (d1000, WS003) 38 → 80 ; demande ± 7,5 % (g30) 27 → 79 ; modèle à
  hypothèses et météo égales (WS071, gaz du TYNDP) : TYNDP 2026 65,3 contre POMMES 44,0 ; les 42 h ≥ 1 000 €/MWh du
  TYNDP 2024 NT 2040 pèsent 11,9 €/MWh de moyenne (73,3 → 61,7) et font passer σ de 176 à 47 ; gaz et CO₂ de chaque
  jeu (déjà dans `D_electrolyseur/hypotheses.yaml`) expliquent les paliers de 2030 (84 contre 91 €/MWh).

**À corriger**

- ~~Attribution causale fausse~~ (notebook : « gas moves the price more than the choice of model » ; les 132 séries
  mêlent gaz et demande, et l'effet du modèle en 2040, −21 €/MWh, égale le balayage du gaz) : **réécrit**.
- ~~Plafond mal décrit~~ : `h_au_max` testait l'égalité exacte au maximum et sous-comptait (16 au lieu de 17 ;
  8 au lieu de 14 pour fos 2030) ; le TYNDP 2024 NT 2040 a 17 h à 3 000 et 25 h à ≈ 2 130 ; le TYNDP 2026 n'a pas de
  plafond fixe (1 000 à 2 864) ; la Suisse a −0,01 €/MWh dans le TYNDP 2026 (« jamais négatif » était faux) :
  **corrigés** (`price_stats.py`, datapackage, `data/prix/README.md`, page, notebook). La page et le notebook du
  cas 0 sont reconstruits ; le cas A compte déjà ses heures « au plafond » à partir de 1 000 €/MWh.
- ~~**Licence CC BY 4.0 du TYNDP**~~ **fait (18/11)** : `licence_url` et phrase relue le 18/11 (`licence_releve`) pour
  les deux TYNDP, fuseau « non précisé par la source » dans `heure_0`, version 2.5 (v40) du TYNDP 2024, `traitements`
  et `conditions` (au lieu de `licence`) pour `historique_stats`, dans le datapackage et `construire_prix.py`. Texte
  d'origine : aucun fichier ne dit d'où elle vient (ajouter `licence_url` et la date de relevé
  dans le datapackage, surtout pour le brouillon 2026) ; `heure_0` sans fuseau pour `tyndp2024`, `tyndp2026`,
  `fos_sur_mer` ; `tyndp2024` sans version ni date de téléchargement ; `historique_stats` sans `traitements` (heure de
  Paris, 29 février retiré, DE-LU, IT Nord : 352 h négatives en 2024 contre ≈ 359 souvent citées) et dont le champ
  « licence » n'est pas une licence.
- ~~**Reproductibilité surestimée**~~ **fait (18/11)** : tableau jeu par jeu de ce qui se refait dans
  `data/prix/README.md`. Texte d'origine : dans `data/prix/README.md` (« refait chaque jeu depuis sa source ») : faux pour
  l'historique (Parquet nettoyé local), `papier_tyndp` (hors dépôt) et le TYNDP 2026 (brouillon sans SHA-256 des
  sources) ; « ≈ 1,2 Go » contre « ≈ 2 Go » dans le script.
- **Détail des leviers du papier dans `scenarios.csv`** (22 leviers, VoLL de l'hydrogène à 1 500 et 500, fichiers
  `diag_*` dans le datapackage) : va au-delà de « en préparation » — question pour Robin (PLAN).
- ~~Notebook : la sortie de la cellule 3 cache NT 2030 et les voisins d'`etage1`~~ **fait** (union des années et des
  zones) ; ~~« in every set »~~ **corrigé**
  (TYNDP 2024 : 870 → 681 h de 2035 à 2040).

**Suggestion**

- ~~Nommer la filière de chaque palier ; moyenne pondérée des 3 WS ; `#choix` sur téléphone ; pied redondant~~ **faits
  (18/11)**, sauf deux paliers non identifiés (85,7 €/MWh de POMMES en 2030, rendement implicite 0,63 ; 27,3 €/MWh du
  TYNDP 2024), laissés en piste. Texte d'origine : nommer la filière de chaque palier (CCGT au gaz et au CO₂ du
  scénario ; 15,63 €/MWh commun au TYNDP 2026 et à POMMES) ; afficher la moyenne pondérée des 3 WS (62,8 contre 65,3
  pour le TYNDP 2026 en 2040) ; sur téléphone, `#choix` collé en haut sur trois rangées (passer en `position: static`
  sous 520 px) ; pied de page « CC BY 4.0 (CC-BY-4.0) » redondant.

## Cas A — batteries

Vérifié : annualisations, revenus du README (33,5 / 5,5 / 28,7 ; 54,8 / 20,9 / 34,8 ; 36,3 / 33,0 ; 25,7 → 16,9),
8,1 contre 8,2 GW, médianes 1,79 / 1,91 / 1,74 / 1,59, ≈ 90 GW de batteries chez les voisins et 0 en France avant
2040 ; revenu au prix d'équilibre cohérent avec `price_depth_hook`, échelle en σ exacte (test).

**Bloquant**

- ~~**Le n-ième GW garde les heures au plafond.**~~ **Fait** (reprise de A) : version sans plafond empilée dans les
  mêmes résolutions (30) ; TYNDP 2024 au coût Europe 2025 : 8,1 → 3,0 GW (2,0 – 4,2 sur s = 1,3 – 2,7) ; fos-sur-mer au
  coût NREL : 23,6 → 0 GW ; les deux tailles sur la page (bascule), dans le README et le notebook. Constat d'origine : `famille_nieme` ne tourne que sur les séries brutes : une heure à
  3 000 €/MWh ne baisse que de 18 €/MWh avec 10 GW. Résolution du relecteur (10 GW, s = 1,8, 2 h, centrales 2030) :
  fos-sur-mer 47,1 €/kW/an dont 20,9 en 15 h au plafond, **27,1 sans elles** (sous 34,8 et 40,9) ; TYNDP 2024 23,7,
  18,8 sans ses 2 h : au coût Europe 2025, la flotte rentable passe d'≈ 8 GW à ≈ 3 GW. Or les 33 points multi-nœuds
  de la calibration ont tous `h_plafond_0 = 0` : s est calée hors défaillance. Les phrases « 8 GW environ » et « au
  coût NREL, seul fos passe (16 à 33 GW) » reposent donc sur ces heures. Correction : empiler la version sans plafond
  dans les mêmes résolutions de `famille_nieme` (grille toujours ≤ 30), donner les deux tailles de flotte rentable
  sur la page et dans le README.

**À corriger**

- ~~Le point « NREL 2030 » n'est pas le coût du NREL~~ : 40,9 €/kW/an garde 25 ans, 4 % et 0,65 €/kW/an du TYNDP ;
  aux paramètres du NREL (15 ans, coût fixe en part de l'investissement) on obtient ≈ 70 à 80 : **dit** dans le
  README, l'hypothèse et le notebook (« investissement NREL, finance TYNDP ») ; la page garde l'étiquette courte.
- ~~`year_dec = 2030 + 25` en dur~~ (un autre `duree_vie` aurait rendu 0 GW sans erreur) : **lit `duree_vie`**.
- ~~« 0,3 – 0,8 » pour la France seule~~ ne se retrouve pas dans `calibration.json` (médianes 0,30 / 0,34 / 0,57 ;
  étendue 0,25 – 1,22 sur 3 WS ; 2,88 sur 30 WS) : **corrigé** partout ; ~~`change` 1,13 en « choix du cas »~~ →
  repris (BCE) ; ~~« décision du 17/11/2026 »~~ retiré.
- ~~Facteurs BNEF et NREL recopiés à la main~~ (**fait** : `facteur_cout` les calcule, test ; `plafond` lu ; `cal_*` lues
  par la calibration ; `cout_fixe` relu : le document du TYNDP 2024 donne 17 912 €/MW/an, 716 €/kW pour 4 h, 30 ans —
  coût annuel +4 % pour 2 h, question à Robin ; lien vers le document TYNDP 2024) (changer 177 ou 1,13 ne change rien ; seul le facteur NREL est testé) :
  les calculer dans `facteur_cout`. Trois entrées de la calibration sans ligne (défaillance 3 000, pente 0,25,
  hydrogène 60). `cout_fixe` 650 €/MW/an (0,12 %/an de l'investissement) à relire à la source. « via pommes-tyndp »
  sans lien.
- ~~**Limites à écrire**~~ (**fait**, page, README, notebook, carte ; 7 % → 46,5, 15 ans → 48,7 lus dans `couts`) : le revenu d'une année tenu 25 ans, 2040 comparé au coût du millésime 2030 ; ≈ 350 cycles/an
  sans usure ; 4 % est un taux de planificateur (15 ans : 48,7 €/kW/an ; 7 % sur 25 ans : 46,5 contre 34,8) ; pas de
  prix négatif, pas horaire ; prévision parfaite absente du `perimetre` de la carte ; dire si le « clés en main » de
  BNEF inclut raccordement et EPC.
- ~~« Un quart des séries », « 6 % » lisent le plan d'expérience~~ (**fait** : « part des séries du plan », page et notebook) POMMES comme des probabilités (poids des WS ignorés) :
  écrire « part des séries du plan » ou ventiler par prix du gaz.
- ~~Notebook : la conclusion « a few GW to ten GW at most » contredit le tableau~~ (**fait**) (23,6 GW fos / NREL ; 24,4 GW TYNDP
  2026 / Chine) ; dire que le n-ième GW n'est calculé que sur les séries centrales 2030.
- ~~« plafond de défaillance (3 000 €/MWh) »~~ faux pour le TYNDP 2026 (1 000 à 2 864) : **corrigé** page et notebook.
- ~~`calibration.json` sans empreintes~~ (**fait** : calibration relancée en entier, 46 résolutions, valeurs identiques ; commit,
  versions, empreintes de sept fichiers, toutes celles de `a137157` — le commit porte « + modifs » à cause du seul
  `results.json` de la grille, écrit avant dans le même arbre) (calibration.py, europe.py, systeme_fr.py, modèle du cas C) ; docstring « ≈ 50
  min » contre 3 596 s mesurées.
- ~~Carte : la piste « refaire la calibration sur les prix observés »~~ (**fait**) suppose des séries horaires non redistribuées
  (jeton ENTSO-E, hors règles du dépôt) ; « quatre jeux publiés » dont deux provisoires.

**Suggestion**

- Pente propre à 2030 pour la courbe 2030 (médiane 1,91) ; colonne « séries ≥ 40,9 » dans le tableau ; aux heures à
  0 €/MWh la charge ne devrait pas faire monter le prix (la calibration le montre : `hausse_charge` <
  `baisse_decharge`) ; « ce que rapporte le dernier GW » est r(σ), le revenu de la flotte n'augmente que de
  r + σ·r′(σ).

## Cas B — VE pilotés

Vérifié : les chiffres du README collent à `results.json` (591 / 452 / 301 / 93 h ; 54 → 47 € ; 63-84 € pour N03 ;
tableau des voitures preneuses de prix) ; le notebook (0.11) retrouve coûts et heures de la grille (0.9) ; stockage
cyclique, même énergie à la borne ; le N03 de 2025 (39 / 70 / 88 / 7 GW) bien relevé.

**Bloquant**

- ~~**La « recharge naturelle » n'est pas « chacun branche en rentrant », et ce n'est pas la même flotte que la
  pilotée.**~~ **Fait** (reprise de B) : recharge à l'arrivée construite sur les mêmes profils
  (`systeme_fr.recharge_arrivee` : 4 groupes, arrivées = hausses de la part branchée, pleine puissance ; pic à 17 h,
  0 h hors enveloppe, état de charge dans 106 GWh pour une fenêtre de 265) ; gain publié contre les deux références.
  Contre l'arrivée, le parc de 2035 déleste dès 16,6 M de voitures (0,2 TWh ; 8,2 TWh à 33 M) : gain 131 € dont 40 € de
  défaillance évitée à 16,6 M, dit sur la page. Constat d'origine : Le profil « Fixed » du TYNDP culmine à 13 h (25,4 GW pour 16,6 M de voitures), met 42 % de son énergie
  entre 10 h et 16 h et 15 % entre 18 h et 22 h (vérifié dans `data/systeme/fr_horaire.parquet`) : des heures creuses
  tarifaires. À 13 h en semaine la flotte pilotée n'a que 12,6 GW branchés : le profil naturel dépasse cette enveloppe
  372 h (1,1 TWh), et son état de charge implicite varie de 793 GWh contre une fenêtre de 266 GWh. Le gain et la
  « pointe deux fois la recharge naturelle » comparent donc deux flottes aux contraintes différentes. **La description
  est corrigée** (README, hypothèses, page, notebook : « profil non piloté du TYNDP, pic à 13 h ») ; reste à construire
  une vraie recharge à l'arrivée depuis les mêmes profils de conduite et de branchement (ou à publier le gain contre
  les deux références), ce qui demande de relancer la grille.
- ~~**Le « gain par voiture » oublie les primes d'échange.**~~ **Fait** : coût = objectif complet
  (`systeme_fr.primes_echange`, `cout_objectif_meur`, vérifié contre `lp.objective.value` à chaque résolution) ; WS032
  à 16,6 M : 59,5 € ; valeur pour le système 51 → 44 € (−13 %) et économie sur la facture 49 → 36 € (−26 %) affichées
  toutes deux ; « baisse peu » reformulé. Constat d'origine : `annualised_totex` n'inclut pas le terme que
  `exchange_hook` ajoute à l'objectif (vérifié : `systeme_fr.bilan` lit `annualised_totex`) ; sur WS032, l'objectif
  complet donne 59,5 €/an contre 62,7 affichés (−5 %). Et l'économie sur la facture (prix payé × kWh) tombe de 49 à
  36 €/an de 8 à 33 M de voitures (−26 %), contre −13 % pour la valeur système : « baisse peu » ne vaut que pour le
  système. Correction : coût = `lp.objective.value`, afficher les deux grandeurs, reformuler.

**À corriger**

- ~~« Le gain tient à la forme des prix plus qu'à leur niveau »~~ (**fait** : niveau 0,86, heures sous 10 €/MWh 0,04,
  part économisée 0,77 avec le coefficient de variation ; jeu POMMES 10 à 176 € selon le gaz) : sur les 293 séries, corrélation du gain 0,86 avec le
  prix moyen, 0,04 avec les heures sous 10 €/MWh (la **part** économisée, ≈ 35 %, suit la forme : 0,61). « fos-sur-mer
  donne les gains les plus forts » n'est vrai que des séries centrales (POMMES monte à 176 €).
- ~~**Pointe pilotée non unique**~~ (**fait** : pointe minimale à coût optimal, `systeme_fr.recharge_peak_hook`, 1 €/MW ;
  48 GW à 16,6 M) affichée comme un résultat (51,95 GW dans `results.json`, 54,3 dans le notebook,
  même coût et mêmes heures) : écrire « jusqu'à ≈ 50 GW (solution non unique) » ou calculer la pointe minimale à coût
  optimal.
- ~~« Les voitures prennent la place des exports et des électrolyseurs »~~ (**fait**, page et notebook) : l'électrolyse ne cède presque rien (36,4 →
  33,8 TWh), ce sont les exports (95 → 63) et les imports (15 → 48). Notebook : « ≈ 50 → ≈ 45 € » → « 54 → 47 € ».
- ~~Le gain N03 contient de la défaillance évitée~~ (**fait** : colonne « dont défaillance évitée », 0 à 20 € contre le
  profil du TYNDP) (WS065 : 240 GWh × 3 000 €/MWh ≈ 20 € par voiture sur 83) : le dire.
- ~~Capacités d'échange 22,0 / 28,3~~ → **22,0 / 27,6** (ce que lit le modèle, Irlande exclue) ; ~~`naturelle` en
  « vérifié » → « calculé »~~ ; hypothèses communes de RTE citées à la page de la fiche N03 (**non fait** : le rapport
  de RTE n'a pas été relu) ; ~~`n03_batteries` mêle fait et choix (2 h)~~ ; ~~lignes manquantes : bioénergies 7 GW
  (2025) / ≈ 2 GW (RTE), part pilotée 100 % alors que le TYNDP ne pilote que 15 % de la flotte en 2035~~ (**fait** ;
  bioénergies RTE en statut « mémoire » ; `pente`, `pente_forte`, `valeur_h2`, rendements, `tailles` lus).
- ~~2 911 kWh/an ≈ 22 000 km à 13 kWh/100 km~~ (**fait** : le TYNDP compte les voitures particulières seules, 16 900 km
  à 17,2 kWh/100 km ; gain aussi en €/MWh, 17,5 → 15,2) : invraisemblable pour une voiture française (≈ 12 000 km) ; donner aussi
  le gain en €/MWh, et vérifier ce que compte le TYNDP (utilitaires ?).
- ~~README : 1,75 M et 1,2 M variables contre 3,15 M et 1,5-1,8 M dans `results.json` ; `grid.py` annonce 10-15 min.~~
- ~~Notebook : la pente 0,25 s'affiche « 0.2 » (`display.precision = 1`).~~

**Suggestion**

- ~~Limites sur la page~~ (**fait**, sauf la voiture preneuse de prix face aux séries 2035) : pas de recharge au travail (10 % branchées de 6 h à 15 h), plancher 0 et plafond 3 000,
  demande hors VE fixe, voisins inertes, moins d'heures bon marché que le TYNDP (452 contre 786) ; afficher
  `prix_1000h_moins_cheres` ; ajouter la voiture preneuse de prix face aux séries 2035 ; la fourchette « 37 à 65 € »
  de la carte mêle tailles de flotte et années météo.

## Cas E — vapeur à 180 °C

Vérifié : les 40 valeurs du tableau, 24-43 €/MWh, 0-67 %, pentes 1,06 / 0,79 / 0,44, croisement vers 60 €/MWh de
gaz ; le tout électrique recalculé à la main depuis les prix retrouve le programme linéaire à 0,01 €/MWh ; aucun
chiffre d'un brouillon d'article.

**Bloquant**

- ~~« L'hybride gagne partout » présenté comme un résultat~~ : il contient les deux chaudières aux mêmes coûts, sans
  surcoût de raccordement, et ne peut pas perdre (36,7 = 36,7 sous TYNDP 2024 2030). **Dit** maintenant (README, carte,
  notebook) avec son avance sur le gaz seul : 0 à 141 k€/an, 9 à 113 €/kW/an de chaudière électrique (30 à 40 en
  2030), le seuil que la part puissance du tarif et le raccordement devraient dépasser. Reste la question de fond
  ci-dessous.
- ~~**Les verdicts électrique contre gaz tiennent dans la marge des coûts omis.**~~ **Fait (18/11)** : variante
  « réseau et taxes » dans `grid.py` (4 résolutions, séries centrales, 2030 et 2040, deux options du TURPE) :
  TURPE 7 HTA à pointe fixe (part énergie par plage, part puissance sur la chaudière électrique ; CRE 2025-78, plages
  relues dans la grille Enedis du 01/08/2026), réseau et taxes du gaz, taxes de l'électricité (Eurostat relu dans
  l'API le 18/11). **Correction du chiffre** : 22,5 €/MWh est la tranche IC (0,5-2 GWh) et ce sont des taxes seules,
  réseau exclu ; la chaudière (7,4 GWh/an) est en tranche ID : 13,8 €/MWh de taxes, contre 11,5 (PCS) sur le gaz.
  Résultat : +34,6 €/MWh de vapeur au tout électrique, +25,0 au gaz, quelle que soit la série (9,5 contre
  l'électricité, surtout le réseau) ; le « jeu égal » de 2030 au CO₂ du scénario devient +11 et +10 % pour l'électrique
  (déduit exactement : le gaz seul est linéaire dans le CO₂) ; en 2040, 6 des 13 victoires tiennent, la série centrale
  POMMES bascule (81,1 contre 77,4) ; au CO₂ du scénario 2040, l'électrique gagne encore de 24 et 38 % ; avance de
  l'hybride sur le gaz 0-18 k€/an en 2030 (0-50), jusqu'à 92 en 2040 (141). Texte d'origine : Accises et tarifs de réseau : ≈ 22,5
  €/MWh hors TVA sur l'électricité contre ≈ 11,5 sur le gaz pour un client de cette taille (Eurostat 2025, fait du
  Cerveau), un écart de ≈ 10 €/MWh qui dépasse le « jeu égal » de 2030 (−0,9 et −1,7 %), l'avance de l'électrique sous
  POMMES en 2040 (5,8 €/MWh) et une partie des « 13 sur 28 » ; 1,25 MW se raccorde en HTA alors que la fiche DEA 5.1a
  est en basse tension. **Écrit dans les limites** ; à faire : une variante « réseau et taxes » dans `grid.py`
  (2 résolutions).

**À corriger**

- ~~ETS2 « vise 45 € »~~ : c'est un seuil de déclenchement (20 millions de quotas libérés au-delà de 45 € de 2020 deux
  mois de suite), ni cible ni plafond : **corrigé** (README, notebook). ~~Reste : euros, 2027~~ **fait (18/11)** :
  ligne `annee_euros` (chaque coût dans les euros de sa source ; le seuil vaut ≈ 55 € de 2025) ; l'ETS2 démarre le
  1er janvier 2028 (report adopté par le Conseil le 5 mars 2026), corrigé partout.
- ~~Textes périmés~~ : 1,3 → 1,25 MW ; 306 sites / 17 résolutions → 346 / 19 ; « CO₂ du scénario » → ETS2 dans les
  légendes ; 40-55 % → 38-56 % ; années du contexte gaz : **corrigés**. ~~Reste : 12 des 28 séries, « (PCI) », brouillon~~
  **faits (18/11)** : 12 des 28 séries de 2040 sont le jeu POMMES à 12 prix du gaz (11 contextes et le gaz du TYNDP),
  dit dans le README, le notebook et la page ; « (PCI) » sur les lignes de gaz ; brouillon dit dans le notebook.
- ~~Constantes sans ligne ; valeurs recopiées ; statuts~~ **faits (18/11)** : durée de décharge de 4 h (`sto_heures`,
  `energy_to_power_ratio` de pommes ; coûts centraux inchangés) et pertes (`sto_pertes`) en lignes ; rendements,
  coûts, 0,202 et 0,08 lus depuis `hypotheses.yaml` dans le notebook, la page (CO₂ de l'ETS2, coûts du stockage) et
  les figures ; GIEC en « vérifié » ; SINTEF dit « stockage seul, borne basse » ; remarque PCS/TTF sur les contextes
  gXX. Texte d'origine : `invest_cost_power = 0`, `factor_keep = 0`, `dissipation = 0` du stockage (puissance libre et
  gratuite : 5 MWh chargés par 2,08 MW, contre 0,5 MW pour 2 MWh chez PEPS5) ; rendements, coûts, 0,202 et 0,08 recopiés
  dans le notebook, la page et les figures. Statuts : GIEC → vérifié ; DEA → vérifié ; le « stockage seul » de SINTEF
  n'est pas comparable au système PEPS5 ; le gaz des contextes gXX est lu en PCI (si c'est un prix de type TTF, PCS, le
  gaz est sous-estimé de ≈ 10 %).

**Suggestion**

- ~~Limites ; carte ; annexe I~~ **faits (18/11)** (README, notebook section 9, page, carte ; annexe I dans
  `co2_hors_seqe`). Chiffres refaits : heures ≥ 1 000 €/MWh = 12 à 14 % du coût du tout électrique (6,5 à 12 % à
  3 000 €/MWh), écrêtage à 300 : au plus 9,2 €/MWh. Texte d'origine : biomasse et biométhane ; une année type pour un actif de 25 ans ; demande sans week-end ni saison ;
  14 à 15 % de la facture du tout électrique viennent d'heures à 3 000 €/MWh (TYNDP 2024 2040, fos) — avec les prix
  écrêtés à 300 €/MWh l'électrique perd au plus 9,3 €/MWh et aucun verdict central ne bascule : le dire. Carte :
  « de quatre des jeux publiés », « ni taxes ». Annexe I du SEQE : les unités de moins de 3 MW n'entrent pas dans le
  calcul du seuil.

## Cas D — électrolyseur

Vérifié : la règle de l'art. 6 est fidèlement codée (≤ 20 €/MWh, < 0,36 × quota, mensuel jusqu'en 2029, horaire
ensuite) ; coût du reformeur (2,14 / 2,46 / 4,41 / 2,34 €/kg) et CRF (8 %, 20 ans) recalculés ; verdict 2030 tenu
sous les quatre jeux ; 4 sites de 2040 rejoués en 0.11 à l'identique. Le relecteur juge le cas en **révision
majeure** (points 1, 2 et 5).

**Bloquant**

- ~~**Le PPA peut être écrêté, et le plafond de 2 × « fuit ».**~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : `must_run=1.0`, plafond 1,5 / 2 / 3 × ; PV et éolien n'ont pas `must_run` (`model.py:171-173`,
  vérifié) : pommes traite la disponibilité comme une borne supérieure, et le plafond porte sur l'énergie injectée.
  L'énergie disponible du PPA vaut 2,03 à 2,37 fois la consommation de l'électrolyseur en horaire 2030 (2,73 pour fos
  2040) : le modèle écrête, d'abord aux heures à 0 €/MWh (499 h pour fos 2030), et le jeu qui fuit le plus donne le
  surcoût horaire le plus bas (0,16 €/kg). Contredit l'hypothèse « le site achète toute la production ». Correction :
  `must_run = 1` sur `pv` et `eolien`, relancer les 12 lots à règle, ajouter une sensibilité du plafond (1,5 × et 3 ×,
  2 à 4 résolutions ; 22 sur 30 aujourd'hui).
- ~~**La valeur du stockage vient en partie des heures de défaillance à 3 000 €/MWh**, dites nulle part sur la page.~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : variante à prix écrêtés, section 3 de la page ;
  Prix plafonnés à 300 €/MWh : fos 2030, aucun stockage construit, la cavité tombe de 0,25 à 0 €/kg ; TYNDP 2024
  2040, la cavité tombe de 1,44 à 0,84 €/kg et les réservoirs de 0,75 à 0,15. Touche « 0,1 à 0,25 », « 0,9 à 1,8 »
  et « le mensuel bat le réseau pour fos (4,70 contre 4,91) ». Écrire la limite, montrer une variante à prix plafonnés.
- ~~**2040 : l'électrolyseur « le moins cher » est au réseau, son hydrogène n'est pas RFNBO**~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) ; les 4 résolutions 2040 à
  règle ne sont montrées nulle part (sous TYNDP 2026, l'horaire avec réservoirs coûte 4,05 €/kg, sous les 4,41 du
  reformeur). Ajouter `rfnbo_horaire_cavite` aux lots 2040 et le dire.

**À corriger**

- ~~**42 %** : codé en dur, statut « mémoire »~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : 42 % / 60 % lus, art. 22 bis relu, « vérifié » ; RED III art. 22 bis fixe 42 % en 2030 et **60 % en 2035**, objectif
  de l'État membre, hors hydrogène des raffineries pour carburants classiques (le périmètre cite les raffineries) ;
  les lots 2040 tournent à 42 %. Texte proposé pour la page : « 42 % de l'hydrogène consommé par le site compté RFNBO
  (objectif national 2030 de RED III, art. 22 bis, appliqué ici au site ; 60 % en 2035) ».
- ~~La page ne cite que l'art. 6~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : ajouter l'art. 4(2) (zone présumée sous 18 gCO₂e/MJ, pas d'additionnalité), le
  plafond du PPA, et le statut « mémoire » du coût fixe du reformeur gardé avec sa remarque (pommes-tyndp : 144
  k€/MW/an) : l'écart reformeur–cavité pour fos 2040 n'est que de 0,07 €/kg, quand 40 → 144 k€/MW/an vaut 0,40 €/kg.
  Un bloc « Limites » repris du README.
- ~~Le surcoût horaire **avec cavité** est mesuré contre le mensuel avec réservoirs~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) (« −0,09 à +0,05 », « halves ») : le
  bon écart (horaire avec cavité − électrolyseur avec cavité) vaut +0,05 à +0,15 €/kg ; la cavité réduit le surcoût de
  36 à 66 %.
- ~~Arrondis~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : TYNDP 2026 horaire − mensuel = 0,238 → « 0,24 » (README dit 0,23 ; la table du notebook 0,24) ; « 3 à
  6,5 % » → « 3,5 à 6,6 % » (la page affiche 7 %) ; cavité 2030 « 0,08 à 0,25 » ; « 14 solves » → 22 ; « 200 to
  280 MWe » → 195 à 280 ; « PV worth more than they cost » faux pour le PV (33,7 / 28,8 / 31,5 €/MWh sous son coût
  complet de 33,9) ; « les réservoirs ne servent presque pas » vrai en 2030, faux en 2040.
- ~~Tailles de PPA arbitraires sous la règle mensuelle~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) (frais ε de 10 €/MW/an) (coût net nul : 1 715 MW de PV sous TYNDP 2024 contre 0 sous
  TYNDP 2026, sommets du simplexe affichés sur la page) : un coût ε par MW, ou une note.
- ~~La fourchette « 0,16-0,30 » mêle~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : des séries à météo cohérente (0,24-0,30) et deux à météo différente (TYNDP 2024 et
  fos, 0,16-0,23) : le dire.
- ~~Carte, unité de `seuil_quota`, colonne « ktCO₂/an », temps~~ — **fait le 17/11** (reprise de D, grille `2d297e3`) : « Reprend le cas Fos-sur-Mer du dépôt » → « du premier cas Fos-sur-Mer, retiré du dépôt » ; « dans l'année
  météo des prix » faux pour TYNDP 2024 et fos. Unité de `seuil_quota` : tCO₂/MWh ; colonne « ktCO₂/an » : émissions
  directes seulement. Temps contradictoires (30 min / 4 cœurs, 40 min / 6, « 117 min » de CPU dans le notebook).

**Suggestion**

- Prix du CO₂ qui fait basculer le reformeur derrière la cavité (se calcule à la main) ; configuration hybride avec
  cavité ; `elec_min` à 0,2 (valeur du TYNDP) ; limites : allocation gratuite et MACF en 2030, seuil de 70 % de
  réduction (règlement 2023/1185), remplacement des stacks, garanties d'origine du surplus ; retirer `gaz_fos_cher_*`
  (inutilisé) ; lire dans les hypothèses les nombres écrits en dur sur la page (8 %, 20 €/MWh, 0,36).

## Cas F — interconnexion

Vérifié : 12 chiffres du README, de la page et du notebook (164 / 181 / 186, 626 / 1 033, 75 / 166, 0,94 / 0,68,
52,0 → 45,0, −521 / 402, 914 → 618 / 1 740, 461, tableau de calage) ; annualisation 85,3 k€/MW/an et 188 M€/an ;
rente réalisée = C × Σ|Δp| (914 M€). Le relecteur juge le cas en **révision majeure** (points 1 à 3).

**Bloquant**

- ~~Le résultat central est généralisé à tort~~ (« le prix exogène surestime le gain », « à 10 % près »,
  « coïncident ») : aux prix publiés du TYNDP, FR-DE +1 GW donne 132 contre 156 (−15 %) et FR-ES 186 contre 164
  (+13 %) ; la majoration n'est démontrée qu'à prix de départ égaux (`france_miroir`). **Reformulé** (README, titre
  de figure, chapo : « à 15 % près », « au prix du voisin inchangé », « sont proches »). Le notebook (« within about
  ten per cent ») : **repris** (« within about 15 per cent », reprise du 17/11).
- ~~Figure des rentes tronquée~~ (`set_xlim(left=0)` sur le premier axe figeait la limite partagée à 457 : les
  points FR-DE 2040 à 792, 632 et 470 k€/MW/an disparaissaient) : **corrigé**, figure régénérée.
- ~~**Le verdict « la ligne paie » n'est pas testé.**~~ **Fait (reprise du 17/11)** : taux 4 % (ENTSO-E, 4th CBA
  Guideline, p. 26), durée 40 ans (25 ans d'évaluation, durée réelle « rather towards 40 years », note 18), exploitation
  1 % (fourchette 0,7-2,2 %, TYNDP 2024 IG § 7.2) sourcés ; curseurs taux 3-8 % et durée 25-50 ans sur la page
  (coût, séries qui paient, verdicts) ; gaz et CO₂ dans `hypotheses.yaml` et lus ; `combustibles.py` (+1 et +6 GW
  FR-ES au gaz 15, 30,3, 65 sur WS037, 18 résolutions) : le gain va de 0,84 à 1,21 fois celui du gaz du TYNDP, le
  rapport multi-nœuds / France seule reste 0,61-0,63 à +6 GW ; « une seule année comparée à une annuité » dit partout.
  Constat initial : 4 % est un « ordre de grandeur », 40 ans et 1 % d'exploitation
  ont `source: "-"`. À 25 ans : 104 k€/MW/an, 17 séries FR-DE 2035 sur 30 paient la ligne au lieu de 24, et les trois
  derniers GW FR-DE (90) passent sous leur coût ; à 7 % sur 40 ans : 120 k€, 9 séries sur 30. Et le multi-nœuds ne
  tourne que sous un jeu de combustibles (gaz 30,3 €/MWh, CO₂ 197,5 €/t, absents de `hypotheses.yaml`) alors que la
  règle veut chaque verdict sous plusieurs jeux (`E.modele` accepte `prix_gaz` et `prix_co2`). À faire : sensibilité à
  l'annualisation sur la page ; +1 et +6 GW FR-ES au gaz 15 et 65 sur un WS (≈ 4 × 40 s) ; dire qu'on compare un
  bénéfice de la seule année 2035 à une annuité sur 40 ans.

**À corriger**

- ~~**Rente et gain confondus**~~ **fait** (gain = Δrente + consommateurs + producteurs, section 3 de la page, figure
  `partage`, notebook, carte reformulée ; FR-ES +6 GW : consommateurs +3 873, producteurs −3 093 M€/an) : la carte promet de dire « qui empoche la rente », le cas ne donne qu'un total. La
  rente est un transfert : à +6 GW FR-ES, ΔW = +626, Δrente = −296, donc +922 M€/an vont aux consommateurs et aux
  producteurs. Reformuler la carte.
- ~~Le coût de câble sous-marin appliqué à FR-DE n'est pas sur la page~~ **fait** (phrase sous les curseurs, remarques
  des hypothèses affichées, retrait conditionné à FR-ES) : (`H.table()` n'affiche pas `remarque`) ; la page
  imprime « Retirer 2,2 GW… test sans le projet » aussi pour FR-DE, où ce projet n'existe pas (conditionner à
  `S.x === "ES"`).
- ~~Calage jugé trop favorablement~~ **fait** (calage sur les trois WS de chaque année, bilan d'énergie, texte franc
  sur la page et dans le README : FR-DE 2035 +32 % pondéré, ≈ 5 TWh d'export de trop, thermique DE 19,7 contre 40,8 et
  ES 1,7 contre 11,7 TWh, 2040 non reproduit) — constat : « correctement 2035 » : FR-DE, rente 175 contre 117 (+50 % sur WS037, +32 %
  pondéré), flux France → Allemagne 5,5 contre 0,8 TWh ; la page ne dit rien de 2040 (0,46 en DE) ; le calage porte sur
  un WS alors que la grille en utilise trois ; ajouter un bilan d'énergie (thermique DE 15,3 TWh contre 39,8 au TYNDP,
  ES 1,0 contre 10,0).
- ~~Hypothèses absentes ou non lues~~ **fait** (capacités FR-ES et FR-DE, gaz, CO₂, rendements, `hurdle` lus ; nucléaire
  15,63 et capacités « lu dans data/europe », contrôlés par test ; seuils 10 à 80 et tranche à 3 000 en ES et CH ;
  euros courants de 2023 ; « coût annuel (annuité et exploitation) » ; retrait lu dans `gascogne_mw`) : « seuils 10 à 100 » faux (l'Espagne a une tranche à 3 000
  €/MWh) ; année des euros des 3,1 Md€ ; « annuité 188 » inclut l'exploitation ; −2,2 écrit en dur (page, notebook).
- ~~« 166 séries par frontière »~~ → 83 (166 en tout) : **corrigé** ; « 83, 115, 190 » du README (moyenne ppe_ et
  tyndp_) diffère de la page (94, 123, 196, tyndp_ seul) — **aligné** (93, 123, 196, `tyndp_` seul, README et notebook) ; ~~formule attribuée à l'ACB de l'ENTSO-E~~ : **reformulée**
  (premier ordre, sans pertes ; avec 2-3 % de pertes HVDC la rente baisse de 4 à 7 % : « N séries paient la ligne »
  est une borne haute).
- ~~Notebook : « Germany meshed with ten countries »~~ **retiré** (profondeur par le parc allemand, liens imposés dits) : (liens vers NL, PL, AT… imposés ;
  la profondeur allemande vient de son parc : 26 GW d'électrolyseurs, 40 GW de batteries) ; ~~« (décision de S6) »~~
  retiré du README.

**Suggestion**

- Faits (reprise du 17/11) : flux non uniques dits, ce qui n'est pas compté listé (page, README), mémoire vive (≈ 12 Go
  à trois WS, ≈ 5 Go à un). Restent en piste : décomposer le gain de la France seule par poste, comparer les ratios du
  modèle à trois zones.
- Décomposer le gain (France seule, WS037, +1 GW FR-ES : 143 M€, dont 126 échanges, 15 nucléaire, 2 thermique) ;
  comparer les ratios du modèle à trois zones plutôt que les gains (prix de départ différents) ; dire que les flux ne
  sont pas uniques (FR→ES −1,23 TWh dans le miroir contre +0,84 dans le multi-nœuds à prix identiques) ; lister ce
  qui n'est pas compté (sécurité d'approvisionnement : défaillance jamais atteinte, prix français maximal 350 ;
  réserves ; renforcements internes) ; indiquer la mémoire vive pour 9,6 M de variables.

## Cas C — thermosensibilité

Vérifié : la régression, les empreintes de `model.py`, `grid.py`, `hypotheses.yaml`, les chiffres du README dans
`results.json` (26 / 30, 2,9 à 13,1 Md€, 64 à 168 €/MWh, corrélations −0,84, −0,79, 0,80) ; annualisation de la TAC
(54,7 k€/MW/an) ; le surcoût d'exploitation exclut bien le délestage (pas de double compte avec la TAC). Le relecteur
juge le cas en **révision majeure** (points 1, 2 et 4).

**Bloquant**

- ~~**La puissance manquante n'est pas unique, et elle penche vers le haut.**~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : `systeme_fr.peak_hook` (z ≥ délestage, ε = 0,01 €/MW) retenu après mesure contre une TAC à investir ; WS042 / WS060 résolus quatre fois : 55,0 / 53,5 GW à chaque fois, coût identique à 1e-3 M€ ; test « puissance manquante unique » ; `grid.cout_pointe` paie Δ(délestage
  horaire maximal) × 54,7 M€/GW/an ; or le programme ne pénalise que l'énergie délestée, et lacs (9,8 GW, budget
  hebdomadaire) et STEP (4,2 GW) déplacent le délestage d'une heure à l'autre à coût égal. Vérifié par le relecteur
  en 0.11 (un hiver résolu seul, puis départagé par ε = 0,01 €/MW) : coût et énergie délestée identiques à 1e-3 M€,
  délestage maximal de 62,6 à ≥ 75,6 GW pour WS060, 66,0 à ≥ 79,0 pour WS042, 44,2 à 47,3 pour WS037. L'écart dépasse
  13 GW, pas les 3,2 GW notés par la montée 0.11 : le « ± 2,6 % » est sous-estimé ; dans les hivers froids, jusqu'à
  −0,7 Md€ (−6 %) sur le coût et −13 GW (−19 %) sur la puissance manquante (« 73 GW » → ≈ 63, « 168 €/MWh » → ≈ 158).
  Les Md€/an tiennent, les GW non. Correction : poser z_y ≥ délestage(h, y) et ajouter ε·Σz à l'objectif (≈ 5 s de
  plus par hiver ; le min-max est unique, c'est la capacité ferme nécessaire), ou une TAC à investir dans le modèle.
- ~~**Le « coût de la pointe » est surtout un coût d'énergie, sans contrepartie.**~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : « surcoût pour le système électrique », énergie (76 %) et puissance séparées, combustible évité (12,0 Md€/an) en regard ; plus de comparaison au prix moyen ; À 100 %, l'exploitation pèse 51 à
  100 % du coût (médiane 67 %, 64 à 92 €/MWh de PAC), la puissance 0 à 40 % : « c'est la puissance qui manque, plus
  que l'énergie, qui coûte » est faux sur les niveaux (vrai, en partie, sur la variance entre hivers : exploitation
  43 %, puissance 39 %, gaz 19 %). Manquent le combustible évité (≈ 170 TWh à ≈ 71 €/MWh au gaz et au CO₂ du TYNDP,
  ≈ 12 Md€/an) et l'investissement des PAC ; le notebook compare ce coût au prix moyen de 50 €/MWh, mauvais repère.
  Correction : renommer en « surcoût pour le système électrique », afficher énergie et puissance séparément (README,
  carte, page), donner le combustible évité comme repère.

**À corriger**

- ~~**Le COP est compté deux fois.**~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : chaleur au profil des degrés-heures seuls (52,1 et 49,2 GW) ; Le profil de chaleur garde les pentes électriques sous 5 et 0 °C de la régression
  (`model.py:68-69,154`), puis divise encore par COP(t) ; ces pentes font 18 à 23 % de la pointe : en degrés-heures
  seuls, la pointe des PAC tombe de 63,1 à 52,1 GW (WS042) et de 60,5 à 49,2 GW (WS060). Demande de relancer la grille.
- ~~**La régression extrapole**~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : validation croisée (R² 0,960 à 0,973 avec notre définition, 1 − MSE / variance sur l'année laissée de côté) et −4,1 °C sur la page et dans le README ; les années de calage ne descendent jamais sous −4,1 °C (température lissée), WS042 et
  WS060 vont à −8,1 et −7,5 °C. Afficher la validation croisée (R² 0,936 à 0,957, un WS laissé de côté).
- ~~Grille sur un arbre modifié, en 0.9.0~~ — **fait le 17/11** (reprise de C, grille `36fbddf`), versions dans `meta` et au pied de page ; (5,0 M de variables contre 3,5 M annoncées) ; le notebook affiche 72,4 GW en
  direct et 75,6 GW depuis `results.json` (voir Transversal).
- ~~Hypothèses non lues~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : `echanges_pente`, `valeur_h2`, `parts`, seuils lus ; `mois_hiver` (choix dit), `tac_variable`, combustible évité ajoutés ; rendements STEP / batterie de `systeme_fr` restent en dur (brique commune) ; `echanges_pente`, `valeur_h2` (constantes de `systeme_fr`), `parts` (`grid.py`) ; en dur : les
  seuils 5 et 0 °C, l'« hiver » (janvier-février + décembre de la même année simulée : deux hivers différents), les
  rendements STEP 0,75 et batterie 0,9 ; ligne à ajouter : `tac_variable` 170 €/MWh = (30,3 + 0,205 × 197,5) / 0,42 +
  1,6.
- — **fait le 17/11** (reprise de C, grille `36fbddf`) : `ve_c` 51,5 TWh nets, 30 hivers sur 30, 55,7 / 54,4 TWh, « le plus froid » = WS060 (moyenne d'hiver), WS042 = l'heure la plus froide. Chiffres : ~~157~~ → **158** TWh de chaleur (157,7 : la session avait corrigé dans le mauvais sens, rétabli) ;
  ~~120~~ → **180** années de dispatch (**corrigés**) ; à vérifier puis corriger : `ve_c` 53 → « 51,5 TWh nets »,
  « 29 hivers sur 30 » → 30 (France isolée), « ≈ 54 TWh » → « 56 en moyenne, 54,5 en médiane », « le plus froid »
  désigne WS042 dans le README et WS060 sur la page et la figure.
- ~~L'erreur de 2025 est surévaluée~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) : la moyenne des 30 années donne 55,9 TWh, soit les 56 TWh du code de 2025 (les deux
  oublis se compensent) ; ce qui manquait, c'est la dispersion et la pointe. Carte : « 26 hivers sur 30 » est la borne
  optimiste (France isolée : 30 sur 30).
- ~~Limites absentes~~ — **fait le 17/11** (reprise de C, grille `36fbddf`) (page, README, notebook) : 2023, année douce « à climat réel », sert d'année moyenne ; ni rénovation ni appoint résistif ;
  nucléaire à son enveloppe maximale ; prime des échanges hors du coût (+54 M€ pour WS060) ; PAC hybrides du TYNDP
  (≈ 2 TWh) retirées de la demande ; le rendement 0,93 appliqué au parc existant est un choix du cas.

**Suggestion**

- ~~Sensibilités : COP à −10 °C de 1,8 à 2,0 ; rendement de chaudière 0,85 ; tertiaire à 64 TWh ; TAC à ± 30 %.~~ — **fait le 17/11** (grille `ed854ca`, 27 résolutions) : surcoût médian 5,2 à 6,4 Md€/an (cas : 5,9), COP 1,9 la plus forte (pire hiver 12,2).

## Ce que la session n'a pas pu vérifier

- Les sources primaires derrière les hypothèses « vérifié » (fiches DEA, PEPS5, SDES/Ceren, classeurs TYNDP, page
  INELFE, rapport NREL, RTE p. 204) : pas d'accès au web depuis la session ; le Cerveau n'en a pas de fiche.
- Le texte officiel de l'art. 22 bis de RED III (EUR-Lex refuse l'outil) ; le report éventuel de l'ETS2 à 2028.
- Colab (tâche a4f9283a) ; le rendu des pages sur un vrai téléphone ; la publication de Jodry et al. 2026.
- La grille complète de D et la calibration de A n'ont pas été relancées (23 min et 1 h) : seules les grilles rapides
  l'ont été depuis le clone.

## Ordre de reprise proposé

1. Les trois cas en révision majeure : **D** (`must_run` du PPA, variante à prix plafonnés, 2040 RFNBO), **C** (min-max
   du délestage ou TAC dans le modèle, COP compté deux fois, « surcoût » séparé énergie / puissance), **F** (sensibilité
   à l'annualisation et au gaz, rente ≠ gain). Une session par cas, grilles relancées sur un arbre propre.
2. **A** (n-ième GW sans les heures au plafond) et **B** (recharge « naturelle » cohérente avec la flotte, coût =
   objectif complet) : une session pour les deux.
3. **0** (section « Pourquoi ») et **E** (variante réseau et taxes) : une demi-journée.
4. Transversal : versions dans `meta` et dans les pieds de page, hypothèses lues ou étiquetées « lu dans `data/` ».

# 05 — La flexibilité d'un data center : quoi, combien, à quel coût, quelles preuves

Recherche du 22/11/2026. Convention : **[lu]** = chiffre lu sur la page ou dans le PDF cité ; **[cité]** = repris d'une source secondaire qui cite la source primaire, que je n'ai pas pu ouvrir ; **[mémoire]** = non vérifié. Le PDF du rapport de Duke est derrière un filtre anti-robots (Anubis) : je l'ai lu par l'intermédiaire du témoignage de Norris au Congrès, de ses diapositives d'août 2025 et de la fiche de méthode du LBNL.

## 1. La référence centrale : Duke, « Rethinking Load Growth » (février 2025)

**Référence.** Norris T. H., Profeta T., Patiño-Echeverri D., Cowie-Haskell A., *Rethinking Load Growth*, Nicholas Institute (Duke), rapport NI R 25-01, 5/2/2025.

**Thèse.** Le réseau est dimensionné pour quelques heures de pointe. Une charge nouvelle qui accepte d'être limitée pendant ces heures tient dans les capacités existantes. Les auteurs appellent ce volume la « marge rendue disponible par l'effacement » (*curtailment-enabled headroom*).

**Chiffres** (22 zones d'équilibrage, environ 95 % de la pointe américaine) : **76 GW** si la charge nouvelle accepte d'être limitée sur 0,25 % de son énergie annuelle maximale, soit environ 10 % de la pointe nationale ; **98 GW à 0,5 %**, **126 GW à 1 %** (témoignage Norris, 5/3/2025 [lu]) ; 215 GW à 5 % (diapositives Norris, 8/2025 [lu]). Un épisode dure en moyenne **environ 2 h** [lu] : 1,7, 2,1 et 2,5 h selon le seuil (POWER, 19/2/2025 [cité]). Pendant près de 90 % des heures limitées, au moins la moitié de la charge nouvelle reste alimentée [lu]. Cela représente environ 85, 177 et 366 h/an touchées (chiffres [cité], non relus dans le PDF). Les plus grandes marges à 0,5 % sont celles de PJM (18 GW), MISO (15), ERCOT et SPP (10 chacun) [lu]. Le facteur de charge moyen des systèmes n'est que de 53 % [lu].

**Méthode.** On ajoute une charge constante à la charge horaire EIA-930 de 2016 à 2024. On cherche la plus grande valeur qui reste sous la pointe saisonnière historique, la charge nouvelle étant limitée aux heures de dépassement. Le transport, les rampes et les réserves ne sont pas modélisés, et le profil de la charge existante est supposé inchangé (fiche LBNL, 12/2025 [lu]).

**Critique à présenter avec.** Johnson, Blanford et Bistline (EPRI, arXiv:2611.00462, 11/2026 [lu]) refont le calcul avec un modèle horaire optimisé sur 16 régions. Les volumes annuels sont proches, mais **la profondeur change tout** : avec 25 GW ajoutés, 7 régions sur 16 exigent plus de 90 % d'effacement pendant au moins une heure ; avec 50 GW, 14 sur 16. Aucun épisode ne dépasse 8 h. Il faut donc pouvoir se déconnecter ou se secourir entièrement. De son côté, l'AIE (4/2025 [lu]) trouve des épisodes de 3 à 5 h et 70 GW intégrables aux États-Unis pour 1 % des heures, ce qui ne représente que 0,3 % de l'énergie.

## 2. Leviers et ordres de grandeur

**(a) Décaler dans le temps.** Chaque jour, Google plafonne pour le lendemain la capacité horaire offerte aux tâches flexibles, qui doivent finir dans les **24 h** : compactage, apprentissage, vidéo. La recherche, Maps et les machines virtuelles des clients sont exclues. Résultat : jusqu'à **−8 % de puissance d'une grappe pendant 6 h**, mais seulement **1 à 2 %** en moyenne par campus en essai randomisé (Radovanović et al., 2021 [lu]). Ember suppose flexibles 35 % de l'entraînement et 5 % de l'inférence. Avec 48 % d'utilisation, **3 % de la capacité** serait décalable en 2030 (Ember, 29/10/2026 [lu]).

**(b) Déplacer dans l'espace.** Depuis 2021, Google déplace entre sites le traitement multimédia (blog Koningstein, 18/5/2021 [lu]). Un site DCFlex (Ashburn–Chicago) teste ce déplacement en cas de congestion (EPRI, 2/2/2026 [lu]).

**(c) Brider la puissance.** À Phoenix, 256 GPU A100 ont baissé leur puissance de **25 % pendant 3 h**, avec des rampes de 15 min, lors des pointes du 1/5 et du 3/5/2025. Les leviers sont le bridage DVFS, la pause et la réallocation de tâches, selon quatre classes de tolérance (0 à 50 % de débit perdu) (Colangelo et al., *Nature Energy* 2026 [préprint lu]). À Londres, une grappe de **130 kW** a baissé sa puissance **jusqu'à 40 %** (The Register, 4/3/2026 [cité]). Ces deux essais portent sur une centaine de kW.

**(d) Froid.** Le refroidissement fait 10 à 30 % de la charge. À Lille, un stockage de glace de 50 m³ équivaut à 700 kW de froid pendant 30 min (AIE [lu]).

**(e) Batteries.** Google a installé 2,75 MW/5,5 MWh en Belgique ; à Dublin, Microsoft utilise les onduleurs pour régler la fréquence (AIE [lu]). La batterie n'a pas besoin de couvrir toute la puissance du site.

**(f) Groupes de secours.** L'AIE juge leur apport « limité » : ils ne sont pas faits pour fonctionner comme des centrales et sont soumis aux règles sur le bruit et l'air. Aux États-Unis, ils ont droit à **50 h/an** hors urgence pour un programme d'effacement, comprises dans les 100 h d'essais (EPA, 1/5/2025 [lu]).

## 3. Programmes et contrats

- **Google** (4/8/2025) : premiers effacements de charges d'apprentissage automatique, avec Indiana Michigan Power (Fort Wayne) et la TVA. Ils suivent trois épisodes avec OPPD en 2024 et des programmes en Belgique (Elia) et à Taïwan. Aucun MW n'est publié (blog Terrell [lu]).
- **EPRI DCFlex** : 14 ou 15 membres en octobre 2024, près de 40 en mars 2025, dont RTE (Latitude Media [lu]). Neuf sites de démonstration en février 2026, dont un en France (EPRI [lu]).
- **Irlande** (CRU/2025236, 12/12/2025 [lu]) : au-delà de 10 MVA, un data center doit apporter une production ou un stockage pilotable égal à **100 % de sa puissance de raccordement** (après déclassement) et qui participe au marché. Il est alors dispensé de l'effacement obligatoire.
- **Pays-Bas** : depuis le 1/4/2025, TenneT propose un droit de transport garanti au moins **85 % des heures**, contre un tarif réduit (ACM, 16/7/2024 [lu]).
- **Texas, loi SB6** : elle vise les charges d'au moins 75 MW. Celles raccordées après 2025 doivent pouvoir être déconnectées à distance. L'ERCOT achète des effacements avec un préavis de 24 h et peut ordonner le démarrage des groupes de secours (analyse du projet de loi [lu]).

## 4. Limites

- **Coût d'opportunité.** Une infrastructure de serveurs accélérés coûte jusqu'à **30 000 $/kW** et tourne à environ 90 % ; surdimensionner pour décaler coûte environ **700 $/MWh décalé** (AIE, encadré 2.9 [lu]).
- **Contrats et colocation.** Les SLA et les capacités déjà vendues pèsent ; en colocation, l'exploitant ne contrôle pas les charges de ses clients (AIE [lu]).
- **Entraînement ou inférence.** L'entraînement est flexible ; l'inférence interactive et le cloud sont rigides (AIE, Ember [lu]). Google insiste sur la fiabilité de la recherche, de Maps et du cloud santé [lu].
- **Profondeur et échelle.** Le système exige parfois 90 à 100 % de baisse (Johnson 2026), alors que les preuves publiées portent sur 0,1 à 0,2 MW.

## 5. Valeur économique

- **Se raccorder plus vite** : c'est la valeur principale, avec plus de 7 ans d'attente chez Dominion (Norris [lu]). Les recettes de la flexibilité restent « modestes » face aux coûts d'exploitation (AIE [lu]).
- **Capacité dans PJM** : 329,17, puis 333,44, puis 325 $/MW-jour (2026/27 à 2028/29, au plafond), soit environ **120 000 $/MW-an** (PJM [lu]).
- **Capacité en France** : **4 401 €/MW** pour l'année 2026, contre 27 094 €/MW pour 2024 (CRE, rapport de surveillance 2025, p.110 ; fait vérifié du coffre).
- **Prix de pointe** : au Texas, plus de 50 h/an au-dessus de 700 $/MWh la plupart des années. Une batterie qui fait 300 cycles par an descend sous 100 $/MWh (AIE [lu]).
- **Système** : chez NV Energy, 1 à 2 GW de flexibilité valent 300 à 400 M$ en valeur actuelle nette sur 2025-2050 (GridLab–Telos, 2025, résumé par le LBNL [cité]).

## Tableau des leviers

| Levier | Part de la charge | Durée | Coût / perte de valeur | Maturité | Source |
|---|---|---|---|---|---|
| Décalage temporel des tâches | 1-2 % en moyenne par campus ; jusqu'à −8 % par grappe ; 3 % de la capacité en 2030 | ≤ 24 h | Quasi nul si de la capacité est libre ; ~700 $/MWh s'il faut surdimensionner | En exploitation chez Google depuis 2020-21 | Radovanović 2021 ; Ember 2026 ; AIE 2025 |
| Déplacement entre sites | Non chiffré publiquement | Veille pour le lendemain | Latence (+10 % sur la visioconférence en Europe, Kelly 2016 cité par l'AIE) | En exploitation (multimédia), démonstration DCFlex | Google 2021 ; AIE ; EPRI 2026 |
| Bridage GPU | 25-40 % de la grappe | 3 h à Phoenix ; jusqu'à 10 h annoncé à Londres | Débit perdu selon la classe (0-50 %) | Démonstrations de 0,1-0,2 MW | Colangelo 2026 ; The Register 2026 |
| Froid (stockage) | 10-30 % de la charge totale (le poste froid) | ~30 min à quelques heures | Investissement dans le stockage | Commercial, rare | AIE 2025 |
| Batteries (onduleurs, dédiées) | Ex. 2,75 MW/5,5 MWh (Google, Belgique) | 2 h | Moins de 100 $/MWh si 300 cycles/an ; ~700 $/MWh si ~50 h/an | Commercial | AIE 2025 |
| Groupes de secours | Jusqu'à 100 % | Limité par le carburant et les permis (≤ 50 h/an hors urgence aux États-Unis) | Carburant, émissions, permis | Installés partout, rarement utilisés pour le réseau | AIE 2025 ; EPA 2025 |

## Sources

1. Norris T. H. et al., *Rethinking Load Growth…*, Duke Nicholas Institute, NI R 25-01, 2025 — https://nicholasinstitute.duke.edu/sites/default/files/publications/rethinking-load-growth.pdf — **PDF bloqué (Anubis), non lu directement**.
2. Norris T. H., témoignage devant la Chambre des représentants, 5/3/2025 — https://docs.house.gov/meetings/IF/IF03/20250305/117979/HHRG-119-IF03-Wstate-NorrisT-20250305.pdf — lu.
3. Norris T. H., « Integrating Large Flexible Loads in US Power Systems », diapositives, 21/8/2025 — https://bloximages.newyork1.vip.townnews.com/newsdata.com/content/tncms/assets/v3/editorial/f/08/f08ea856-f7e5-457f-ad0d-852a813308e9/68b0ce304291e.pdf.pdf — lu.
4. Proctor D., « Duke Researchers: Grid Flexibility Key… », POWER, 19/2/2025 — https://www.powermag.com/duke-researchers-grid-flexibility-key-to-accommodate-load-growth/ — lu (cite le rapport).
5. Srinivasan V., Mims Frick N., *Large Load Literature Review, Dec. 2025 update*, LBNL — https://eta-publications.lbl.gov/sites/default/files/2026-01/lbnl_lllreview_dec_update_2025_final.pdf — lu.
6. Johnson N., Blanford G., Bistline J., « Siting and Curtailment Depth Limit the Grid Headroom… », arXiv:2611.00462, 2026 — https://arxiv.org/abs/2611.00462 — lu (préprint).
7. IEA, *Energy and AI*, avril 2025, §2.6.3 et encadré 2.9 — https://iea.blob.core.windows.net/assets/de9dea13-b07d-42c5-a398-d1b3ae17d866/EnergyandAI.pdf — lu.
8. Radovanović A. et al., « Carbon-Aware Computing for Datacenters », arXiv:2106.11750, 2021 (publié dans IEEE Trans. Power Systems, 2022 [mémoire]) — https://arxiv.org/abs/2106.11750 — lu.
9. Koningstein R., « We now do more computing where there's cleaner energy », Google, 18/5/2021 — https://blog.google/company-news/outreach-and-initiatives/sustainability/carbon-aware-computing-location/ — lu.
10. Colangelo P. et al., « AI data centres as grid-interactive assets », *Nature Energy* 11:254-261, 2026, doi:10.1038/s41560-025-01927-1 (vérifié sur Crossref) ; préprint https://arxiv.org/abs/2507.00909 — préprint lu.
11. Robinson D., « Flex appeal: UK datacenter cuts AI power draw 40% on command », The Register, 4/3/2026 — https://www.theregister.com/on-prem/2026/03/04/flex-appeal-uk-datacenter-cuts-ai-power-draw-40-on-command/4888608 — lu. Communiqué de National Grid : 403, non lu.
12. Terrell M., « How we're making data centers more flexible… », Google, 4/8/2025 — https://blog.google/innovation-and-ai/infrastructure-and-cloud/global-network/how-were-making-data-centers-more-flexible-to-benefit-power-grids/ — lu.
13. Cremona E., « Data centres for grids: the potential impact of flexibility », Ember, 29/10/2026 — https://ember-energy.org/latest-insights/data-centres-for-grids-the-potential-impact-of-flexibility/ — lu.
14. Giacobone B., « EPRI takes its data center flexibility project global », Latitude Media, 4/3/2025 — https://www.latitudemedia.com/news/epri-takes-its-data-center-flexibility-project-global/ — lu.
15. EPRI, « DCFlex Initiative Expands to Nine Demonstration Sites », 2/2/2026 — https://www.prnewswire.com/news-releases/epris-dcflex-initiative-expands-to-nine-demonstration-sites-across-us-europe-302676241.html — lu.
16. CRU, *Large Energy Users Connection Policy — Decision Paper*, CRU/2025236, 12/12/2025 — texte lu (tableau des exigences) dans une copie téléchargée pendant la session ; résumé par William Fry (Devine F., Milne J.), 15/12/2025 — https://www.williamfry.com/knowledge/cru-publishes-long-awaited-final-policy-on-data-centre-connections/ — lu.
17. ACM, « Codebesluit Alternatieve transportrechten », 16/7/2024 — https://www.acm.nl/nl/publicaties/codebesluit-alternatieve-transportrechten — lu.
18. Texas Legislature, C.S.S.B. 6, Bill Analysis, 89e session — https://capitol.texas.gov/tlodocs/89R/analysis/html/SB00006H.htm — lu.
19. US EPA, fiche sur la règle des 50 h (RICE NESHAP), 1/5/2025 — https://www.epa.gov/system/files/documents/2025-05/rice-memo-on-duke-energy-regulatory-interpretation-04_17_25.pdf — lu.
20. PJM, *2027/2028 BRA Report* (17/12/2025) et *2028/2029 BRA Report* (14/7/2026) — https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2027-2028/2027-2028-bra-report.pdf ; https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf — lus.
21. CRE, *Rapport de surveillance des marchés 2025*, p.110, tab. 18 — repris d'une fiche de lecture antérieure ; non relu ici.

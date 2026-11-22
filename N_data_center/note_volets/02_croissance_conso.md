# Croissance et consommation d'électricité des data centers : monde, Europe, France

*Note de fond pour le cas d'étude « data center », recherche du 22/11/2026. Sauf mention contraire, chaque chiffre a été lu sur la page ou dans le PDF cité, à cette date. Les conversions TWh → GW (moyenne annuelle = TWh / 8,76) sont de moi.*

## 1. Monde : environ 1,5 % de l'électricité, doublement attendu d'ici 2030

En 2024, les centres de données ont consommé **415 TWh**, soit 1,5 % de l'électricité mondiale et environ 47 GW en moyenne. La croissance a été d'environ 12 %/an depuis 2017. Les États-Unis pèsent 45 %, la Chine 25 % et l'Europe 15 % (AIE, avril 2025). Le scénario central donne **~945 TWh en 2030** et ~1 200 TWh en 2035, dans une fourchette 2035 de **700 à 1 700 TWh**. Cela ne fait qu'environ un dixième de la croissance mondiale de la demande d'ici 2030, moins que les moteurs industriels, la climatisation ou les VE (idem). La mise à jour 2026 de l'AIE donne **485 TWh en 2025 (+17 %)**, dont +50 % pour les centres IA, et **950 TWh en 2030** (~3 % de la demande), avec un triplement pour les centres IA (AIE, 2026).

Aux États-Unis, la consommation passe de **176 TWh en 2023** (4,4 %) à **325-580 TWh en 2028** (6,7-12 %) (LBNL, déc. 2024). BloombergNEF prévoit **106 GW en 2035**, contre ~40 GW aujourd'hui ; c'est 36 % de plus que sa prévision d'avril 2025 (BNEF, via Utility Dive, déc. 2025). Goldman Sachs estime le parc mondial à ~55 GW, dont 14 % d'IA, et annonce **+165 % entre 2023 et 2030** (Goldman Sachs, 2025).

**Controverse.** Les projections ont déjà été fausses. En 1999, Huber et Mills attribuaient 8 % de l'électricité américaine à l'Internet, et le LBNL a montré une surestimation d'un ordre de grandeur (cité par Koomey). Le pire scénario d'Andrae et Edler (2015) donnait jusqu'à 51 % de l'électricité mondiale au numérique en 2030. Masanet et al. (2020) ont recalé : 205 TWh en 2018, **+6 % seulement depuis 2010** pour +550 % d'instances de calcul. Cette fois, la croissance mesurée est déjà rapide (+17 % en 2025) et les racks IA concentrent la puissance. Mais les files d'attente gonflent les prévisions : selon Grid Strategies, les 90 GW de charge supplémentaire annoncés par les utilities américaines pour 2030 seraient plutôt ~65 GW (Utility Dive). L'AIE estime que ~20 % des projets risquent d'être retardés par le réseau.

## 2. Europe : 70 à 100 TWh, au moins +50 % d'ici 2030

Les périmètres diffèrent :
- **UE-27 : 68 TWh en 2024, 114 TWh en 2030**, soit 3,2 % de la demande (Commission, COM(2026) 500, d'après l'AIE) ;
- Europe élargie : 87 TWh en 2024, au moins 134 TWh en 2030, 199-254 TWh en 2035 (ENTSO-E, mai 2026) ;
- Europe d'après Ember : **96 TWh en 2024** (3 %), 168 TWh en 2030, 236 TWh en 2035 (Ember, juin 2025).

L'ENTSO-E compte 10 500 sites d'au moins 50 kW, pour **12,7 GW IT** dont 9,9 GW dans l'UE. La part européenne de la capacité mondiale est tombée de plus de 25 % (2015) à 15 % (2024). L'UE vise un triplement, mais l'AIE ne modélise que +70 % de capacité en 2030, avec des délais de raccordement de **2 à 10 ans** (AIE, 16/11/2025). L'**article 12 de la directive EED** impose aux sites d'au moins **500 kW IT** de déclarer leurs données dans la base européenne (règlement délégué 2024/1364). Au premier tour, 770 sites ont déclaré, soit ~36 % des sites concernés, avec un PUE moyen de 1,36 (COM(2026) 500).

Parts nationales en 2024 : France 2 %, Allemagne et Royaume-Uni 4 %, Pays-Bas 7 %, Irlande 19 %. À l'échelle des villes en 2023 : 33-42 % à Amsterdam, Londres et Francfort, près de 80 % à Dublin. Ember prévoit un triplement d'ici 2030 en Suède, Norvège et Danemark (Ember, 2025). En **Irlande**, la consommation atteint **7 663 GWh en 2025, soit 23 % de l'électricité comptée** (5 % en 2015) (CSO, juillet 2026).

## 3. France : environ 10 TWh consommés, 18 GW réservés

**Consommation.** Elle dépend du périmètre : moins de 1 TWh pour les sites raccordés à RTE, **4-5 TWh** pour les sites dédiés, **5-10 TWh** avec les centres internes (RTE, BP 2025, §2.5). RTE retient ailleurs « ~10 TWh, 2 % », pour ~300 sites dont 8 raccordés au réseau RTE (800 MW) (RTE, 2026). L'Arcep mesure 2,4 TWh en 2023 pour ~150 sites de colocation (Arcep, 2025).

**Projections.** Pour les sites dédiés, le BP 2025 donne **15 TWh en 2030 et 32 TWh en 2035** en trajectoire rapide, 10 et 21 TWh en trajectoire lente. Hypothèses : 60 % des projets avec PTF se réalisent (4,3 GW), et ils utilisent 20 % de leur puissance de raccordement en 2030. Le BP 2023 prévoyait +10 TWh en 2030 et +20 TWh en 2035. La page RTE de 2026 donne 15-20 puis 23-28 TWh (≈4 %), sur un périmètre non précisé : il faut toujours citer le périmètre. Pour *Futurs énergétiques 2050*, aucune hypothèse data center n'a été extraite ce jour.

**Raccordement.** En mai 2026, RTE avait réservé **~18 GW pour ~80 projets**, contre ~5 GW fin 2024 : ~7 GW en Île-de-France, ~6 GW dans les Hauts-de-France. Les sites raccordés depuis 2-3 ans n'utilisent que **20 % de la puissance demandée**, et il faut 10-15 ans pour atteindre 80 % (RTE, 2026). **Annonces** : 109 Md€ et 35 sites au sommet IA du 10/02/2025 (Élysée), puis 93 Md€ à Choose France 2026, dont 45 Md€ de SoftBank dans les Hauts-de-France (RTE, 2026).

## 4. Repères de comparaison (RTE BP 2025, trajectoire rapide / lente)

| Poste | 2024 | 2030 | 2035 |
|---|---|---|---|
| Consommation totale France | ~447 TWh | 510 / 470 | 580 / 505 |
| Data centers (sites dédiés) | ~5 | 15 / 10 | 32 / 21 |
| Électrolyse H₂ | ~0 | 15 / 5 | 42 / 15 |
| VE légers | — | ~15 / 11 | ~35 / 23 |
| Transport total | ~15 | 32 / 24 | 56 / 38 |
| Résidentiel (dont pompes à chaleur) | ~150 | 155 | 150 |

En 2035, les data centers pèseraient donc autant que l'électrolyse ou les VE légers, soit 4 à 5,5 % du total. Le résidentiel reste stable parce que les gains d'efficacité compensent les pompes à chaleur, que RTE ne chiffre pas séparément dans ce chapitre. Ordre de grandeur utile : 18 GW réservés × 8 760 h × 90 % ≈ 140 TWh, contre ~30 TWh projetés. L'écart est le principal paramètre de modélisation. Toutes catégories confondues, RTE comptait ~30 GW réservés en novembre 2025, soit ~240 TWh théoriques à 100 % d'utilisation.

## Tableau récapitulatif

| Périmètre | Année | TWh | GW | Source |
|---|---|---|---|---|
| Monde | 2024 | 415 | ~47 moy. | AIE 2025 |
| Monde | 2025 | 485 | ~55 moy. | AIE 2026 |
| Monde | 2030 | 945-950 | ~108 moy. | AIE 2025 / 2026 |
| Monde | 2035 | 700-1 700 (central ~1 200) | — | AIE 2025 |
| Monde (parc) | 2023-24 | — | ~55 | Goldman Sachs 2025 |
| États-Unis | 2023 / 2028 | 176 / 325-580 | — | LBNL 2024 |
| États-Unis | 2035 | — | 106 | BNEF déc. 2025 |
| UE-27 | 2024 / 2030 | 68 / 114 | — | COM(2026) 500 (AIE) |
| Europe | 2024 / 2030 / 2035 | 87 / ≥134 / 199-254 | 12,7 GW IT | ENTSO-E 2026 |
| Europe | 2024 / 2030 / 2035 | 96 / 168 / 236 | — | Ember 2025 |
| Irlande | 2025 | 7,7 (23 %) | ~0,9 moy. | CSO 2026 |
| France (sites dédiés) | 2024 / 2030 / 2035 | 4-5 / 10-15 / 21-32 | 18 réservés (mai 2026) | RTE BP2025 ; RTE 2026 |
| France (tous) | ~2025 | ~10 | 0,8 sur le réseau RTE | RTE 2026 |
| France (colocation, Arcep) | 2023 | 2,4 | — | Arcep 2025 |

## Sources

1. AIE, *Energy and AI* (résumé exécutif), avril 2025. https://www.iea.org/reports/energy-and-ai/executive-summary — **lu sur la page**.
2. AIE, *Key Questions on Energy and AI* (résumé exécutif), 2026. https://www.iea.org/reports/key-questions-on-energy-and-ai/executive-summary — **lu sur la page** (date exacte de parution non relevée).
3. AIE (V. Jacamon, J. Dallard, T. Spencer), « Overcoming energy constraints is key to delivering on Europe's data centre goals », 16/11/2025. https://www.iea.org/commentaries/overcoming-energy-constraints-is-key-to-delivering-on-europe-s-data-centre-goals — **lu sur la page**.
4. Shehabi, Smith, Masanet, Koomey et al., *2024 United States Data Center Energy Usage Report*, LBNL, déc. 2024. https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf — PDF bloqué (403). Chiffres **lus sur le communiqué du DOE** du 20/12/2024 : https://www.energy.gov/articles/doe-releases-new-report-evaluating-increase-electricity-demand-data-centers
5. Goldman Sachs Research, « AI to drive 165% increase in data center power demand by 2030 », 2025. https://www.goldmansachs.com/insights/articles/ai-to-drive-165-increase-in-data-center-power-demand-by-2030 — **lu sur la page**.
6. BloombergNEF, prévision du 01/12/2025, rapportée par B. Martucci dans *Utility Dive* le 03/12/2025. https://www.utilitydive.com/news/us-data-center-power-demand-could-reach-106-gw-by-2035-bloombergnef/806972/ — **cité par une autre source** (rapport BNEF payant). La même page cite Grid Strategies.
7. Masanet, Shehabi, Lei, Smith, Koomey, « Recalibrating global data center energy-use estimates », *Science* 367:984-986, 2020. DOI 10.1126/science.aba3758 — **lu dans le PDF** (copie gwern.net).
8. Andrae & Edler, « On Global Electricity Usage of Communication Technology: Trends to 2030 », *Challenges* 6:117-157, 2015. DOI 10.3390/challe6010117 — **résumé lu** (OpenAlex).
9. Koomey, « Wild claims about electricity used by computers that just won't die », blog. https://www.koomey.com/koomey_blog/wild-claims-about-electricity-used-by-computers-that-just-wont-die--but-should-/ — l'épisode Huber-Mills de 1999 est **cité par une autre source** (extrait de recherche, page non ouverte).
10. Commission européenne, COM(2026) 500 final, *Report on the energy efficiency of data centres in the EU*, 21/09/2026. https://build-up.ec.europa.eu/system/files/2026-10/39-2026-48_Report%20on%20the%20energy%20efficiency%20of%20data%20centres%20in%20the%20EU.pdf — **lu dans le PDF**.
11. ENTSO-E, *Data centres and the power system: expected trends, challenges and opportunities*, mai 2026. https://eepublicdownloads.blob.core.windows.net/public-cdn-container/clean-documents/Reports/2026/FINAL_ENTSO-E_Data_Centres_260430.pdf — **lu dans le PDF** (fig. 1 p. 5 ; les valeurs par pays sont lues à l'œil).
12. ENTSO-E & ENTSOG, *TYNDP 2026 Scenario results – demand*. https://2026.entsos-tyndp-scenarios.eu/tyndp-2026-scenario-results-demand/ — **lu** : les data centers y sont inclus dans le « built environment », sans valeur isolée trouvée.
13. Ember (E. Cremona, P. Czyzak), *Grids for data centres: ambitious grid planning can win Europe's AI race*, 19/06/2025. https://ember-energy.org/app/uploads/2025/06/Report-Grids-for-data-centres-in-Europe-PDF.pdf — **lu dans le PDF**.
14. CSO Irlande, *Data Centres Metered Electricity Consumption 2025* (juillet 2026). https://www.cso.ie/en/releasesandpublications/ep/p-dcmec/datacentresmeteredelectricityconsumption2025/keyfindings/ — **lu sur la page**.
15. RTE, *Bilan prévisionnel 2025-2035 – La consommation d'électricité*, déc. 2025. https://assets.rte-france.com/prod/public/2025-12/2025-12-23-bilan-previsionnel-2025-consommation.pdf — **lu dans le PDF** (§2.1.3, §2.2, §2.5, fig. 2.10, tableau de synthèse).
16. RTE, « Les data centers en chiffres clés », publiée le 21/05/2025, mise à jour le 01/06/2026. https://www.rte-france.com/bases-electricite/consommation-electricite/essor-data-centers-france — **lu sur la page**.
17. Arcep, *Enquête annuelle « Pour un numérique soutenable » – édition 2025 (données 2023)*. https://www.arcep.fr/fileadmin/user_upload/observatoire/enquete-pns/edition-2025/enquete-annuelle-pour-un-numerique-soutenable_edition2025.pdf — **lu dans le PDF** (§1.3).
18. Élysée, « Clôture de la première journée du Sommet pour l'action sur l'IA », 10/02/2025. https://www.elysee.fr/emmanuel-macron/2025/02/10/cloture-de-la-premiere-journee-du-sommet-pour-laction-sur-lia — **lu sur la page**.
19. Part de l'IA (5-15 % puis 35-50 %), EPRI février 2026 (9-17 % de l'électricité américaine en 2030) et Ember *Global Electricity Review 2026* (+60 TWh de croissance due aux data centers en 2025) : repris de la fiche Cerveau `ai-energy`. **Non revérifiés ce jour**, à ne pas citer sans contrôle.

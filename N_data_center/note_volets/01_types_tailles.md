# Data centers : types, tailles et anatomie électrique

*Recherche du 22/11/2026. Les numéros entre crochets renvoient à la liste des sources, qui donne aussi leur statut.*

## 1. Typologie

L'AIE distingue trois familles. Les centres d'**entreprise** font 28 % de la capacité mondiale (85 % en 2005), la **colocation** 36 %, les **hyperscalers** 37 % (10 % en 2010) [1, p. 51-52]. L'**edge** porte 4 à 5 % des charges IT des entreprises [2, fig. 13]. S'y ajoutent les **campus IA au gigawatt** : Stargate Abilene, 1,2 GW prévus dont 0,3 GW en service en avril 2026, en partie alimenté au gaz sur site [6] ; Meta Hyperion, « jusqu'à 5 GW » [7] ; xAI Colossus 2, environ 946 MW IT [5]. Le NERC sépare les sites d'**entraînement** (charge oscillante, parfois sans onduleur pour l'IT, reprise par points de sauvegarde), d'**inférence** (pas ces rampes) et les centres « traditionnels », souvent sous 30 MW [3, p. 4-6].

## 2. Tailles

Ordres de grandeur de l'AIE : 10 à 25 MW pour un centre conventionnel, au moins 100 MW pour un hyperscale IA, environ 2 GW pour le plus grand en construction, 5 GW pour le plus grand annoncé [1, p. 37]. Aux États-Unis, un nouveau centre faisait 15 MW en moyenne en 2010-2015 et plus de 65 MW en 2025 [8]. Le record de puissance IT d'un centre IA double tous les 10 mois environ : 237 MW en août 2024, 946 MW en juin 2026 [5]. **Périmètre** : en 2024, le monde comptait 68 GW de capacité IT pour 97 GW de capacité totale [1, tab. A.1]. Un « 1 GW » annoncé peut désigner l'une ou l'autre.

## 3. Anatomie électrique

**PUE.** La moyenne Uptime est de 1,54 en 2025 [2, fig. 2] et 1,52 en 2026 [4, p. 7]. Elle stagne depuis 2019 (2,50 en 2007). Les plus grands sites sont à 1,45, et 23 % des répondants sont sous 1,3 [4, p. 8]. Selon l'AIE (2024) : 1,14 pour un hyperscale, 1,53 pour la colocation, 1,92 pour un centre d'entreprise [1, tab. A.1]. Répartition de la consommation : serveurs environ 60 %, stockage environ 5 %, réseau jusqu'à 5 %, refroidissement de 7 % (hyperscale) à plus de 30 % (entreprise) [1, p. 52-53].

**Facteur de charge** (consommation / capacité installée) : 49 % pour le parc, 53 % pour les hyperscalers [1, tab. A.1]. Les serveurs accélérés, eux, tournent à environ 90 % [1, encadré 2.9], et l'AIE retient 84 % pour un entraînement [1, p. 41]. Je n'ai trouvé aucune source primaire sur l'écart jour/nuit d'un centre classique.

**Entraînement IA.** Sur un bloc de 50 MW, on a mesuré une rampe de 1,9 p.u./s pendant 250 ms, puis des pointes saccadées en régime [3, p. 6]. Un autre site est passé de 450 à 40 MW en 36 s [3, ch. 3]. La cause est l'alternance synchrone entre calcul et communication sur des dizaines de milliers de GPU [9]. La bande sensible va de 0,1 à 20 Hz [10]. Le 10/07/2024, environ 1 500 MW de data centers ont basculé sur leur secours après un défaut 230 kV en Virginie [13].

**Densité.** Une baie typique tire 11 kW en moyenne en 2026, ou 7,8 kW hors sites très denses. 24 % des sites ont au moins une baie à 30 kW ou plus [4, p. 8-9]. Une baie GB200 NVL72 tire 132 kW, dont 115 kW refroidis par liquide [11].

## 4. Secours

**Onduleurs.** Leur autonomie va de quelques minutes à une heure, le temps de démarrer les groupes [1, encadré 2.7]. Microsoft parle d'environ 30 s à combler [12]. Les UPS centralisés font 2 à 5 MW, ceux en baie 3 à 4 kW ; certains sites utilisent des UPS rotatifs (DRUPS) [13].

**Groupes.** Pour 100 MW de pointe, on installe 120 à 200 MW de diesel. Un campus de Loudoun (environ 360 MW, conçu en 2N) compte 245 groupes pour 715 MW. Les unités font 2 à 4 MW, et la Virginie avait autorisé 27 GW de groupes fin 2025 [14, p. 7]. Il faut au moins 12 h de carburant sur site (NFPA 110 et Uptime, cités par [14]).

**Heures.** Aux États-Unis, essais et maintenance sont plafonnés à 100 h/an (NSPS IIII, cité par [14]). Dans l'UE, la directive MCP (1-50 MWth) permet d'exempter des valeurs limites d'émission les installations qui tournent au plus 500 h/an (art. 6(3) et 6(8)) [15]. En France (ICPE 2910, arrêté du 3/08/2018), l'exploitant s'engage à moins de 500 h/an, tient un relevé pendant 6 ans, et un dépassement est une non-conformité majeure [16]. Aucune rubrique ICPE n'est propre aux data centers [17]. Microsoft fait tourner ses groupes « quelques heures par an ou moins » [12].

**Sortir du diesel.** Microsoft vise la fin de sa dépendance au diesel d'ici 2030 : HVO en Suède, 48 h sur piles à hydrogène [12], 3 MW de piles PEM à Latham en 2022 [18]. Google remplace un groupe par des batteries (3 MW de charge) à Saint-Ghislain et estime le parc mondial de groupes de data centers à plus de 20 GW [19].

## 5. Coûts

**CAPEX hors IT.** Le clos-couvert d'un site de 50 MW refroidi à l'air coûte 11,3 M$/MW en 2026 (7,7 en 2020). L'aménagement IA ajoute jusqu'à 25 M$/MW [20]. Le coût complet aux États-Unis est de 17,6 M$/MW, en hausse de 21 % [21]. Les serveurs accélérés coûtent jusqu'à 30 000 $/kW [1, encadré 2.9].

**Électricité.** Pour un site IA de 1 GW, l'énergie pèse 7 % d'un coût annualisé de 8,5 G$ [22]. Pour un centre classique, je n'ai pas de chiffre primaire vérifié.

**Indisponibilité.** En 2026, 71 % des pannes les plus graves ont coûté au moins 100 k$, et 19 % plus de 1 M$. L'électricité en cause 56 %, dont l'UPS 39 %, l'inverseur de sources 34 % et le groupe 28 % [4, p. 20-22]. Calcul d'après [22] : environ 1 M$ par heure d'arrêt d'un site IA de 1 GW. Décaler une charge IA coûte environ 700 $/MWh [1, encadré 2.9]. Tier III (maintenable sans arrêt) et Tier IV (tolérant aux pannes) sont des critères de conception. Le NERC associe Tier IV à plus de 99,995 % [3, p. 5], mais Uptime aurait abandonné ces pourcentages en 2009 (non vérifié).

## Sources

1. AIE, *Energy and AI*, avril 2025, CC BY 4.0. https://iea.blob.core.windows.net/assets/86ed1178-4d77-45ac-ab38-28e849f3b93f/EnergyandAI.pdf. **Lu sur la page** : p. 37, 41, 51-53, encadrés 2.7 et 2.9, tableau A.1 p. 257.
2. Uptime Institute, *Global Data Center Survey 2025, Executive summary*, juillet 2025. https://uptimeinstitute.com/uptime_assets/cec7166957f7f529e48073bfcb5b0e99bf0dde906aa263aa7e834d33601db929-GA-2025-07-uptime-institute-global-data-center-survey-results-2025.pdf. **Lu** : fig. 2, 12, 13. Les valeurs 1,48 (sites de moins de 5 ans) et 1,44 (plus de 20 MW) viennent du rapport complet, **cité par une autre source** (mgrid.org), et ne sont pas reprises ici.
3. NERC, *Characteristics and Risks of Emerging Large Loads*, livre blanc, juillet 2025. https://www.nerc.com/globalassets/who-we-are/standing-committees/rstc/whitepaper-characteristics-and-risks-of-emerging-large-loads.pdf. **Lu.**
4. Uptime Institute (Donnellan, Judge, Lawrence, Bizo *et al.*), *Global Data Center Survey 2026*, juillet 2026. https://datacenter.uptimeinstitute.com/rs/711-RIA-145/images/UptimeInstitute.GlobalDataCenterSurvey.2026.pdf. **Lu.**
5. Epoch AI (A. Campos, B. Cottier), « Largest AI data center power: doubling every 10 months », 4/09/2026. https://epoch.ai/data-insights/frontier-data-center-power. **Lu.**
6. Epoch AI (E. Stewart, B. Cottier), « OpenAI Stargate: where the US sites stand », 17/04/2026. https://epoch.ai/publications/openai-stargate-where-the-us-sites-stand. **Lu.**
7. A. Capoot, CNBC, « Meta CEO Zuckerberg says first AI data supercluster will come online in 2026 », 14/07/2025. https://www.cnbc.com/2025/07/14/meta-zuckerberg-ai.html. **Lu.** Prometheus = 1 GW : **cité par d'autres sources**.
8. Kem C. Gardner Policy Institute, *Data Center Growth in Utah and the United States*, avril 2026 (données USC Zage / S&P 451 Research). https://d36oiwf74r1rap.cloudfront.net/wp-content/uploads/2026/04/Data-Center-Growth-FS-Apr2026.pdf. **Lu** (texte de figure difficile à extraire, phrase reconstituée).
9. E. Choukse *et al.* (Microsoft, OpenAI, NVIDIA), « Power Stabilization for AI Training Datacenters », arXiv:2508.14318, août 2025. https://www.microsoft.com/en-us/research/publication/power-stabilization-for-ai-training-datacenters/. **Résumé lu**, PDF non lu (les chiffres de −40 % de dépassement restent non vérifiés).
10. B. Warrier, Microsoft Tech Community, « Power stabilization for AI training datacenters », 13/10/2025. https://techcommunity.microsoft.com/blog/azurecompute/power-stabilization-for-ai-training-datacenters/4460937. **Lu.**
11. HPE, fiche produit « NVIDIA GB200 NVL72 by HPE ». https://buy.hpe.com/us/en/compute/rack-scale-system/nvidia-nvl-system/nvidia-gb200-nvl72-by-hpe/p/1014890104. **Lu** (non datée).
12. N. Walsh, Microsoft Azure Blog, « Progress on our commitment to sustainable backup power in datacenters by 2030 », 1/06/2021. https://azure.microsoft.com/en-us/blog/progress-on-our-commitment-to-sustainable-backup-power-in-datacenters-by-2030/. **Lu.**
13. NERC, *Incident Review: Considering Simultaneous Voltage-Sensitive Load Reductions*, 8/01/2025. https://www.nerc.com/globalassets/our-work/reports/event-reports/incident_review_large_load_loss.pdf. **Lu.** Incident du 10/07/2024 : environ 1 500 MW de data centers basculés sur leur secours après un défaut 230 kV, dont 1 260 MW absents pendant des heures. Utile pour le cas d'étude.
14. C. Casomar, J. Bangsund, Better Data Center Project, *Diesel Generators at Data Centers*, v1, mars 2026. https://betterdatacenterproject.com/wp-content/uploads/2026/03/Diesel-Generators-at-Data-Centers-Status-Impacts-and-Protective-Practices.pdf. **Lu.** NFPA 110 et NSPS IIII : **cités par cette source**. Une source secondaire annonçait 1 083 MW pour le campus de Loudoun ; le rapport dit 715 MW, et c'est ce chiffre qui est retenu.
15. Directive (UE) 2015/2193 (MCP), art. 6(3) et 6(8). Texte lu sur la copie legislation.gov.uk (https://www.legislation.gov.uk/eudr/2015/2193/article/6) ; EUR-Lex était illisible via l'outil. **Lu.**
16. Arrêté du 3 août 2018 (rubrique ICPE 2910, régime de déclaration), modifié en dernier lieu le 23/06/2026, reproduit sur https://sitesecurite.com/contenu/_icpe/icpe/rub/2910d4.php. **Lu** (miroir, pas Légifrance). Les seuils de 1-20 MW (déclaration) et 20-50 MW (enregistrement) sont **cités par d'autres sources**.
17. INERIS/AIDA, fiche rubrique 2980. https://aida.ineris.fr/thematiques/2980-installation-terrestre-production-delectricite-a-partir-lenergie-mecanique-vent. **Cité** (résultat de recherche). Une page commerciale évoquant un « décret 2980 data centers 2026 » est **à écarter**.
18. J. Roach, Microsoft Source, « Hydrogen fuel cells could provide emission free backup power at datacenters », 28/07/2022. https://news.microsoft.com/source/features/sustainability/hydrogen-fuel-cells-could-provide-emission-free-backup-power-at-datacenters-microsoft-says/. **Lu.**
19. Y. Sverdlik, Data Center Knowledge, « Google thinks data centers armed with batteries should anchor a carbon-free grid », 16/12/2020. https://www.datacenterknowledge.com/hyperscalers/google-thinks-data-centers-armed-with-batteries-should-anchor-a-carbon-free-grid. **Lu.** Batterie de 2,75 MW / 5,5 MWh : **cité** (AIE p. 101 et presse).
20. JLL, *2026 Global Data Center Outlook*, janvier 2026. https://www.jll.com/content/dam/jllcom/en/global/documents/reports/research-reports/26-research-global-data-center-outlook-new.pdf. **Lu.**
21. Cushman & Wakefield, *2026 Data Center Development Cost Guide*. https://www.cushmanwakefield.com/en/united-states/insights/data-center-development-cost-guide. **Lu** pour 17,6 M$/MW et +21 %. La fourchette de 8,9 à 23,3 M$/MW et la part de 21 % pour l'infrastructure électrique sont **citées par d'autres sources**.
22. Epoch AI, décomposition du coût d'un centre de 1 GW, 14/05/2026, via la fiche du coffre `CLM-ai-energy-energie-7-pourcent-tco` (vérifiée le 26/09/2026). **Non relu aujourd'hui.**

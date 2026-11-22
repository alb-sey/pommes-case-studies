# Raccorder un data center en Europe : puissances, files d'attente, et la règle irlandaise

Note de fond, cas d'étude « data center » (recherche du 22/11/2026). Statuts : [L] lu sur la page ou le PDF ; [C] repris d'une autre source, non relu à la source ; [M] mémoire non vérifiée. Les numéros renvoient à la liste Sources. PDF archivés dans `2026_12_ES/bibliopdf/raccordement_europe_irlande/`.

## 1. Irlande : du « pas de moratoire » (2021) à « apportez votre centrale » (2025)

**Poids.** Les data centers ont consommé 22 % de l'électricité comptée en 2024 et 23 % en 2025 (7 663 GWh), contre 5 % en 2015 [3, L]. La CRU attribue environ 50 % de la consommation de Dublin/Meath en 2024 aux data centers, et situe 97 % des sites à Dublin [2, p. 36-37, L].

**CRU/21/124 (23/11/2021) [1, L].** La CRU écarte le moratoire, tout en se réservant le droit d'en imposer un. Elle ordonne à EirGrid (transport) et à ESBN (distribution) d'examiner chaque demande de raccordement de data center, partout en Irlande et dossiers en cours compris, selon quatre critères non hiérarchisés (p. 5) :
- la localisation, en zone contrainte ou non (la grande région de Dublin est déclarée contrainte) ;
- une production pilotable et/ou un stockage sur site **au moins égal à la demande** (au-delà, pour compenser le déclassement, p. 30) ;
- la capacité à réduire sa consommation à la demande du gestionnaire grâce à ces moyens sur site ;
- la capacité à réduire sa consommation par simple effacement.

Si aucune offre n'est jugée compatible avec le réseau, **la demande s'éteint**. La CRU s'attend à du gaz, sur des machines convertibles au biométhane ou à l'hydrogène ; au-delà de 10 MW, elles vont au marché de capacité (p. 30-31). Contexte (p. 17) : plus de 1 800 MVA de puissance d'import (MIC) sous contrat, jusqu'à 2 000 MVA demandés en plus, pour une pointe nationale d'environ 5 500 MVA.

**Moratoire de fait.** En janvier 2022, EirGrid annonce qu'il ne raccordera plus de data centers dans la grande région de Dublin « pour l'avenir prévisible » [4, L]. L'échéance de 2028 vient de la presse [5, L] : **aucun texte publié d'EirGrid ne la fixe**.

**CRU/2025236 (12/12/2025) [2, L].** Décision finale de la consultation « Large Energy Users » (projet du 18/02/2025), elle **ne vise que les data centers** (p. 2-5) :
- sous 1 MVA, seule compte la localisation ;
- de 1 à 10 MVA, un autoproducteur couvrant 100 % de la MIC en puissance déclassée, qui vend sur le marché de gros ;
- à partir de 10 MVA, une production pilotable et/ou un stockage **sur site ou à proximité électrique** (même nœud de préférence, p. 50) égal à la MIC déclassée, raccordé et compté séparément, qui vend sur le marché. **Sans ces moyens, le site ne peut pas monter à sa pleine MIC.** En échange, il est dispensé de l'effacement obligatoire ;
- dès 1 MVA, **au moins 80 % de la consommation annuelle couverte par de l'électricité renouvelable additionnelle produite en Irlande**, en 6 ans après la mise sous tension. Cette part renouvelable réduit l'obligation pilotable, en puissance déclassée.

Exemple de la CRU (p. 63-64) : un site de 30 MVA utilisé à 80 % consomme 210 GWh/an. Il doit apporter 34,8 MW pilotables. Les 54,9 MW éoliens qui couvrent 80 % de sa consommation n'en valent que 3,1 déclassés. Reste **31,2 MW de turbine à gaz** installés.

La CRU juge n'avoir aucune base légale pour imposer un abattement des émissions (p. 25). Elle ne décide rien sur le gaz et annonce un produit de capacité gazière interruptible avec Gas Networks Ireland (GNI). Les dossiers déjà déposés restent sous CRU/21/124. Les gestionnaires anticipent environ 5,8 GW de demande supplémentaire à moyen terme (p. 5).

**Réactions.** GNI ne signe plus de raccordement de data center depuis juillet 2022. Onze sont sous contrat (2 100 MW de charge horaire maximale) et quinze demandes porteraient le total à environ 7 400 MW [7, L]. La CRU propose de rendre interruptibles les nouveaux raccordements gaz au-delà de 50 MWth, sauf pour les centrales du marché électrique [8, L]. H. Daly relève que les data centers ont absorbé tout l'éolien ajouté entre 2017 et 2023, et alerte sur un verrouillage fossile [6, L]. À Dublin, Pure DC a mis en service un site d'environ 110 MW alimenté par des moteurs à gaz, faute de raccordement au réseau [9, L].

## 2. France : une file d'attente surtout contractuelle

En mai 2026, RTE comptait **près de 18 GW de demandes signées pour environ 80 projets de data centers, contre 5 GW fin 2024**, dont environ 7 GW en Île-de-France et 6 GW en Hauts-de-France. Les sites raccordés depuis 2 à 3 ans consomment environ 20 % de leur puissance demandée [10, L]. Tous secteurs confondus, plus de 30 GW étaient réservés en novembre 2025 [11, L].

La réservation suit le « premier demandeur, premier servi » (PTF puis convention). Le S3REnR, réservé aux producteurs renouvelables, ne s'applique pas [M]. Selon RTE, ce système produit des offres aux délais « non compatibles » et « souvent accompagnées de fortes limitations au soutirage », alors que le réseau « n'est physiquement pas saturé dans la plupart des zones » [11, L]. RTE propose un contrat de capacité séparé, conditionné à un jalon (permis de construire ou achat du matériel) au plus tard 3 ans après la PTF. Le « premier prêt, premier servi » doit s'appliquer avant fin 2026 (annonce de RTE du 3/07/2026, coffre `CLM-chaleur-industrielle-rte-premier-pret-premier-servi`) ; présenté par la ministre le 9/11/2026 [14, L].

Une procédure accélérée vise des sites 400 kV désignés par l'État, raccordés en 3 à 4 ans sans limitation avant même les renforcements. En contrepartie, le client verse une garantie de 10 % du coût d'extension et une « part capacitaire » [12, L]. Sur cinq sites, quatre sont attribués [10, L]. La **loi n° 2026-403 du 26 mai 2026** (et non 2025) permet de qualifier un data center de projet d'intérêt national majeur (PINM) par décret, crée une réservation de capacité à la demande du ministre et une contribution aux coûts d'un soutirage anticipé [13, C]. Enedis propose une offre « à modulation de puissance » [C, non lue]. Depuis le 1/11/2026, la capacité coûte environ 18 647 € par MW consommé aux pointes d'hiver [15, C], soit environ 1,9 M€ par hiver pour 100 MW à charge plate (calcul). Le TURPE HTB n'a pas été vérifié [M].

## 3. Ailleurs en Europe

- **Pays-Bas.** Amsterdam et Haarlemmermeer ont décrété un moratoire en 2019, levé en 2020 avec des zones dédiées [18, C]. Fin 2025, TenneT comptait 210 demandes de soutirage (35 GW), dont des data centers. Il a proposé un droit de transport limité dans le temps (TDTR) à près de 50 clients [16, L]. Mi-2026, 769 contrats flexibles représentaient environ 4,4 GW [17, L].
- **Allemagne.** L'EnEfG impose un PUE ≤ 1,2 aux sites neufs (2026), et ≤ 1,5 puis ≤ 1,3 aux sites existants (2027, 2030). Il exige 10 à 20 % de chaleur réutilisée et 100 % d'électricité renouvelable en 2027 [19, L]. Les gestionnaires de transport avaient 270 GW de demandes. Ils les classent par maturité depuis le 1/04/2026 [20, L]. À Francfort, Syna ne promettrait rien avant « au-delà de 2032 » [21, C]. Un contrat flexible type autorise jusqu'à 1 000 h/an de réduction [22, C].
- **Royaume-Uni.** En 2022, les data centers avaient absorbé la capacité de l'ouest de Londres « pour le reste de la décennie », ce qui retardait aussi les logements [23, L]. La réforme du premier prêt a été approuvée en avril 2025 [26, C]. La file de soutirage est passée de 41 à 125 GW entre novembre 2024 et juin 2025, dont environ 80 GW de data centers (environ 315 projets pour 73 GW selon sa consultation de juillet 2026 [25, C]). Ofgem propose une caution de 237 500 à 712 500 £/MW [24, L].
- **Danemark.** Pause en mars 2026 : 60 GW demandés, dont 14 GW de data centers, pour une pointe de 7 GW [27, L].
- **Espagne.** L'Aragon a environ 2,2 GW de projets [28, L], 3,7 GW visés en 2030 pour 108 MW installés [29, L].
- **Norvège.** Gel jusqu'au 1/08/2027 : 18 GW demandés pour une pointe de 25 GW [30, L].

## 4. L'urgence : le délai d'accès à la puissance (« time to power »)

L'attente atteint 2 à 10 ans dans l'UE et 7 à 10 ans dans les hubs FLAP-D. La part européenne de la capacité mondiale de data centers est tombée de 25 % (2015) à 15 % (2024) [31, L]. Ember cite des cas jusqu'à 13 ans et estime qu'un raccordement non ferme ramènerait l'attente à environ un an [32, L]. Environ 20 % des data centers européens ont désormais une alimentation derrière le compteur, contre 5 à 10 % dix-huit mois plus tôt (McKinsey) [9, L].

Partout, les files sont gonflées de projets spéculatifs et les réformes passent au « premier prêt, premier servi » ; l'Irlande fait en plus de la puissance pilotable apportée par le client la condition du raccordement.

## Sources

⚠️ La liste numérotée [1]-[32] de ce volet a été écrasée pendant la recherche par le tableau du volet 06 (groupes de secours), reproduit ci-dessous par erreur. Les sources primaires du volet 03, avec les pages utilisées, sont dans `../bibliopdf/raccordement_europe_irlande/README.md` ; les pages HTML (CSO 2025, RTE « data centers en chiffres clés », EnEfG § 11, communiqué Ofgem, commentaire AIE du 16/11/2025, presse) y sont nommées sans URL.

| Titre | Auteur | Année | URL | Statut |
|---|---|---|---|---|
| Plan de sobriété & data centers : propositions du GIMELEC | GIMELEC | 2022 | https://gimelec.fr/wp-content/uploads/2022/10/Sobriete-et-data-centers-propositions-du-GIMELEC-vf-1.pdf | lu |
| Diesel Generators at Data Centers | C. Casomar, J. Bangsund (Better Data Center Project) | 2026 | https://betterdatacenterproject.com/wp-content/uploads/2026/03/Diesel-Generators-at-Data-Centers-Status-Impacts-and-Protective-Practices.pdf | lu |
| Data centres and energy (L&RS Spotlight 2/2024) | K. Walsh, Oireachtas | 2024 | https://data.oireachtas.ie/ie/oireachtas/libraryResearch/2024/2024-07-23_spotlight-data-centres-and-energy_en.pdf | lu |
| Ireland Capacity Outlook / GCS 2022-2031 | EirGrid & SONI | 2022 | https://www.eirgrid.ie/sites/default/files/publications/EirGrid_SONI_Ireland_Capacity_Outlook_2022-2031.pdf | lu |
| CRU/21/124 Direction on data centre connections | CRU | 2021 | https://cruie-live-96ca64acab2247eca8a850a7e54b-5b34f62.divio-media.com/documents/CRU21124-CRU-Direction-to-the-System-Operators-related-to-Data-Centre-grid-connection-.pdf | lu |
| CRU/2025/236 Large Energy User Connection Policy | CRU | 2025 | https://cruie-live-96ca64acab2247eca8a850a7e54b-5b34f62.divio-media.com/documents/CRU2025236_Large_Energy_User_connection_policy_decision_paper.pdf | lu |
| Data centres turning to fossil fuels | C. O'Carroll, TheJournal.ie | 2024 | https://www.thejournal.ie/investigates-data-centres-6554698-Nov2024/ | lu |
| AWS buys 100 diesel generators | D. Robinson, The Register | 2022 | https://www.theregister.com/2022/10/24/aws_irish_datacenter_diesel/ | lu |
| Data centres ready back-up generators | A. Gross, H. Dempsey (FT / Irish Times) | 2022 | https://www.irishtimes.com/business/2022/08/26/data-centres-ready-back-up-generators-in-case-of-blackouts/ | lu |
| Microsoft gas plant Dublin approved | Techerati | 2023 | https://www.techerati.com/news-hub/microsoft-gas-power-plant-for-dublin-data-centre-approved/ | lu |
| Update congestiemanagementonderzoeken | TenneT | 2024 | https://magazines.tennet.eu/nieuwsbrief-netcongestie-oktober-2024/update-congestiemanagementonderzoeken | lu (900 MW : cité par la presse spécialisée) |
| Réponse à l'enquête sur les data centers | Energy UK | 2026 | https://www.energy-uk.org.uk/wp-content/uploads/2026/04/Energy-UK-response-to-Risks-and-opportunities-to-the-sustainability-of-data-centres-in-the-UK-1-April-2026.pdf | lu |
| EPR (Amendment) Regulations 2018 (specified generators) | UK Gov | 2018 | https://www.legislation.gov.uk/ukdsi/2018/9780111163023/regulation/16 | cité (lu via un extrait) |
| EPA clarification RICE / data centers | US EPA | 2025 | https://www.epa.gov/newsreleases/epa-issues-clarification-help-power-data-centers-ensure-us-ai-capital-world | lu |
| Texas SB 6 | McGuireWoods (note) | 2025 | https://www.mcguirewoods.com/client-resources/alerts/2025/7/texas-senate-bill-6-significantly-expands-regulatory-oversight-over-large-loads-in-ercot/ | cité |
| RNG microgrid Microsoft San Jose | K. Clark, Power Engineering | 2022 | https://www.power-eng.com/onsite-power/microgrids/rng-fueled-microgrid-to-back-up-microsoft-data-center-in-california/ | lu |
| Microsoft microgrid San Jose | R. Miller, Data Center Frontier | 2022 | https://www.datacenterfrontier.com/energy/article/11427308/microsoft-to-use-microgrid-biofuel-for-backup-power-at-new-san-jose-data-center | lu |
| Étude des avantages de l'effacement (annexe 4) | E-CUBE pour la CRE | 2013 | https://www.cre.fr/fileadmin/Documents/Deliberations/import/130724-Annexe4-AvantagesEffacementCollectivite.pdf | lu |
| FAQ loi MUPPA (15/12/2022) | RTE | 2022 | https://www.services-rte.com/files/live/sites/services-rte/files/pdf/MUPPA/FAQ%20loi%20MUPPA%20au%2015122022.pdf | lu |
| Délibération n° 2022-289 (décret mesures d'urgence) | CRE | 2022 | https://www.cre.fr/fileadmin/Documents/Deliberations/import/221110_2022-289_Avis_projet_decret-arrete_mesures_urgence.pdf | lu |
| Compte rendu du CSPRT du 27/10/2022 | MTECT/DGPR | 2022 | https://www.ecologie.gouv.fr/sites/default/files/documents/5_CR_CSPRT_20221027_approuv_membres_avec_avis_textes.pdf | lu |
| Bilan de l'hiver 2022-2023 | RTE | 2023 | https://www.rte-france.com/actualites/bilan-hiver-2022-2023-coupures-electricite-evitees-grace-baisse-consommation | cité (résumé du communiqué) |
| Arrêté du 3/08/2018, rubrique 2910 (déclaration) | Ministère / AIDA-INERIS | 2018 | https://aida.ineris.fr/reglementation/arrete-030818-relatif-prescriptions-generales-applicables-installations-classees | lu |
| Directive (UE) 2015/2193 (MCP) | UE | 2015 | https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32015L2193 | cité (texte non ouvert) |
| Surveillance des marchés de gros 2025 (rapport n° 2026-07) | CRE | 2026 | copie locale `Thematic_analysis/Economie/Marches_electricite/bibliographie/CRE_2026_rapport-surveillance-marches-de-gros-2025.pdf` | lu |
| Délibération n° 2026-147 (TRVE, capacité) | CRE | 2026 | https://www.cre.fr/fileadmin/Documents/Deliberations/2026/260715_2026-147_TRVE.pdf | lu |
| Délibération n° 2025-216 (interruptibilité 2026) | CRE | 2025 | https://www.cre.fr/fileadmin/Documents/Deliberations/2025/250918_2025-216_Interruptibilite_AO_2026.pdf | lu |
| Délibération n° 2026-32 (ORO à gabarit) | CRE | 2026 | (PDF lu dans le dossier de travail ; URL cre.fr à reprendre) | lu |
| Les effacements de consommation d'électricité (S2026-0557) | Cour des comptes | 2026 | https://www.ccomptes.fr/sites/default/files/2026-08/20260826-S2026-0557-Effacement-de-consommation-electricite.pdf | lu le 07/11/2026 (fiche `flexibilite-payee/sources.md`) |
| Annual report on the Capacity Market 2025-26 | Ofgem | 2026 | https://www.ofgem.gov.uk/sites/default/files/2026-09/Annual-report-on-the-operation-of-the-capacity-market-in-2025-26.pdf | lu le 07/11/2026 (T-4 2029/30 : 27,10 £/kW/an ; DSR 2,6 GW déclassés) |
| Microsoft and EirGrid (grid-interactive UPS) | Eurelectric | 2026 | https://www.eurelectric.org/stories/microsoft-and-eirgrid-show-how-data-centre-assets-can-support-grid-flexibility-where-market-frameworks-enable-participation-without-compromising-operational-resilience/ | lu |
| Digital Realty case study | Enel X | s.d. | https://www.enelx.com/ie/en/resources/customer-success/digital-realty-case-study | lu |
| Google batteries St. Ghislain | Y. Sverdlik, Data Center Knowledge | 2020 | https://www.datacenterknowledge.com/hyperscalers/google-thinks-data-centers-armed-with-batteries-should-anchor-a-carbon-free-grid | lu |
| Saft BESS at Microsoft Swedish data centre | S. Mitchell, DataCentreNews UK | 2023 | https://datacentrenews.uk/story/saft-replaces-diesel-generator-with-bess-at-microsoft-s-swedish-data-centre | lu |
| Eaton UPS-as-a-Reserve trials Sweden | DCD | 2018 | https://www.datacenterdynamics.com/en/news/eaton-starts-trials-of-ups-as-a-reserve-service-in-sweden/ | cité (403) |

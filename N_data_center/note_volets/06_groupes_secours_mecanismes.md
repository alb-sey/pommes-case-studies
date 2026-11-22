# Groupes de secours des data centers et vente de flexibilité (France, Europe, États-Unis)

Recherche du 22/11/2026. [L] = lu dans la source ; [C] = lu chez une source secondaire qui cite une autre source ; [M] = mémoire non vérifiée ; [calcul] = dérivé ici.

## 1. Le parc de groupes de secours

Il n'existe aucun recensement, ni en France, ni en Irlande, ni aux États-Unis. Le Parlement irlandais juge ces groupes « difficiles » à chiffrer, faute de permis (Oireachtas 2024, p. 12) [L]. Ordres de grandeur :
- **France** : environ 2 GW dans les data centers, selon une estimation du GIMELEC faite avec les fabricants de groupes (GIMELEC 2022) [L].
- **États-Unis** : environ 55 GW en 2024, contre 20 GW en 2018. Ce n'est pas un inventaire mais une reconstitution, à partir des consommations, d'un taux d'utilisation, de la part du diesel et d'une redondance supposés. La Virginie a autorisé 27 GW de groupes fin 2025 (Casomar & Bangsund 2026, p. 2 et note 1) [L].
- **Irlande** : un seul campus Amazon demande 105 groupes diesel (The Register 2022) [L]. Plus de 800 groupes figurent dans les permis d'émission accordés aux data centers (TheJournal 2024) [L]. En comparaison, les unités d'effacement (DSU) du marché de capacité irlandais pèsent 604 MW en 2022 (EirGrid 2022, tab. 3.9) [L].
- **Pays-Bas** : environ 900 MW en Hollande-Septentrionale [C]. TenneT étudie leur emploi pour gérer la congestion, mais bute sur les permis (TenneT 2024) [L].

Le **combustible** est surtout le diesel, puis le gaz et l'HVO, un biocarburant de type gazole (Oireachtas 2024) [L]. Les **heures de marche** se limitent aux essais : aux États-Unis, un essai mensuel de 30 min et un essai annuel de 90 min. Les permis plafonnent la marche hors urgence vers 100 h/an, parfois à 20-50 h/an (Casomar & Bangsund 2026) [L]. En France, un groupe « secours » de la rubrique ICPE 2910 a un régime allégé s'il marche moins de 500 h/an (arrêté du 3/08/2018, point 1.4.1) [L]. La directive européenne MCP prévoit la même dérogation à 500 h/an en moyenne glissante [C].

**Coût et émissions.** Un groupe diesel émet 0,7 à 0,9 kgCO₂/kWh (Casomar & Bangsund 2026) [L]. L'étude E-CUBE pour la CRE retenait un coût variable de 240 €/MWh (€2013), sans coût fixe puisque le groupe existe déjà (CRE/E-CUBE 2013, p. 67) [L]. En 2026, avec 0,26 l/kWh et un gazole à 1,0-1,3 €/l HT [M], le carburant seul coûte 260 à 340 €/MWh [calcul]. Le CO₂ ajoute 50-70 €/MWh si le site relève du SEQE [M]. **Ordre de grandeur : 300-400 €/MWh.**

## 2. Quand le réseau appelle les groupes : exemples réels

- **France** : la loi « pouvoir d'achat » de 2022 (art. L. 321-17-2 du code de l'énergie) oblige les sites ayant plus de 1 MW de secours à offrir leur puissance libre sur le mécanisme d'ajustement les jours Ecowatt rouge (FAQ RTE 2022) [L]. Le décret limitait l'obligation à 300 h sur un an et la faisait primer sur les prescriptions ICPE 2910 et les plans de protection de l'atmosphère. La pénalité pouvait atteindre 3 à 5 % du chiffre d'affaires (CRE 2022-289) [L]. Au CSPRT, des membres ont dénoncé une pollution ajoutée en ville (CSPRT 2022, p. 12-13) [L]. **Le dispositif n'a jamais été activé** : l'hiver 2022-2023 s'est passé sans signal Ecowatt (RTE 2023) [C].
- **Irlande** : depuis 2021, les demandes de raccordement sont jugées notamment sur la production pilotable sur site, qui doit égaler la demande (CRU/21/124) [L]. Depuis décembre 2025, au-delà de 10 MVA, production ou stockage doivent couvrir la puissance de raccordement, être comptés à part et vendre sur le marché de gros (CRU/2025/236, p. 3) [L]. Microsoft a obtenu en 2023 une centrale gaz de 170 MW à Dublin, prévue pour 8 h/jour, malgré une opposition locale (Techerati 2023) [L].
- **Royaume-Uni** : les groupes de secours restent sous 50 h/an et sont exclus des marchés de flexibilité (Energy UK 2026, p. 5-6) [L]. Au-delà de 50 h/an, un groupe devient « specified generator », plafonné à 190 mg/Nm³ de NOx (EPR 2018) [C]. La participation passée de groupes de secours au STOR par des agrégateurs n'est rapportée que par la presse [M]. Equinix et Digital Realty ont seulement rempli leurs cuves à 90 % en 2022 (FT/Irish Times 2022) [L].
- **États-Unis** : l'EPA autorise depuis avril 2025 jusqu'à 50 h/an de marche rémunérée au service du réseau (EPA 2025) [L]. Au Texas, la loi SB 6 permet à ERCOT d'ordonner aux sites de plus de 75 MW de démarrer leurs groupes en situation d'urgence [C]. Pendant la canicule de juin 2025 en Virginie, des groupes ont tourné et des riverains se sont plaints (Loudoun Now, cité par Casomar & Bangsund) [C]. Microsoft San José : 224 groupes au gaz renouvelable de 0,45 MW, soit 99 MW, fournis par Enchanted Rock (Power Engineering 2022) [L].

## 3. Mécanismes ouverts à un gros consommateur en France

- **Mécanisme de capacité** : il est centralisé depuis l'hiver 2026-2027, avec RTE pour seul acheteur (CRE RS 2025, p. 109) [L]. La première enchère a fixé **28 183 €/MW**, avec un plafond de 15 000 €/MW par défaut pour l'existant (CRE 2026-147, p. 9-10) [L]. L'ancien mécanisme donnait 4 401 €/MW en 2026 et 27 094 €/MW en 2024 ; 3,5 GW d'effacement sont certifiés (CRE RS 2025, p. 110-111) [L].
- **Appels d'offres effacement** : 65 000 €/MW pour l'AOE 2024 ; 28 864 €/MW pour l'AOFD 2025, réservé au décarboné (Cour des comptes 2026, annexe 7) [L].
- **NEBEF et ajustement** : les effacements certifiés tournent 5 à 167 h/an en équivalent pleine puissance (Cour des comptes 2026, p. 61-62) [L]. Ils font 0,2 % des volumes du mécanisme d'ajustement (CRE RS 2025, p. 106) [L].
- **Réserves (2025)** : FCR à 42 €/MW par bloc de 4 h, soit environ 92 k€/MW/an [calcul], avec un parc de batteries qui fait de la France un pays exportateur (CRE RS 2025, p. 100) [L]. La capacité aFRR s'est payée de 25 à 96 €/MW/h selon le mois (p. 101) [L]. Un site derrière le compteur passe par une entité agrégée [M].
- **Interruptibilité** : au moins 10 MW, activation en moins de 5 s, 10 activations par an au plus ; offre plafonnée à 85 000 €/MW, volume à 1 200 MW (CRE 2025-216) [L]. 530 MW étaient contractés en 2023 (Cour des comptes 2026, p. 58) [L].
- **TURPE 7 HTB** : en HTB2 longue utilisation, la puissance en pointe coûte 11,28 €/kW/an. Aucun abattement n'existe pour une consommation flexible (délibérations de la CRE sur le TURPE 7 HTB, lues dans une note de travail ; source primaire à relire) [C].
- **Comparaison** : au Royaume-Uni, la capacité s'est payée 27,10 £/kW/an au T-4 2029/30, et l'effacement y pèse 2,6 GW déclassés (Ofgem 2026) [L].

## 4. Des batteries à la place des diesels

- **Google, Saint-Ghislain (Belgique)** : depuis 2020, des batteries remplacent le diesel pour 3 MW de charge informatique et règlent la fréquence pour le gestionnaire de réseau Elia (Data Center Knowledge 2020) [L].
- **Microsoft, Suède** : depuis juin 2023, 4 groupes Saft de 3 MW (12 MW) assurent 80 min d'autonomie, soit 16 MWh (DataCentreNews 2023 ; calcul) [L]. Le chiffre de 24 MW qui circule est faux.
- **Microsoft et Digital Realty, Irlande** : des onduleurs vendent une réponse rapide en fréquence (FFR) au marché DS3 d'EirGrid via l'agrégateur Enel X. Une réponse en moins de 150 ms est payée trois fois le tarif de base ; aucune puissance ni aucun revenu n'est publié (Eurelectric 2026 ; Enel X) [L].
- **Pays nordiques** : des onduleurs ont été testés sur la réserve FCR-D (Eaton, Fortum) ; un revenu d'environ 50 k€/MW/an est avancé [C].

**Pour le cas d'étude** [calcul] : 100 MW de groupes certifiés au mécanisme de capacité rapportent 1,5 à 2,8 M€/an. Ces groupes coûtent 300-400 €/MWh à faire tourner, avec quelques dizaines d'heures permises par an. La FCR sur batteries rapporte plus par MW, environ 92 k€/MW/an.

## Sources

Statut : **lu** = vérifié sur la page ou dans le PDF le 22/11/2026, sauf autre date indiquée ; **cité** = chiffre repris d'une source secondaire ou d'un extrait de recherche, page primaire non ouverte ; **mémoire** = non vérifié.

| Titre | Auteur | Année | URL | Statut |
|---|---|---|---|---|
| Plan de sobriété & data centers : propositions du GIMELEC | GIMELEC | 2022 | https://gimelec.fr/wp-content/uploads/2022/10/Sobriete-et-data-centers-propositions-du-GIMELEC-vf-1.pdf | lu |
| Diesel Generators at Data Centers: Status, Impacts, and Protective Practices | C. Casomar, J. Bangsund (Better Data Center Project) | 2026 | https://betterdatacenterproject.com/wp-content/uploads/2026/03/Diesel-Generators-at-Data-Centers-Status-Impacts-and-Protective-Practices.pdf | lu |
| Data centres and energy (L&RS Spotlight n° 2 de 2024) | K. Walsh, Oireachtas | 2024 | https://data.oireachtas.ie/ie/oireachtas/libraryResearch/2024/2024-07-23_spotlight-data-centres-and-energy_en.pdf | lu |
| All-Island Generation Capacity Statement 2022-2031 | EirGrid & SONI | 2022 | https://www.eirgrid.ie/sites/default/files/publications/EirGrid_SONI_Ireland_Capacity_Outlook_2022-2031.pdf | lu |
| CRU/21/124, Direction on data centre grid connection processing | CRU | 2021 | https://cruie-live-96ca64acab2247eca8a850a7e54b-5b34f62.divio-media.com/documents/CRU21124-CRU-Direction-to-the-System-Operators-related-to-Data-Centre-grid-connection-.pdf | lu |
| CRU/2025/236, Large Energy Users Connection Policy | CRU | 2025 | https://cruie-live-96ca64acab2247eca8a850a7e54b-5b34f62.divio-media.com/documents/CRU2025236_Large_Energy_User_connection_policy_decision_paper.pdf | lu |
| Ireland's data centres turning to fossil fuels | C. O'Carroll, TheJournal.ie | 2024 | https://www.thejournal.ie/investigates-data-centres-6554698-Nov2024/ | lu |
| AWS buys 100 diesel generators for its Irish datacenters | D. Robinson, The Register | 2022 | https://www.theregister.com/2022/10/24/aws_irish_datacenter_diesel/ | lu (674 MW : cité ailleurs, absent de l'article) |
| Data centres ready back-up generators in case of blackouts | A. Gross, H. Dempsey (FT, repris par l'Irish Times) | 2022 | https://www.irishtimes.com/business/2022/08/26/data-centres-ready-back-up-generators-in-case-of-blackouts/ | lu |
| Microsoft wins approval for gas power plant in Dublin | Techerati | 2023 | https://www.techerati.com/news-hub/microsoft-gas-power-plant-for-dublin-data-centre-approved/ | lu |
| Update congestiemanagementonderzoeken | TenneT | 2024 | https://magazines.tennet.eu/nieuwsbrief-netcongestie-oktober-2024/update-congestiemanagementonderzoeken | lu (les 900 MW viennent de la presse néerlandaise : cité) |
| Response: Risks and opportunities to the sustainability of data centres in the UK | Energy UK | 2026 | https://www.energy-uk.org.uk/wp-content/uploads/2026/04/Energy-UK-response-to-Risks-and-opportunities-to-the-sustainability-of-data-centres-in-the-UK-1-April-2026.pdf | lu |
| Environmental Permitting (Amendment) Regulations 2018 (specified generators) | UK Government | 2018 | https://www.legislation.gov.uk/ukdsi/2018/9780111163023/regulation/16 | cité |
| EPA Issues Clarification to Help Power Data Centers | US EPA | 2025 | https://www.epa.gov/newsreleases/epa-issues-clarification-help-power-data-centers-ensure-us-ai-capital-world | lu |
| Texas Senate Bill 6 expands oversight over large loads | McGuireWoods | 2025 | https://www.mcguirewoods.com/client-resources/alerts/2025/7/texas-senate-bill-6-significantly-expands-regulatory-oversight-over-large-loads-in-ercot/ | cité |
| RNG-fueled microgrid to back up Microsoft data center in California | K. Clark, Power Engineering | 2022 | https://www.power-eng.com/onsite-power/microgrids/rng-fueled-microgrid-to-back-up-microsoft-data-center-in-california/ | lu |
| Microsoft to use microgrid, biofuel for backup power in San Jose | R. Miller, Data Center Frontier | 2022 | https://www.datacenterfrontier.com/energy/article/11427308/microsoft-to-use-microgrid-biofuel-for-backup-power-at-new-san-jose-data-center | lu |
| Étude des avantages que l'effacement procure à la collectivité (annexe 4) | E-CUBE Strategy Consultants pour la CRE | 2013 | https://www.cre.fr/fileadmin/Documents/Deliberations/import/130724-Annexe4-AvantagesEffacementCollectivite.pdf | lu |
| FAQ loi MUPPA (mise à jour du 15/12/2022) | RTE | 2022 | https://www.services-rte.com/files/live/sites/services-rte/files/pdf/MUPPA/FAQ%20loi%20MUPPA%20au%2015122022.pdf | lu |
| Délibération n° 2022-289 (projet de décret sur les mesures d'urgence) | CRE | 2022 | https://www.cre.fr/fileadmin/Documents/Deliberations/import/221110_2022-289_Avis_projet_decret-arrete_mesures_urgence.pdf | lu |
| Compte rendu du CSPRT du 27/10/2022 | MTECT, DGPR | 2022 | https://www.ecologie.gouv.fr/sites/default/files/documents/5_CR_CSPRT_20221027_approuv_membres_avec_avis_textes.pdf | lu |
| Bilan de l'hiver 2022-2023 | RTE | 2023 | https://www.rte-france.com/actualites/bilan-hiver-2022-2023-coupures-electricite-evitees-grace-baisse-consommation | cité (extrait de recherche) |
| Arrêté du 3/08/2018, rubrique 2910, régime de la déclaration | Ministère de la transition écologique (texte consolidé AIDA-INERIS) | 2018 | https://aida.ineris.fr/reglementation/arrete-030818-relatif-prescriptions-generales-applicables-installations-classees | lu |
| Directive (UE) 2015/2193 (installations de combustion moyennes) | UE | 2015 | https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32015L2193 | cité (texte non ouvert) |
| Surveillance des marchés de gros de l'électricité et du gaz en 2025 (rapport n° 2026-07) | CRE | 2026 | copie locale (archive non publiée) | lu |
| Délibération n° 2026-147 (TRVE, nouveau mécanisme de capacité) | CRE | 2026 | https://www.cre.fr/fileadmin/Documents/Deliberations/2026/260715_2026-147_TRVE.pdf | lu |
| Délibération n° 2025-216 (appel d'offres interruptibilité 2026) | CRE | 2025 | https://www.cre.fr/fileadmin/Documents/Deliberations/2025/250918_2025-216_Interruptibilite_AO_2026.pdf | lu |
| Les effacements de consommation d'électricité (S2026-0557) | Cour des comptes | 2026 | https://www.ccomptes.fr/sites/default/files/2026-08/20260826-S2026-0557-Effacement-de-consommation-electricite.pdf | lu le 07/11/2026 |
| Annual report on the operation of the Capacity Market 2025-26 | Ofgem | 2026 | https://www.ofgem.gov.uk/sites/default/files/2026-09/Annual-report-on-the-operation-of-the-capacity-market-in-2025-26.pdf | lu le 07/11/2026 |
| Microsoft and EirGrid show how data centre assets can support grid flexibility | Eurelectric | 2026 | https://www.eurelectric.org/stories/microsoft-and-eirgrid-show-how-data-centre-assets-can-support-grid-flexibility-where-market-frameworks-enable-participation-without-compromising-operational-resilience/ | lu |
| Digital Realty case study | Enel X | s.d. | https://www.enelx.com/ie/en/resources/customer-success/digital-realty-case-study | lu |
| Google: batteries good enough to replace data center generators | Y. Sverdlik, Data Center Knowledge | 2020 | https://www.datacenterknowledge.com/hyperscalers/google-thinks-data-centers-armed-with-batteries-should-anchor-a-carbon-free-grid | lu |
| Saft replaces diesel generator with BESS at Microsoft's Swedish data centre | S. Mitchell, DataCentreNews UK | 2023 | https://datacentrenews.uk/story/saft-replaces-diesel-generator-with-bess-at-microsoft-s-swedish-data-centre | lu |
| Eaton starts trials of UPS-as-a-Reserve service in Sweden | DCD | 2018 | https://www.datacenterdynamics.com/en/news/eaton-starts-trials-of-ups-as-a-reserve-service-in-sweden/ | cité (page bloquée, erreur 403) |

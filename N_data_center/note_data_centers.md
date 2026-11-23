# Les data centers et le système électrique — note de fond du cas N (22/11/2026, sources relues le 23/11/2026)

Note de fond du cas N (`README.md`, `card.yaml`), et plus largement de ce que le cours dit des data centers.
Elle rassemble six volets de recherche documentaire menés le 22/11/2026, relus et recoupés ici. Les volets complets,
avec leurs listes de sources et le statut de chaque chiffre, sont dans `note_volets/` (01 à 06). Les PDF consultés
sont gardés dans une archive locale, non publiée (droits d'auteur) ; leurs adresses sont dans les listes de sources.

**Convention.** Un chiffre est **lu** quand il a été lu sur la page ou dans le PDF cité ce jour-là ; **cité** quand
il vient d'une source secondaire qui cite le document primaire, non ouvert ; **mémoire** quand il n'est pas vérifié.
Sauf mention, les chiffres ci-dessous sont lus. Dans `hypotheses.yaml`, « lu » devient `vérifié`, « cité » `repris`.

## En six constats

1. **Le data center est une charge plate, mais pas à sa puissance raccordée.** Le parc mondial tourne à environ la
   moitié de sa capacité installée (facteur de charge 49 %, 53 % chez les hyperscalers) ; en France, les sites
   raccordés depuis deux ou trois ans n'utilisent que 20 % de la puissance qu'ils ont demandée. L'écart entre
   puissance réservée et énergie consommée est le premier paramètre du cas.
2. **Le vrai goulot est le raccordement, pas l'énergie.** Monde : 1,5 % de l'électricité en 2024, environ 3 % en
   2030. France : environ 10 TWh aujourd'hui, 21 à 32 TWh en 2035 selon RTE, soit autant que l'électrolyse ou les
   voitures électriques. Mais 18 GW de demandes signées chez RTE en mai 2026, contre 5 GW fin 2024, et des files de
   35 GW aux Pays-Bas, 125 GW en Grande-Bretagne, 270 GW en Allemagne, 474 GW au Texas, toutes gonflées de projets
   spéculatifs. Partout, la réforme est la même : « premier prêt, premier servi ».
3. **L'Irlande a fait de la puissance pilotable apportée par le client la condition du raccordement.** Depuis
   décembre 2025, un data center de 10 MVA ou plus doit installer sur site ou à proximité électrique une production
   ou un stockage pilotable égal à sa puissance d'import, compté séparément et vendu sur le marché de gros. L'exemple
   de la CRU : 30 MVA de data center, 31,2 MW de turbine à gaz.
4. **Le Texas rend la puissance raccordée mobilisable par la loi.** La loi SB 6 de 2025 oblige les charges de 75 MW
   ou plus à déclarer leurs groupes de secours, à pouvoir être délestées à distance, et autorise ERCOT, une fois les
   marchés épuisés, à leur ordonner de démarrer leurs groupes ou de s'effacer. Dans les faits, la flexibilité
   d'ERCOT vient aujourd'hui des mineurs de bitcoin, pas des data centers.
5. **La flexibilité du calcul est réelle mais petite, et c'est la profondeur qui compte.** L'étude de Duke (2025)
   dit que 76 à 126 GW de charges nouvelles tiennent dans le réseau américain si elles acceptent une limitation sur
   0,25 à 1 % de leur énergie annuelle, par épisodes d'environ deux heures. Mais l'EPRI (2026) montre que le système
   demande alors souvent 90 à 100 % d'effacement pendant au moins une heure : il faut pouvoir se déconnecter ou se
   secourir entièrement. Le décalage des tâches ne libère que 1 à 2 % de la puissance d'un campus chez Google ; les
   essais de bridage GPU portent sur 0,1 à 0,2 MW.
6. **Les groupes de secours sont la seule flexibilité profonde, et personne ne veut qu'ils tournent.** Installés à
   120 à 200 % de la pointe du site, diesel pour l'essentiel, limités à 500 h/an en Europe (régime allégé de la
   directive MCP et de la rubrique ICPE 2910) et à 50 h/an hors urgence aux États-Unis, à 300-400 €/MWh et 0,7 à
   0,9 kg CO₂/kWh. La France a voulu les réquisitionner les jours Ecowatt rouge en 2022 et ne l'a jamais fait ;
   l'Irlande en a fait une obligation ; le Royaume-Uni les exclut des marchés de flexibilité. Les batteries les
   remplacent peu à peu et, elles, vendent de la réserve primaire.

## 1. Ce qu'est un data center : types, tailles, anatomie électrique

**Trois familles et un quatrième objet.** L'AIE distingue les centres d'entreprise (28 % de la capacité mondiale,
85 % en 2005), la colocation (36 %) et les hyperscalers (37 %, 10 % en 2010) ; l'edge porte 4 à 5 % des charges IT
(AIE, *Energy and AI*, 2025 ; Uptime 2025). S'y ajoutent les campus IA au gigawatt : Stargate Abilene, 1,2 GW prévus
dont 0,3 GW en service en avril 2026, en partie alimenté au gaz sur site ; Meta Hyperion, « jusqu'à 5 GW » ; xAI
Colossus 2, environ 946 MW IT (Epoch AI, 2026). Le NERC sépare les sites d'entraînement (charge oscillante, parfois
sans onduleur pour l'IT), d'inférence et les centres traditionnels, souvent sous 30 MW (NERC, livre blanc 2025).

**Tailles.** 10 à 25 MW pour un centre conventionnel, au moins 100 MW pour un hyperscale IA, environ 2 GW pour le
plus grand en construction, 5 GW pour le plus grand annoncé (AIE 2025). Aux États-Unis, un nouveau centre faisait 15 MW
en moyenne en 2010-2015 et plus de 65 MW en 2025 (Gardner Institute, 2026). Le record de puissance IT d'un centre IA
double tous les dix mois : 237 MW en août 2024, 946 MW en juin 2026 (Epoch AI). **Attention au périmètre** : en
2024, le monde comptait 68 GW de capacité IT pour 97 GW de capacité totale (AIE, tab. A.1) ; un « 1 GW » annoncé
désigne l'une ou l'autre.

**PUE et répartition.** Moyenne Uptime : 1,54 en 2025, 1,52 en 2026, sans progrès depuis 2019 (2,50 en 2007). Par
famille (AIE, 2024) : 1,14 hyperscale, 1,53 colocation, 1,92 entreprise. Serveurs environ 60 %, stockage 5 %, réseau
jusqu'à 5 %, refroidissement de 7 % (hyperscale) à plus de 30 % (entreprise). Une baie moyenne tire 11 kW en 2026 ;
une baie GB200 NVL72 tire 132 kW, dont 115 refroidis par liquide (HPE).

**Facteur de charge.** Consommation rapportée à la capacité installée : 49 % pour le parc mondial, 53 % pour les
hyperscalers (AIE, tab. A.1). Les serveurs accélérés, eux, tournent à environ 90 %, et l'AIE retient 84 % pour un
entraînement. Aucune source primaire n'a été trouvée sur l'écart jour/nuit d'un centre classique : pour le cas, la
charge plate reste l'hypothèse de référence, le facteur de charge étant un paramètre.

**Le profil d'un site d'entraînement IA.** Sur un bloc de 50 MW, le NERC a mesuré une rampe de 1,9 p.u./s pendant
250 ms ; un autre site est passé de 450 à 40 MW en 36 s. La cause est l'alternance synchrone calcul/communication sur
des dizaines de milliers de GPU (Choukse et al., Microsoft-OpenAI-NVIDIA, 2025 ; résumé lu seulement). Le
10/07/2024, environ 1 500 MW de data centers ont basculé d'un coup sur leur secours après un défaut 230 kV en
Virginie, dont 1 260 MW absents pendant des heures (NERC, revue d'incident, janvier 2025). C'est le seul endroit où
la question de la « stabilité » a un contenu documenté : une perte de charge brutale, pas une perte de production.
POMMES ne la voit pas ; la dire comme telle.

**Secours.** Onduleurs : quelques minutes à une heure, le temps de démarrer les groupes ; Microsoft parle d'environ
30 s à combler. Groupes : pour 100 MW de pointe, 120 à 200 MW de diesel ; un campus de Loudoun d'environ 360 MW en 2N
compte 245 groupes pour 715 MW ; unités de 2 à 4 MW ; au moins 12 h de carburant sur site (Casomar & Bangsund, 2026).
La Virginie avait autorisé 27 GW de groupes fin 2025. Microsoft vise la fin de sa dépendance au diesel en 2030 ;
Google remplace un groupe par des batteries à Saint-Ghislain et estimait en 2020 le parc mondial de groupes de data
centers à plus de 20 GW.

**Coûts.** Clos-couvert et équipements hors IT : 11,3 M$/MW en 2026 (7,7 en 2020 ; JLL), jusqu'à 25 M$/MW de plus
pour l'aménagement IA ; coût complet américain 17,6 M$/MW (Cushman & Wakefield). Serveurs accélérés : jusqu'à
30 000 $/kW (AIE). Pour un site IA de 1 GW, l'énergie ne pèse que 7 % du coût annualisé (Epoch AI, fait vérifié du
coffre). Une heure d'arrêt d'un tel site vaut environ 1 M$ (calcul d'après Epoch). En 2026, 71 % des pannes graves ont
coûté au moins 100 k$, l'électricité étant en cause dans 56 % des cas (Uptime 2026). Décaler une charge IA en
surdimensionnant les serveurs coûte environ 700 $/MWh décalé (AIE, encadré 2.9). Pour un centre classique, aucune part
primaire vérifiée de l'électricité dans les coûts d'exploitation (les blogs disent 40 à 60 %, non retenus).

## 2. Croissance et consommation

| Périmètre | Année | TWh | Puissance | Source |
|---|---|---|---|---|
| Monde | 2024 | 415 (1,5 %) | ≈ 47 GW moyens | AIE 2025 |
| Monde | 2025 | 485 (+17 %) | | AIE 2026 |
| Monde | 2030 | 945-950 (≈ 3 %) | | AIE 2025, 2026 |
| Monde | 2035 | 700 à 1 700 (central ≈ 1 200) | | AIE 2025 |
| États-Unis | 2023 / 2028 | 176 / 325-580 | 106 GW en 2035 (BNEF, cité) | LBNL 2024 (communiqué DOE) |
| UE-27 | 2024 / 2030 | 68 / 114 | | COM(2026) 500 |
| Europe élargie | 2024 / 2030 / 2035 | 87 / ≥ 134 / 199-254 | 12,7 GW IT (10 500 sites) | ENTSO-E, mai 2026 |
| Europe (Ember) | 2024 / 2030 / 2035 | 96 / 168 / 236 | | Ember 2025 |
| Irlande | 2025 | 7,7 (23 % de l'électricité comptée) | | CSO, juillet 2026 |
| France, sites dédiés | 2024 / 2030 / 2035 | 4-5 / 10-15 / 21-32 | 18 GW réservés (mai 2026) | RTE BP 2025 ; RTE 2026 |
| France, tous sites | ≈ 2025 | ≈ 10 (2 %) | 0,8 GW sur le réseau RTE (8 sites) | RTE 2026 |

**Monde.** Les États-Unis pèsent 45 % de la consommation, la Chine 25 %, l'Europe 15 % ; la croissance est de 12 %/an
depuis 2017. Les data centers ne font qu'un dixième de la croissance mondiale de la demande d'ici 2030, moins que
l'industrie, la climatisation ou les VE (AIE 2025). La part de l'IA (5 à 15 % aujourd'hui, 35 à 50 % en 2030) est
reprise de la fiche `ai-energy` du coffre, non revérifiée ce jour.

**La controverse des projections.** En 1999, Huber et Mills attribuaient 8 % de l'électricité américaine à l'Internet,
d'un ordre de grandeur trop (Koomey, cité). Le pire scénario d'Andrae et Edler (2015) donnait jusqu'à 51 % de
l'électricité mondiale au numérique en 2030. Masanet et al. (*Science*, 2020) ont recalé : 205 TWh en 2018, +6 %
seulement depuis 2010 pour +550 % d'instances de calcul. Cette fois, la croissance mesurée est déjà rapide (+17 % en
2025) et les racks IA concentrent la puissance ; mais les files d'attente gonflent les prévisions (Grid Strategies
ramène les 90 GW annoncés par les utilities américaines pour 2030 à environ 65 GW, cité), et l'AIE estime que 20 % des
projets risquent d'être retardés par le réseau. À dire en cours : la série historique est courte, les
projections ont déjà été fausses dans les deux sens.

**Europe.** Trois périmètres qui ne se comparent pas (UE-27, Europe élargie, Europe d'Ember). La part européenne de la
capacité mondiale est tombée de plus de 25 % en 2015 à 15 % en 2024. L'article 12 de la directive efficacité
énergétique oblige les sites de 500 kW IT ou plus à déclarer leurs données dans une base européenne ; au premier tour,
770 sites ont déclaré, soit 36 % des sites concernés, PUE moyen 1,36 (COM(2026) 500). Parts nationales 2024 : France
2 %, Allemagne et Royaume-Uni 4 %, Pays-Bas 7 %, Irlande 19 % ; à l'échelle des villes, 33 à 42 % à Amsterdam,
Londres et Francfort, près de 80 % à Dublin (Ember 2025).

**France.** Le chiffre dépend du périmètre : moins de 1 TWh pour les sites raccordés à RTE, 4 à 5 TWh pour les sites
dédiés, 5 à 10 TWh avec les centres internes aux entreprises (RTE, BP 2025, § 2.5) ; « environ 10 TWh, 2 % » sur la
page de RTE mise à jour en juin 2026 ; 2,4 TWh en 2023 pour 150 sites de colocation (Arcep 2025). Projections du BP
2025 pour les sites dédiés : 15 TWh en 2030 et 32 TWh en 2035 en trajectoire rapide, 10 et 21 en trajectoire lente,
avec deux hypothèses à retenir pour le cas : 60 % des projets dotés d'une proposition technique et financière se
réalisent (4,3 GW), et ils utilisent 20 % de leur puissance de raccordement en 2030. Annonces : 109 Md€ et 35 sites
au sommet IA du 10/02/2025, 93 Md€ à Choose France 2026 dont 45 Md€ de SoftBank dans les Hauts-de-France.

**Repères RTE 2035, trajectoire rapide / lente** : consommation totale 580 / 505 TWh (447 en 2024) ; data centers 32 /
21 ; électrolyse 42 / 15 ; VE légers ≈ 35 / 23. Les data centers pèseraient donc 4 à 5,5 % du total, autant que
l'électrolyse ou les VE légers. Ordre de grandeur à montrer : 18 GW réservés à 90 % d'utilisation feraient 140 TWh,
contre 30 TWh projetés.

## 3. Le raccordement : puissances demandées, files d'attente, urgence

**France : une file surtout contractuelle.** En mai 2026, RTE comptait près de 18 GW de demandes signées pour environ
80 projets de data centers, contre 5 GW fin 2024, dont 7 GW en Île-de-France et 6 GW dans les Hauts-de-France ; les
sites raccordés depuis deux ou trois ans consomment 20 % de leur puissance demandée, et il faut 10 à 15 ans pour
atteindre 80 % (RTE, page « data centers en chiffres clés », 2026). Tous secteurs confondus, plus de 30 GW étaient
réservés en novembre 2025 ; RTE juge son système « à bout de souffle », avec des offres aux délais « non compatibles »
et « souvent accompagnées de fortes limitations au soutirage », alors que le réseau « n'est physiquement pas saturé
dans la plupart des zones » (consultation RTE, janvier 2026). La réforme : un contrat de capacité séparé, conditionné
à un jalon (permis ou achat du matériel) au plus tard 3 ans après la PTF, et le « premier prêt, premier servi » avant
fin 2026 (annoncé le 3/07/2026, présenté par la ministre le 9/11/2026). Une procédure accélérée raccorde en 3 à 4
ans, sans limitation, des sites 400 kV désignés par l'État, contre une garantie de 10 % du coût d'extension et une
« part capacitaire » (CRE 2025-120) ; quatre sites sur cinq sont attribués. La loi n° 2026-403 du 26 mai 2026 (et non
2025), article 35 (JO du 27/05/2026, lu le 23/11/2026) : un centre de données peut être qualifié par décret de projet
d'intérêt national majeur (PINM) au vu de son envergure (investissement, puissance installée, écosystèmes domestiques),
avec une dérogation aux règles de hauteur du PLU, et ses ouvrages de raccordement relèvent du régime accéléré de la loi
APER (art. 27-28, non relus) ; l'autorité peut refuser le permis de construire d'un centre de données situé sur un
territoire en tension structurelle sur la ressource en eau. Le V permet au ministre de demander à RTE de **réserver une
capacité de raccordement** pour des projets industriels et numériques fortement consommateurs (pas seulement des data
centers, sans condition de PINM) ; le demandeur peut payer une contribution couvrant « par anticipation » le coût des
mesures d'exploitation (redispatching) qui lui garantissent de soutirer **sans limitation de puissance** : le prix de la
fermeté, comme la part capacitaire de la procédure accélérée. Les principes de calcul sont approuvés par la CRE ; le IV
a été censuré par le Conseil constitutionnel. Enedis n'offre aux consommateurs qu'une limitation temporaire du
soutirage, sans contrepartie financière, en attendant la fin des travaux (procédure Enedis-NMO-RAC_005E v2, § 9, p. 41,
lue) ; son offre « à modulation de puissance » est réservée aux producteurs HTA. Les offres de raccordement optimisées
« à gabarit » de RTE (CRE 2026-32) visent le stockage, pas encore la consommation ; leur gabarit est calendaire (7-13 h
et 17-21 h de novembre à mars, ≈ 1 510 h, calculé ; DTR art. 5.1.4 non relue), bien loin des 85 à 366 heures de forte
demande résiduelle d'un raccordement « à la Duke ».

**Ce que coûte le renforcement évité.** Le client paie l'essentiel de ses ouvrages propres (l'extension) ; le
renforcement du réseau amont est payé par le TURPE, sauf dans une zone de mutualisation, où la CRE fixe une quote-part
par MW de puissance raccordée : 60,00 k€/MW à Dunkerque (délibération 2026-21, p. 6), 110 k€/MW au Havre – Port-Jérôme
(2025-255, p. 7), 132,2 k€/MW à Plan de Campagne (2025-274, p. 6-7), avant réfaction (lus). C'est le seul prix public
français d'un renforcement amont par MW de consommation nouvelle : un raccordement flexible évite surtout cela, pas
l'extension. Le coût complet, extension comprise, est de l'ordre de 300 à 340 k€/MW (SDDR 2025, fiche 5, p. 3 :
7,2 Md€ pour 21 GW de droits signés ; calculé, grossier). La procédure accélérée facture une « part capacitaire » de 20,
30 ou 40 k€/MW/an selon la complexité des renforcements, prix du redispatching qui garantit un soutirage ferme pendant
l'attente des travaux (CRE 2025-166, p. 3-4, lu) : rapportée à l'année, elle vaut 2,5 à 5 fois l'annuité de 100 k€/MW.
Un raccordement flexible vaut donc d'abord pendant l'attente, beaucoup moins une fois le réseau renforcé.

**Pays-Bas.** Moratoire d'Amsterdam et Haarlemmermeer en 2019, levé en 2020 avec des zones dédiées (cité). Fin 2025,
TenneT comptait 210 demandes de soutirage pour 35 GW et proposait à près de 50 clients un droit de transport limité
dans le temps ; mi-2026, 769 contrats flexibles représentaient 4,4 GW (Netbeheer Nederland, avril 2026). Depuis le
1/04/2025, un droit de transport garanti au moins 85 % des heures s'obtient contre un tarif réduit (ACM, 2024).

**Allemagne.** 270 GW de demandes chez les quatre gestionnaires de transport, classées par maturité depuis le
1/04/2026 (communiqué du 5/02/2026). À Francfort, Syna ne promettrait rien avant « au-delà de 2032 » (cité). La loi
EnEfG impose un PUE ≤ 1,2 aux sites neufs (2026), 10 à 20 % de chaleur réutilisée et 100 % d'électricité renouvelable
en 2027. Un contrat flexible type autorise jusqu'à 1 000 h/an de réduction (cité).

**Royaume-Uni.** En 2022, les data centers avaient absorbé la capacité de l'ouest de Londres « pour le reste de la
décennie », retardant aussi les logements (GLA, 2022). La file de soutirage est passée de 41 à 125 GW entre novembre
2024 et juin 2025, dont environ 80 GW de data centers ; Ofgem compte 315 projets pour 73 GW et propose, au-dessus de 40 MW, des frais
d'engagement de 237 500 à 712 500 £/MW remboursés à la mise sous tension : une caution contre la spéculation, pas un
coût de réseau (consultation *Curate*, 29/07/2026, p. 13 et 24, lue).

**Danemark, Norvège, Espagne.** Pause danoise en mars 2026 : 60 GW demandés, dont 14 de data centers, pour une pointe
de 7 GW. Gel norvégien jusqu'au 1/08/2027 : 18 GW demandés pour une pointe de 25 GW. Aragon : 2,2 GW de projets.

**L'urgence : « time to power ».** L'attente va de 2 à 10 ans dans l'UE et de 7 à 10 ans dans les hubs de Francfort,
Londres, Amsterdam, Paris et Dublin (AIE, commentaire du 16/11/2025) ; Ember cite des cas jusqu'à 13 ans et estime
qu'un raccordement non ferme ramènerait l'attente à environ un an. Environ 20 % des data centers européens ont
désormais une alimentation derrière le compteur, contre 5 à 10 % dix-huit mois plus tôt (McKinsey, cité). Le délai
d'accès à la puissance est devenu le critère de localisation : c'est ce qui donne sa valeur à la question 2 du cas,
« combien de MW de raccordement peut-on céder, contre quoi ».

## 4. La règle irlandaise

**Le poids.** Les data centers ont consommé 22 % de l'électricité comptée en Irlande en 2024 et 23 % en 2025
(7 663 GWh), contre 5 % en 2015 (CSO, juillet 2026). 97 % des sites sont à Dublin, et la CRU leur attribue environ
50 % de la consommation de Dublin et du Meath (CRU, 2025). Fin 2021, plus de 1 800 MVA de puissance d'import étaient
sous contrat et jusqu'à 2 000 MVA demandés en plus, pour une pointe nationale d'environ 5 500 MVA (CRU/21/124, p. 17).
H. Daly (UCC) relève que les data centers ont absorbé tout l'éolien ajouté entre 2017 et 2023.

**2021, CRU/21/124 (23/11/2021) : pas de moratoire, mais quatre critères.** La CRU écarte le moratoire et ordonne à
EirGrid et à ESB Networks d'examiner chaque demande de raccordement de data center, dossiers en cours compris, selon
quatre critères non hiérarchisés : la localisation, en zone contrainte ou non (la grande région de Dublin l'est) ; une
production pilotable ou un stockage sur site au moins égal à la demande ; la capacité à réduire sa consommation à la
demande du gestionnaire grâce à ces moyens ; la capacité à s'effacer. Si aucune offre n'est compatible avec le
réseau, la demande s'éteint. La CRU s'attend à du gaz, sur des machines convertibles au biométhane ou à l'hydrogène,
et renvoie les unités de plus de 10 MW au marché de capacité. En janvier 2022, EirGrid annonce qu'il ne raccordera
plus de data centers dans la grande région de Dublin « pour l'avenir prévisible » ; l'échéance « 2028 » qui circule
vient de la presse, aucun texte d'EirGrid ne la fixe.

**2025, CRU/2025/236 (12/12/2025) : apportez votre centrale.** Décision finale de la consultation « Large Energy
Users », elle ne vise en fait que les data centers :

- sous 1 MVA, seule compte la localisation ;
- de 1 à 10 MVA, un autoproducteur couvrant 100 % de la puissance d'import en puissance déclassée, qui vend sur le
  marché de gros ;
- à partir de 10 MVA, une production pilotable ou un stockage sur site ou à proximité électrique (même nœud de
  préférence), égal à la puissance d'import déclassée, raccordé et compté séparément, qui vend sur le marché ; sans ces
  moyens, le site ne peut pas monter à sa pleine puissance ; en échange, il est dispensé de l'effacement obligatoire ;
- dès 1 MVA, au moins 80 % de la consommation annuelle couverte par de l'électricité renouvelable additionnelle
  produite en Irlande, dans les 6 ans ; cette part réduit l'obligation pilotable, en puissance déclassée.

L'exemple de la CRU (p. 63-64) : un site de 30 MVA utilisé à 80 % consomme 210 GWh/an et doit apporter 34,8 MW
pilotables ; les 54,9 MW éoliens qui couvrent 80 % de sa consommation n'en valent que 3,1 déclassés ; restent 31,2 MW
de turbine à gaz. La CRU juge n'avoir aucune base légale pour imposer un abattement des émissions et ne décide rien
sur le gaz, renvoyé à un produit de capacité gazière interruptible avec Gas Networks Ireland, qui ne signe plus de
raccordement de data center depuis juillet 2022 (onze sous contrat, 2 100 MW de charge horaire maximale). Les
gestionnaires anticipent 5,8 GW de demande supplémentaire. Microsoft a obtenu en 2023 une centrale gaz de 170 MW à
Dublin, prévue pour 8 h/jour ; Pure DC a mis en service un site d'environ 110 MW alimenté par des moteurs à gaz,
faute de raccordement. Le marché de capacité irlandais compte 604 MW d'unités d'effacement en 2022 (EirGrid).

**Pour le cas.** La règle irlandaise est une variante réglementaire propre : « le site doit porter une capacité
pilotable égale à sa puissance d'import, vendue sur le marché ». Dans l'étage site, c'est une contrainte
d'investissement (groupes ou batteries ≥ C) et un revenu de marché ; dans l'étage système, c'est un parc de pointe
supplémentaire égal aux GW de data centers ajoutés, au gaz ou en batteries, et son effet sur les heures de rareté et
sur les émissions. La controverse (verrouillage fossile contre adéquation) se lit directement dans le résultat.

## 5. Le Texas et les États-Unis

**Une file qui ne veut plus rien dire.** En ERCOT, une « large load » est une charge de 75 MW ou plus. La file est
passée de 63 GW fin 2024 à 226 GW en novembre 2025 (cité), puis à plus de 410 GW visés pour 2030, dont 87,6 % de data
centers (Potomac Economics, rapport 2025 du moniteur de marché, juin 2026, lu en entier), et environ 474 GW en juin
2026 (cité). La prévision préliminaire 2026 annonce 367 790 MW de pointe en 2032, plus de quatre fois le record de
85 508 MW ; ERCOT a lui-même demandé à la régler sur la seule charge admise au « Batch Zero », et le moniteur propose
de différer la charge physiquement infaisable plutôt que de l'approuver. Le 3/08/2026, le gouverneur a ordonné un
audit et ERCOT a suspendu les mises sous tension des data centers et des sites de minage de 75 MW ou plus ; les sites
dotés de leur propre centrale échappent à la pause.

**SB 6 (signée le 21/06/2025, texte lu).** Seuil 75 MW ; étude de raccordement d'au moins 100 000 $ ; déclaration des
demandes « substantiellement similaires » déposées ailleurs ; déclaration des groupes de secours s'ils couvrent au moins
50 % de la demande ; pour les raccordements postérieurs au 31/12/2025, un équipement permettant de délester la charge
en situation de délestage ferme ; une fois les services de marché épuisés, ERCOT peut exiger qu'une charge démarre ses
groupes ou s'efface (§ 39.170) ; un service d'effacement acheté par appel d'offres avec 24 h de préavis, dont sont
exclues les charges qui répondent déjà aux prix ; étude et approbation sous 60 jours de tout couplage d'une grande
charge avec une centrale existante ; contribution aux coûts de raccordement et réexamen du 4CP avant fin 2026. La
PUCT exige une garantie de 50 000 $/MW avant toute étude et n'admet une charge dans les prévisions qu'avec contrat,
maîtrise du site et engagements financiers ; ERCOT remplace le premier arrivé par des études groupées, avec une option
de charge contrôlable qui sépare une part ferme d'une part effaçable sur ordre de dispatch (cité).

**Mobiliser la puissance raccordée : les mineurs, pas les data centers.** La demande des mineurs de bitcoin atteint
4,6 GW. Les douze ressources de charge pilotable (dispatch toutes les 5 minutes) sont toutes des mines, mais leur
charge moyenne est tombée à 240 MW : les mineurs sont partis vers le service d'urgence, dont ils font plus de 64 % du
volume (1 666 MW en moyenne, 4,36 $/MWh, budget de 75 M$), et que le moniteur juge « payer pour ce qu'ils feraient de
toute façon ». Riot, août 2023 : sur 31,7 M$ de crédits, 24,2 M$ viennent de la revente d'électricité achetée à
l'avance et 7,4 M$ seulement de l'effacement (CNBC). Le 4CP répartit le coût du transport (8 à 9 $/MWh) au prorata de
la charge sur les quatre pointes estivales de 15 minutes ; la charge a baissé d'environ 1 500 MW en août 2025, ce que
le moniteur lit comme un contournement par les data centers et les mineurs, qui affaiblit les signaux de rareté. Le
rapport d'adéquation de décembre 2025 ajoute des scénarios de délestage de grandes charges au titre de SB 6 (le
chiffre de 4 817 MW reste à vérifier). Le « bring your own generation » est borné par le réseau de gaz aux heures de
pointe (Potomac).

**Au-delà du Texas.** PJM : prix de capacité passé de 28,92 $/MW-jour (2024/25) à 333,44 $ en 2027/28, au plafond,
avec 6,5 GW de déficit ; le moniteur attribue aux data centers 46 % des coûts de capacité sur quatre enchères. La
FERC a rejeté l'accord Talen/Amazon de co-location nucléaire (novembre 2024), remplacé par 1 920 MW devant le compteur
(cité). Le DOE a saisi la FERC le 23/10/2025 pour une règle sur les charges de plus de 20 MW, qui paieraient 100 % des
renforcements, avec une étude accélérée pour les charges effaçables ou dotées d'une production sur site ; la FERC a
répondu le 18/06/2026 par six ordonnances aux gestionnaires de réseau, au seuil de 50 MW, sans ERCOT. En Virginie, la
classe tarifaire GS-5 de Dominion (25 MW et plus, 2027) oblige à payer au moins 85 % de la puissance contractée en
transport et distribution et 60 % en production (cité). La Géorgie a approuvé 10 GW, surtout du gaz, contre 3 GW
recommandés par ses services. Cleanview recense 59 data centers qui prévoient leur propre centrale, pour environ
90 GW, dont 2 % en service.

## 6. La flexibilité envisageable

**La référence : Duke, « Rethinking Load Growth » (Norris et al., février 2025).** Le réseau est dimensionné pour
quelques heures de pointe ; une charge nouvelle qui accepte d'être limitée pendant ces heures tient dans les capacités
existantes. Sur 22 zones d'équilibrage (95 % de la pointe américaine) : 76 GW si la charge nouvelle accepte d'être
limitée sur 0,25 % de son énergie annuelle, 98 GW à 0,5 %, 126 GW à 1 %, 215 GW à 5 % ; un épisode dure environ 2 h
(1,7, 2,1 et 2,5 h selon le seuil) ; soit 85, 177 et 366 h/an avec une limitation, même faible, en moyenne sur les
zones d'équilibrage ; dans 88 % de ces heures, au moins la moitié de la charge reste alimentée, dans 60 % au moins les
trois quarts, dans 29 % au moins 90 % (Norris et al. 2025, p. 2 et p. 20, fig. 10 et 11). Méthode (p. 15-16) : la plus
grande charge constante, ajoutée à la charge horaire EIA-930 de 2016 à 2024, dont l'écrêtement, moyenné sur les neuf
années, ne dépasse pas 0,25, 0,5, 1 ou 5 % de son énergie maximale ; le plafond est, dans chaque zone, la pointe
maximale d'été (juin-août, appliquée aussi d'avril à octobre hors été) ou d'hiver (décembre-février, appliquée aussi en
novembre et mars) observée de 2016 à 2024 ; ni transport, ni rampes, ni réserves. Le PDF (43 p., CC BY-NC 4.0), que la recherche automatique n'avait pu lire (filtre anti-robots), a été téléchargé à la
main le 22/11 : les heures par an et les durées d'épisode y ont été relues.

**La critique à présenter avec : la profondeur.** Johnson, Blanford et Bistline (EPRI, arXiv:2611.00462, novembre
2026) refont le calcul avec un modèle horaire optimisé sur 16 régions. Les volumes annuels sont proches, mais avec
25 GW ajoutés, 7 régions sur 16 exigent plus de 90 % d'effacement pendant au moins une heure ; avec 50 GW, 14 sur 16 ;
aucun épisode ne dépasse 8 h. Il faut donc pouvoir se déconnecter ou se secourir entièrement : une baisse de 25 %
pendant 3 h ne suffit pas. L'AIE trouve de son côté des épisodes de 3 à 5 h et 70 GW intégrables pour 1 % des heures,
soit 0,3 % de l'énergie. C'est exactement la question que le cas N pose avec un raccordement C < P : qui couvre
l'écart aux heures limitées, et combien d'heures.

**Les leviers.**

| Levier | Part de la charge | Durée | Coût ou perte | Maturité | Source |
|---|---|---|---|---|---|
| Décalage des tâches dans le temps | 1 à 2 % en moyenne par campus ; jusqu'à −8 % sur une grappe 6 h ; 3 % de la capacité en 2030 | ≤ 24 h | quasi nul si de la capacité est libre ; ≈ 700 $/MWh s'il faut surdimensionner | en exploitation chez Google depuis 2020-21 | Radovanović et al. 2021 ; Ember 2026 ; AIE 2025 |
| Déplacement entre sites | non chiffré | veille pour le lendemain | latence | multimédia chez Google ; démonstration DCFlex | Google 2021 ; EPRI 2026 |
| Bridage des GPU | 25 à 40 % de la grappe | 3 h (Phoenix) ; jusqu'à 10 h annoncé (Londres) | débit perdu 0 à 50 % selon la classe | démonstrations de 0,1 à 0,2 MW | Colangelo et al., *Nature Energy* 2026 ; The Register 2026 (cité) |
| Froid (stockage) | le poste froid, 7 à 30 % | 30 min à quelques heures | investissement | commercial, rare | AIE 2025 |
| Batteries (onduleurs, dédiées) | ex. 2,75 MW / 5,5 MWh (Google, Belgique) | 2 h | < 100 $/MWh à 300 cycles/an ; ≈ 700 $/MWh à 50 h/an | commercial | AIE 2025 |
| Groupes de secours | jusqu'à 100 % | carburant et permis (≤ 50 h/an hors urgence aux États-Unis, 500 h/an en Europe) | 300-400 €/MWh, 0,7-0,9 kg CO₂/kWh | installés partout, rarement utilisés pour le réseau | AIE 2025 ; EPA 2025 ; § 7 |

Google plafonne chaque jour, pour le lendemain, la capacité horaire offerte aux tâches flexibles (compactage,
apprentissage, vidéo), qui doivent finir sous 24 h ; recherche, Maps et machines virtuelles des clients sont exclues
(Radovanović et al., 2021). Ember suppose flexibles 35 % de l'entraînement et 5 % de l'inférence, d'où 3 % de la
capacité décalable en 2030. À Phoenix, 256 GPU A100 ont baissé leur puissance de 25 % pendant 3 h, rampes de 15 min,
lors des pointes de mai 2025 (Colangelo et al., préprint lu, résumé de la version publiée lu le 23/11/2026, conforme). Une grappe de 130 kW à Londres a baissé
jusqu'à 40 % (cité).

**Programmes et contrats.** Google, 4/08/2025 : premiers effacements de charges d'apprentissage avec Indiana Michigan
Power et la TVA, après trois épisodes avec OPPD en 2024 et des programmes en Belgique et à Taïwan ; aucun MW publié.
EPRI DCFlex : près de 40 membres en mars 2025, dont RTE, neuf sites de démonstration en février 2026, dont un en
France ; aucun résultat public trouvé.

**Les limites.** Coût d'opportunité d'abord : des serveurs accélérés à 30 000 $/kW qui tournent à 90 % ne se
surdimensionnent pas pour décaler. SLA et capacités déjà vendues ; en colocation, l'exploitant ne contrôle pas les
charges de ses clients. L'entraînement est flexible, l'inférence interactive et le cloud sont rigides. Et l'échelle :
le système demande parfois 90 à 100 % de baisse, les preuves publiées portent sur 0,1 à 0,2 MW.

**Ce que ça vaut.** La valeur principale est un raccordement plus rapide, avec plus de 7 ans d'attente chez Dominion ;
les recettes de la flexibilité restent « modestes » face aux coûts d'exploitation (AIE). Capacité : environ 120 000
$/MW-an dans PJM au plafond, contre 4 401 €/MW pour l'année 2026 dans l'ancien mécanisme français et 28 183 €/MW à la
première enchère du nouveau (§ 8). Prix de pointe : au Texas, plus de 50 h/an au-dessus de 700 $/MWh la plupart des
années (AIE).

## 7. Les groupes de secours au service du système

**Le parc n'est recensé nulle part.** Ordres de grandeur : environ 2 GW dans les data centers français, estimation de
la profession faite avec les fabricants (GIMELEC, 2022) ; environ 55 GW aux États-Unis en 2024, contre 20 en 2018,
reconstitution à partir d'hypothèses et non inventaire (Casomar & Bangsund, 2026), 27 GW autorisés en Virginie ;
en Irlande, plus de 800 groupes dans les permis d'émission accordés aux data centers, un seul campus Amazon en
demandant 105 ; environ 900 MW en Hollande-Septentrionale (cité), que TenneT voudrait employer pour la congestion mais
que les permis bloquent.

**Heures, coût, émissions.** Les heures de marche se limitent aux essais : essai mensuel de 30 min et annuel de 90 min
aux États-Unis, permis vers 100 h/an, parfois 20 à 50. En Europe, la directive MCP (installations de 1 à 50 MWth)
exempte des valeurs limites d'émission les installations qui tournent au plus 500 h/an (art. 6 § 3 pour les installations
existantes, moyenne sur 5 ans, et § 8 pour les nouvelles, sur 3 ans ; une faculté des États ; lu) ; en France, l'arrêté du 3/08/2018 (rubrique ICPE 2910) demande un engagement à moins de 500 h/an et
un relevé des heures sur 6 ans, un dépassement étant une non-conformité majeure. Coût : l'étude E-CUBE pour la CRE
(2013) retenait 240 €/MWh en euros 2013, sans coût fixe puisque le groupe existe ; recalcul 2026 avec 0,26 l/kWh et un
gazole à 1,0-1,3 €/l hors taxes : 260 à 340 €/MWh de carburant, 50 à 70 €/MWh de CO₂ si le site relève du SEQE, soit
**300 à 400 €/MWh**. Émissions : 0,7 à 0,9 kg CO₂/kWh.

**Quand le réseau appelle.**

- **France, l'obligation jamais activée.** La loi « pouvoir d'achat » de 2022 (art. L. 321-17-2 du code de l'énergie)
  oblige tout site ayant plus de 1 MW de secours à offrir sa puissance libre sur le mécanisme d'ajustement les jours
  Ecowatt rouge ; le décret plafonnait l'obligation à 300 h sur un an et la faisait primer sur les prescriptions ICPE
  2910 et les plans de protection de l'atmosphère, avec une pénalité jusqu'à 3 à 5 % du chiffre d'affaires (CRE
  2022-289 ; FAQ RTE). Au CSPRT, des membres ont dénoncé une pollution ajoutée en ville. L'hiver 2022-2023 s'est passé
  sans signal Ecowatt rouge : le dispositif n'a jamais servi.
- **Irlande** : voir § 4 ; l'obligation va jusqu'à la centrale gaz dédiée.
- **Royaume-Uni** : les groupes restent sous 50 h/an et sont exclus des marchés de flexibilité (Energy UK, 2026) ;
  au-delà, un groupe devient « specified generator » plafonné à 190 mg/Nm³ de NOx. Lors de l'hiver 2022, Equinix et
  Digital Realty ont seulement rempli leurs cuves à 90 %.
- **États-Unis** : l'EPA autorise depuis avril 2025 jusqu'à 50 h/an de marche rémunérée au service du réseau, comprises
  dans les 100 h d'essais ; SB 6 permet à ERCOT d'ordonner le démarrage ; pendant la canicule de juin 2025 en Virginie,
  des groupes ont tourné et les riverains se sont plaints (cité). Microsoft San José : 224 groupes au gaz renouvelable
  de 0,45 MW, soit 99 MW, fournis par Enchanted Rock.

**Des batteries à la place des diesels.** Google, Saint-Ghislain : depuis 2020, des batteries remplacent le diesel pour
3 MW de charge et règlent la fréquence pour Elia. Microsoft, Suède : depuis juin 2023, 12 MW et 16 MWh de batteries
Saft pour 80 min d'autonomie (le « 24 MW » qui circule est faux). Microsoft et Digital Realty, Dublin : les onduleurs
vendent une réponse rapide en fréquence au marché DS3 d'EirGrid via Enel X, une réponse en moins de 150 ms étant
payée trois fois le tarif de base ; aucune puissance ni aucun revenu publié. Pays nordiques : essais d'onduleurs sur la
réserve FCR-D, revenu avancé d'environ 50 k€/MW/an (cité).

## 8. Les mécanismes français ouverts à un gros consommateur

| Mécanisme | Condition | Rémunération (lue) | Source |
|---|---|---|---|
| Mécanisme de capacité, nouveau (hiver 2026-27) | centralisé, RTE seul acheteur ; effacement certifiable (éligibilité de groupes de secours diesel non vérifiée) | 28 183 €/MW à la première enchère ; plafond 15 000 €/MW par défaut pour l'existant | CRE 2026-147, p. 9-10 |
| Mécanisme de capacité, ancien | | 4 401 €/MW (2026), 27 094 €/MW (2024) ; 3,5 GW d'effacement certifiés | CRE, surveillance 2025 |
| Appels d'offres effacement | | 65 000 €/MW (AOE 2024) ; 28 864 €/MW (AOFD 2025, décarboné) | Cour des comptes 2026 |
| NEBEF et ajustement | effacements certifiés | 5 à 167 h/an en équivalent pleine puissance ; 0,2 % des volumes d'ajustement | Cour des comptes 2026 ; CRE |
| Réserve primaire (FCR) | via agrégateur pour un site derrière le compteur (mémoire) | 42 €/MW par bloc de 4 h en 2025, ≈ 92 k€/MW/an (calcul) ; 21 €/MW/4h en 2024 ; un marché de quelques centaines de MW | CRE, surveillance 2025, p. 100 |
| aFRR (capacité) | | 25 à 96 €/MW/h selon le mois | idem |
| Interruptibilité | ≥ 10 MW, < 5 s, ≤ 10 activations/an | plafond de l'offre : 85 000 €/MW (pas un prix d'équilibre), volume 1 200 MW ; 530 MW contractés en 2023 | CRE 2025-216, p. 3 et 5 ; Cour des comptes |
| TURPE 7 HTB2, longue utilisation | | 11,28 €/kW/an en pointe (11,64 au 1/08/2026) ; réduire la seule puissance souscrite en pointe n'économise que 0,60 €/kW/an (b₁ − b₂), et seulement si toutes les heures de pointe sont couvertes ; abattement de 81 % pour un profil stable de plus de 7 000 h (L. 341-4-2, repris) : le tarif récompense la base, pas la flexibilité | CRE 2025-77, § 5.2.1.4.2 et tableau 62, p. 148-151 ; CRE 2026-104 |
| Obligation Ecowatt rouge (L. 321-17-2) | > 1 MW de secours | jamais activée | CRE 2022-289 |

Pour comparaison : capacité britannique à 27,10 £/kW/an au T-4 2029/30, effacement 2,6 GW déclassés (Ofgem 2026) ;
PJM au plafond, environ 120 000 $/MW-an.

**Ordre de grandeur pour le cas** (calcul) : 100 MW de groupes certifiés au mécanisme de capacité rapportent 1,5 à
2,8 M€/an ; ils coûtent 300 à 400 €/MWh à faire tourner, pour quelques dizaines d'heures permises ; la réserve
primaire sur batteries rapporte davantage par MW, environ 92 k€/MW/an. Depuis le 1/11/2026, la capacité coûterait
au consommateur environ 18 647 € par MW aux pointes d'hiver (cité), soit 1,9 M€ par hiver pour 100 MW à charge plate.

## 9. Ce que la note donne au cas N

**Hypothèses de l'étage site (100 MW).** Charge plate, puissance IT × PUE (1,14 hyperscale, 1,5 colocation) ;
facteur de charge en paramètre (50 % parc, 85 à 90 % pour un site IA) ; onduleurs de quelques minutes, batterie
dédiée en variante (2 h) ; groupes de 120 à 200 % de la pointe, 300-400 €/MWh, 0,7-0,9 kg CO₂/kWh, plafond 500 h/an
(ICPE 2910) ou 50 h/an (règle américaine) ; part de calcul déplaçable sous 24 h de 1 à 3 % (Google, Ember), bridage de
25 à 40 % de la grappe pendant 3 h avec un coût du calcul perdu à paramétrer (les 700 $/MWh de l'AIE sont le coût de
surdimensionner pour décaler, pas une borne haute) ; raccordement C de 60 à 100 % de P, en séparant « demander juste »
(P → la consommation) de la flexibilité, au prix des quotes-parts de renforcement amont de la CRE (60 à 132 k€/MW) ou
de la part capacitaire (20 à 40 k€/MW/an) ; revenus : capacité 28 183 €/MW, interruptibilité jusqu'à 85 000 €/MW
(plafond), FCR ≈ 92 k€/MW/an ; TURPE : 0,60 €/kW/an au plus pour une pointe réduite. Variante irlandaise : pilotable ≥ C, vendu
sur le marché.

**Hypothèses de l'étage système (France 2035).** 2 à 10 GW de data centers, à rapprocher des 18 GW réservés et des 32
TWh de RTE (≈ 3,7 GW moyens) ; trois versions : ruban rigide, ruban avec groupes qui s'effacent au-dessus d'un prix de
déclenchement (300-400 €/MWh) sous plafond d'heures, ruban avec part flexible ; lire les heures de rareté, le
délestage, le prix moyen et la valeur du n-ième GW comme dans le cas L. Le résultat de l'EPRI (profondeur
d'effacement exigée) se vérifie directement : combien d'heures le système demande-t-il plus de 90 % de baisse ? Ce que
le cas en a tiré (23/11/2026) est dans `README.md` : la profondeur vaut 1 − marge / GW, et la marge de la France de 2035
dépend surtout de l'import.

**Relu le 23/11/2026 dans les sources primaires** : l'article 35 de la loi n° 2026-403, la directive MCP (art. 6), le
TURPE 7 HTB (CRE 2025-77), la consultation Ofgem *Curate* de juillet 2026, la procédure Enedis de raccordement des
consommateurs, les quotes-parts de renforcement et la part capacitaire de la CRE, le rapport de Duke (pages et méthode).
**Ce qui reste à vérifier avant de citer ces chiffres ailleurs** : le corps de la version publiée de Colangelo et al.
(seul le résumé publié a été lu, conforme au préprint) ; l'ordonnance PUCT 58481 et le rapport d'adéquation ERCOT de
décembre 2025 ; les hypothèses data centers de *Futurs énergétiques 2050* ; les règles RTE d'effacement par un groupe
derrière le compteur ; le tarif GS-5 de Dominion ; les articles 27-28 de la loi APER ; le décret et l'arrêté de
l'abattement « profil stable » (L. 341-4-2) ; l'article 5.1.4 de la DTR de RTE (gabarit des ORO). Non trouvés : le profil jour/nuit d'un centre classique, la part de l'électricité dans les coûts
d'exploitation d'un centre classique, ce que touchent les data centers irlandais comme unités d'effacement.

## Sources principales

Les listes complètes, avec le statut de chaque chiffre, sont dans `note_volets/01` à `06` ; celle du volet 03
(raccordement Europe et Irlande) a été perdue pendant la recherche : les PDF de ce volet et les pages utilisées sont
notés dans l'archive locale.

- AIE, *Energy and AI*, avril 2025 (CC BY 4.0), p. 37, 41, 51-53, § 2.6.3, encadrés 2.7 et 2.9, tab. A.1 ; *Key
  Questions on Energy and AI*, 2026 ; commentaire « Overcoming energy constraints is key to delivering on Europe's data
  centre goals », 16/11/2025.
- Uptime Institute, *Global Data Center Survey* 2025 et 2026 ; NERC, *Characteristics and Risks of Emerging Large
  Loads*, juillet 2025, et *Incident Review: Considering Simultaneous Voltage-Sensitive Load Reductions*, 8/01/2025 ;
  Epoch AI, « Largest AI data center power: doubling every 10 months », 4/09/2026 ; Casomar & Bangsund, *Diesel
  Generators at Data Centers*, Better Data Center Project, mars 2026 ; JLL, *2026 Global Data Center Outlook* ;
  Cushman & Wakefield, *2026 Data Center Development Cost Guide*.
- Commission européenne, COM(2026) 500, 21/09/2026 ; ENTSO-E, *Data centres and the power system*, mai 2026 ; Ember,
  *Grids for data centres*, 19/06/2025, et « Data centres for grids », 29/10/2026 ; CSO Irlande, *Data Centres Metered
  Electricity Consumption 2025*, juillet 2026 ; Masanet et al., *Science* 367, 2020, DOI 10.1126/science.aba3758 ;
  LBNL, *2024 United States Data Center Energy Usage Report* (communiqué DOE du 20/12/2024).
- RTE, *Bilan prévisionnel 2025-2035, La consommation d'électricité*, décembre 2025, § 2.5 ; page « Les data centers en
  chiffres clés », mise à jour 1/06/2026 ; consultation publique « Raccordement des clients au réseau de transport »,
  26/01/2026 ; Arcep, enquête « Pour un numérique soutenable », 2025 ; CRE, délibérations 2025-120 (procédure accélérée
  HTB3), 2025-166 (convention « fast-track », part capacitaire), 2025-77 (TURPE 7 HTB), 2025-255 et 2025-274
  (zones de mutualisation du Havre – Port-Jérôme et de Plan de Campagne), 2026-21 (zone de Dunkerque), 2026-22 (SDDR),
  2026-32 (offres à gabarit), 2026-147 (TRVE, mécanisme de capacité), 2025-216 (interruptibilité 2026),
  2022-289 (mesures d'urgence) ; rapport de surveillance des marchés de gros 2025 (n° 2026-07), p. 100-111 ; Cour des
  comptes, *Les effacements de consommation d'électricité*, S2026-0557, août 2026 ; E-CUBE pour la CRE, annexe 4, 2013 ;
  RTE, FAQ loi MUPPA, 15/12/2022 ; CSPRT, compte rendu du 27/10/2022 ; arrêté du 3/08/2018 (rubrique 2910) ; GIMELEC,
  *Sobriété et data centers*, 2022 ; RTE, SDDR 2025, fiche 5 ; loi n° 2026-403 du 26/05/2026, art. 35 ; Enedis,
  procédure NMO-RAC_005E v2, 3/09/2026 ; directive (UE) 2015/2193 (MCP), art. 6.
- CRU, CRU/21/124, 23/11/2021, et CRU/2025/236, 12/12/2025 ; EirGrid & SONI, *Generation Capacity Statement 2022-2031* ;
  Oireachtas L&RS, *Data centres and energy*, juillet 2024 ; H. Daly, *Data centres in the context of Ireland's carbon
  budgets*, décembre 2024 ; Netbeheer Nederland, *Stand van de uitvoering 2025*, avril 2026 ; ACM, codebesluit
  alternatieve transportrechten, 16/07/2024 ; 50Hertz, Amprion, TenneT, TransnetBW, communiqué « Reifegradverfahren »,
  5/02/2026 ; GLA, *West London Electrical Capacity Constraints*, juillet 2022 ; NESO, FOI/26/183, 22/09/2026 ; Ofgem, consultation *Curate*, 29/07/2026 ; Energy UK,
  réponse à l'enquête sur les data centers, avril 2026 ; Ofgem, rapport annuel du Capacity Market 2025-26.
- Texas, SB 6 (89R, texte promulgué) ; Potomac Economics, *2025 State of the Market Report for the ERCOT Electricity
  Markets*, juin 2026 ; PJM, rapports des enchères 2027/28 et 2028/29 ; DOE, « Accelerating Speed to Power », Federal
  Register, 18/09/2025 ; McGuireWoods et Vinson & Elkins sur la saisine DOE-FERC (2025-2026) ; CNBC sur Riot, 6/09/2023 ;
  EPA, clarification RICE, 1/05/2025 ; Cleanview, *Bypassing the Grid*.
- Norris et al., *Rethinking Load Growth*, Duke Nicholas Institute, NI R 25-01, février 2025 (PDF archivé localement, complété par le témoignage du 5/03/2025, les diapositives d'août 2025 et la
  fiche LBNL de décembre 2025) ; Johnson, Blanford, Bistline, arXiv:
  2611.00462, 2026 ; Radovanović et al., arXiv:2106.11750, 2021 ; Colangelo et al., *Nature Energy* 11, 2026, DOI
  10.1038/s41560-025-01927-1 (résumé publié lu ; préprint arXiv:2507.00909) ; Google, billets du 18/05/2021 et du 4/08/2025 ; EPRI, DCFlex,
  2/02/2026 ; Microsoft, billets du 1/06/2021 et du 13/10/2025 ; Eurelectric sur Microsoft et EirGrid, 2026 ; Enel X,
  étude de cas Digital Realty ; Data Center Knowledge sur Google Saint-Ghislain, 16/12/2020 ; DataCentreNews sur Saft
  et Microsoft en Suède, 2023 ; Techerati sur la centrale gaz de Microsoft à Dublin, 2023.

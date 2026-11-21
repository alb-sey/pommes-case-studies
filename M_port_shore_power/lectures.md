# Cas M — fiches de lecture

Les deux articles cités par Eliot Southon, lus en entier le 21/11/2026 (PDF en libre accès, licence CC BY). Les
chiffres repris dans le cas sont dans `hypotheses.yaml`, avec page, section et tableau. On écrit « [n] » quand
l'article cite une autre source qu'on n'a pas relue : ces valeurs ont le statut « repris ».

## Saeedi, Aghamohammadloo, Haakana, Lassila 2026 — OPS vs moteurs dual-fuel dans un microgrid portuaire

*Energy Conversion and Management* 352 (2026) 121053, DOI 10.1016/j.enconman.2026.121053 (PII S0196890426000221).
LUT University (Finlande), projet pilote de Mussalo (fonds européen pour une transition juste). Données « sur demande » (p. 14).

- **Question** (§2, p. 3) : quand des porte-conteneurs sont à quai, faut-il (a) un shore power (OPS) avec du MGO,
  ou (b) du GNL et du MGO pour des moteurs dual-fuel ? Comment allouer les postes OPS ? Coût et émissions de chacun.
- **Cas** (§3, p. 4) : Mussalo (HaminaKotka, Finlande), environ 1 000 navires par an, dont 45-50 % de
  porte-conteneurs ; éolien proche de 22 GWh/an. **Pas un port de croisière.**
- **Modèle** (§5-6, p. 5-9) : deux MILP sous MATLAB. (1) **Allocation OPS** (éq. 42-46) : x_{i,t,g} binaire, on
  maximise la charge couverte par l'OPS ; un navire par poste, branché jusqu'au départ. (2) **Gestion d'énergie** du
  port au coût minimal : réseau plafonné, renouvelable, batterie, CO₂, maintenance et recettes de l'OPS. Au-delà du
  P_max d'un poste, le reste vient des groupes au MGO (éq. 13). En dual-fuel, un MILP côté navire choisit GNL ou MGO.
- **Données** (tabl. 3, p. 9) : 2 postes OPS de 5 et 4 MW ; réseau ≤ 10 MW ; maintenance OPS 5 €/MWh [29] ; tarif
  OPS 50 €/MWh ; MGO 670 €/t, GNL 630 €/t [30] ; MGO 11,84 MWh/t [31] ; η des groupes diesel 40 % [34] ; réseau
  finlandais 33 g CO₂/kWh [33] ; taxe carbone 64 €/t [32] ; CO₂ : 3 200 kg/t de MGO, 2 800 de GNL (tabl. 4, [39-41]).
- **« 72 h »** : c'est l'**horizon de la simulation** (trois jours, six navires, §7.1, p. 9), pas une fenêtre
  d'escale. Les profils de charge sont **génériques** : de 0,8 à 1,2 MW par porte-conteneurs à quai [37].
- **Résultats** (tabl. 5-6, p. 11, sur 72 h) : coût des navires de 14 970 € avec l'OPS, contre 30 130 € en dual-fuel
  (35 608 € au MGO seul). Coût du port de 7 090 €, contre 6 280 € : le texte dit « 500 € d'écart », le tableau 810.
  CO₂ : 53,7 t, contre 103,6 t (133,5 t au MGO seul). Avec six navires réels de 0,45 à 1,3 MW (§7.5, tabl. 16-17,
  p. 13) : 8 040 € et 30,4 t, contre 16 400 € et 60,8 t. Le « deux fois moins » vaut pour le **coût des navires** et
  pour les **émissions**, pas pour le port. Tarif OPS de 30 à 70 €/MWh (tabl. 7-8) : port de 9 500 à 4 570 €, navires
  de 13 392 à 16 780 €. Le tarif déplace le coût entre le port et l'armateur.
- **Limites** (§8, p. 13) : aucun investissement (« insufficient information » sur les CAPEX), 72 h d'exploitation,
  un seul port, des profils génériques, du réservoir à l'hélice seulement.
- **Pour le cas M** : l'allocation des escales aux postes (§6) et le contrefactuel « auxiliaires au MGO ». Ni chiffre
  de croisière, ni CAPEX, ni trajectoire pluriannuelle : c'est au cas de les apporter.

## Gabrielii, Gammelsæter, Bachmann Mehammer, Damman, Kauko, Rydså 2025 — couplage de secteurs dans les ports norvégiens

*Applied Energy* **380** (2025) 125003, DOI **10.1016/j.apenergy.2024.125003** (PII S0306261924023870). SINTEF
Energi, DNV, SINTEF ; projet Interport (Conseil norvégien de la recherche). Données « sur demande » (p. 12).

- **Question et méthode** (§3, p. 4-6) : étude **qualitative**. On cartographie 19 ports norvégiens, on en retient
  quatre (A Fjord base, offshore ; B Karmsund, fret ; C Nordfjord, pêche et croisière ; D Kildn, port de passagers
  en projet), puis on bâtit quatre scénarios exploratoires à 2050 sur deux axes (développement techno-économique,
  développement socio-technique), en deux ateliers avec dix acteurs (juin et décembre 2022). Ålesund n'est pas
  l'un des quatre ports. **Aucun modèle d'optimisation, aucun calcul de coût ou de puissance.**
- **Chiffres utiles** :
  - port B (§4.4.2, p. 8) : environ 130 escales de croisière par an, OPS pour les paquebots, détenu et exploité
    par une société de services énergétiques créée avec le distributeur local ;
  - port C (§4.4.3, p. 9) : un port de croisière jusqu'à 200 escales par an, avec un **OPS de 12 MW** en projet ;
    un terminal à 20 escales par an où un **OPS de 8 MW** est quand même envisagé, « pour ne pas être distancé
    par d'autres ports » ;
  - port D (§4.4.4, p. 9) : des batteries prévues pour couvrir les pointes OPS des paquebots, et de la chaleur
    fournie aux navires de croisière.
- **Constats** (§4.1, p. 6 ; §4.5, p. 11) : presque tous les ports cartographiés offrent déjà un OPS, surtout grâce
  aux aides publiques. L'OPS est retenu dans les quatre scénarios, mais pour des raisons différentes. La capacité
  limitée du réseau est le frein principal : les ports se tournent vers la production locale et le stockage. En
  Norvège, cette production locale répond à un manque de puissance du réseau, pas à son carbone. Enquête sur 96
  ports ([57,58], p. 3) : 50 % ont un OPS basse tension, 20 à 30 % un OPS haute tension.
- **Limites** (§4.6, p. 12) : une méthode qualitative, et des résultats propres à la Norvège. Les auteurs proposent
  une suite « storyline and simulation », qui couple les scénarios qualitatifs à une modélisation quantitative.
- **Pour le cas M** : ce que fait un port de croisière norvégien (8-12 MW d'OPS, réseau limité, batterie de pointe,
  question de savoir qui exploite l'OPS). Il n'y a ni série d'escales ni coût : le chiffrage reste au cas.

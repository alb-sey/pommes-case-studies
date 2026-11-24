# Synthetic cruise-ship call scenario for the port of Ålesund (Norway), 2030–2050

Version 1.0 · 2026-11-23 · DOI: [10.5281/zenodo.24473920](https://doi.org/10.5281/zenodo.24473920)

## Summary

A synthetic scenario of cruise-ship calls at the port of Ålesund, Norway, for every year from 2030 to 2050, under
traffic **stagnation**: every year follows the traffic pattern observed at Ålesund. One row is one call at berth, with its arrival, departure and electrical demand.

The data are meant as input for planning and operation studies of port microgrids with shore power (onshore power
supply, OPS), where every call at berth is an electrical load.

The series are generated, not forecast. Each year is a random draw that keeps the year-to-year variability of the
observed traffic. They contain no real schedule of any named ship.

## Files

| File | Content |
| --- | --- |
| `alesund_calls_stagnation_2030_2050.csv` | The calls at berth, 2030 to 2050 (5,660 calls) |
| `alesund_summary_by_year.csv` | For each year: number of calls, energy at berth, largest number of ships and largest power at berth at the same time |
| `README.md`, `LICENSE.md`, `CITATION.cff` | This description, the licence and the citation |

## Columns of the call file

| Column | Unit | Description |
| --- | --- | --- |
| `call_id` | – | Number of the call within the file, in order of arrival |
| `year` | – | Calendar year of the arrival |
| `ship_type` | – | Always `Passenger (Cruise) Ship` |
| `arrival` | local time | Arrival at berth, `YYYY-MM-DD HH:MM` |
| `departure` | local time | Departure from berth, `YYYY-MM-DD HH:MM` |
| `duration_h` | h | Departure minus arrival (1 to 96 h) |
| `power_mw` | MW | Mean electrical demand at berth, constant during the call |

Times are on the local wall clock of Ålesund (Europe/Oslo, daylight saving time included). Each year follows its
real calendar; no call runs into the next year.

## Columns of the summary file

`year`, `calls`, `energy_at_berth_mwh` (sum of power × duration), `max_ships_at_berth` and
`max_power_at_berth_mw` (largest number of ships and largest total power at berth at the same moment).

## The series at a glance

| | 2030 | 2040 | 2050 | Mean 2030–2050 | Range 2030–2050 |
| --- | --- | --- | --- | --- | --- |
| Calls | 275 | 244 | 262 | 270 | 243 to 297 |
| Energy at berth | 18.2 GWh | 18.2 GWh | 17.7 GWh | 18.7 GWh | 17.3 to 20.5 GWh |

The traffic assumption is the same every year, but years differ from one another as observed years do: a year can
have fewer calls than the one before. Up to 4 ships are at berth at the same time, for a total power of up to
33.0 MW.

## How the data were produced

The series were made with a traffic scenario generator built on the cruise calls observed at Ålesund from 2022 to
2026 (ships of 5,000 GT or more; 2026 partial). The method will be
described in a forthcoming publication (E. Southon et al., in preparation). Until then, please cite this dataset.

The power at berth was estimated from data of the ORION project.

## Limitations

- Synthetic data for research: not a forecast of the traffic of the port.
- The power at berth is an estimate, constant during a call.
- Cruise ships only: other ships and the port's own consumption are not included.

## How to cite

Southon, E. (2026). *Synthetic cruise-ship call scenario for the port of Ålesund (Norway), 2030–2050* (Version 1.0)
[Data set]. Zenodo. https://doi.org/10.5281/zenodo.24473920

## Licence

Creative Commons Attribution 4.0 International (CC BY 4.0): see `LICENSE.md`.

## Funding and affiliation

Produced at the Centre de Recherche d'Albi en génie des Procédés, des Solides Divisés, de l'Énergie et de l'Environnement (RAPSODEE), Albi, France, within the Horizon Europe project ORION, *Novel digital components for international
renewable energy value chains* (https://cordis.europa.eu/project/id/101158432).

This project has received funding from the European Union's Horizon Europe research and innovation programme under
grant agreement No 101158432.

## Contact

Eliot Southon, eliot.southon@mines-albi.fr, ORCID 0009-0004-7948-944X

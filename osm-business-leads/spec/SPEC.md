# osm-business-leads

**Saves:** a paid places API or a paid maps scraper run for the first pass of a business list. No key, no account, no paid provider.
**Insight:** OpenStreetMap's Overpass API answers "every named dentist / cafe / shop in this city" in one free query, with coordinates and, where mappers added them, phone, website, email and opening hours. The data is open (ODbL), so unlike scraped map listings you may keep, share and publish the list as long as you credit OpenStreetMap.

## Goal

A clean CSV of businesses of a given kind in a city or bounding box: one row per business, deduplicated, phones normalised, with a completeness score and a link back to the OSM object.

## What you get, honestly (measured 2026-12-06)

| Query | Businesses | With address | With website | With phone |
|---|---|---|---|---|
| Dentists + pharmacies, Lisbon | 377 | 88% | 49% | 68% |
| Cafes, Leeds | 688 | 93% | 20% | 8% |

Coverage of names and locations is good in well-mapped cities and thinner elsewhere; contact fields vary a lot by city (68% of rows have a phone in Lisbon, 8% in Leeds). Use this for the list and the map, then visit each business's own public website for contact details. It is a free first pass, not a like-for-like replacement for a maps listing with reviews and phone numbers.

## Routes (free first)

1. `overpass-public` (free): `python3 code/osm_leads.py --area "<city, country>" --kind <kind> --out leads.csv`.

## Steps

1. Pick the kind: `python3 code/osm_leads.py --kinds` (32 built in), or any OSM tag with `--tag shop=bakery`.
2. Run: `python3 code/osm_leads.py --area "Manchester, UK" --kind dentist,pharmacy --country-code +44 --out leads.csv`.
   The summary line on stderr gives counts and field coverage.
3. Only rows you can contact: add `--require phone` or `--require website`.
4. Area not found or too large: use `--bbox south,west,north,east`.
5. Keep the first line of the CSV (the OpenStreetMap credit) wherever the list goes.

## Edge cases

- The public Overpass servers sometimes answer HTTP 200 with an HTML error page when overloaded. The tool detects that, tries the next server, never caches an error, and tells you which server said what.
- Results are cached for a day in `~/.cache/osm-business-leads` so repeated runs do not load the shared servers.
- Buildings and areas (ways, relations) are reduced to their centre point.
- Duplicates: the same name within 60 m, or the same phone number, are merged, keeping the fuller record.
- Phone numbers: international numbers become `+digits`; national ones get the country code only if you pass `--country-code`.

## Rules for this data

- Licence: Open Database License 1.0. Credit "(c) OpenStreetMap contributors"; if you publish a database derived from it, it must stay under ODbL.
- Usage policies: Nominatim allows at most one request a second with an identifying User-Agent (the tool makes one per area and caches it). Overpass public servers are a shared community resource: one area at a time, no bulk country-wide pulls (download a regional extract for that).
- Businesses and public places only. Do not use it to build lists of private individuals. Where a row is a sole trader, its contact details are personal data in the EU/UK and similar laws: have a lawful purpose, keep it only as long as needed, and honour removal requests.

## Don'ts

- Don't hammer the public servers or run many areas in parallel.
- Don't strip the attribution line.
- Don't treat a missing phone as "no phone": it only means no mapper added it.

## Evidence

`examples/lisbon-dentists-pharmacies.csv` (377 rows) and `examples/leeds-cafes.csv` (688 rows) are the live runs behind the table above, with their summary lines next to them.

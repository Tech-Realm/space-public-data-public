#!/usr/bin/env python3
"""osm_leads.py: a list of businesses in an area from OpenStreetMap, with no API key and no paid places API.

  osm_leads.py --area "Manchester, UK" --kind dentist --out dentists.csv
  osm_leads.py --area "Leeds, UK" --kind cafe,restaurant --require phone,website --out leads.csv
  osm_leads.py --bbox 38.70,-9.20,38.78,-9.10 --tag shop=bakery --out bakeries.csv
  osm_leads.py --kinds                      # list the built-in kinds
  osm_leads.py --from-json saved.json --out x.csv   # re-run the cleaning on a saved Overpass answer (offline)

Steps it does: geocode the area name to an OSM area (Nominatim, 1 request), ask Overpass for nodes/ways/relations
with the tags of that kind, then clean: one row per business, centre point for buildings, phone numbers normalised,
websites tidied, address joined, duplicates (same name within 60 m, or same phone) merged, completeness score.
Businesses only: the query never asks for people, and rows are places with a public name.

Data (c) OpenStreetMap contributors, ODbL 1.0: say so wherever you publish or pass on the list (the CSV carries the
line, keep it). Usage policies: one Nominatim request per second with a real User-Agent; Overpass public servers are
shared, so one area at a time, results cached on disk for a day. Stdlib only.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "osm-business-leads/1.0 (LogicPacks pack; contact: the person running it)"
NOMINATIM = os.environ.get("OSM_NOMINATIM", "https://nominatim.openstreetmap.org/search")
OVERPASS = [u for u in os.environ.get("OSM_OVERPASS", "https://overpass-api.de/api/interpreter,https://maps.mail.ru/osm/tools/overpass/api/interpreter").split(",") if u]
CACHE = os.path.expanduser(os.environ.get("OSM_CACHE", "~/.cache/osm-business-leads"))
KINDS = {
    "restaurant": ["amenity=restaurant"], "cafe": ["amenity=cafe"], "fast_food": ["amenity=fast_food"], "bar": ["amenity=bar", "amenity=pub"],
    "bakery": ["shop=bakery"], "supermarket": ["shop=supermarket", "shop=convenience"], "pharmacy": ["amenity=pharmacy"],
    "dentist": ["amenity=dentist", "healthcare=dentist"], "doctor": ["amenity=doctors", "amenity=clinic", "healthcare=doctor"],
    "hospital": ["amenity=hospital"], "vet": ["amenity=veterinary"], "gym": ["leisure=fitness_centre"],
    "salon": ["shop=hairdresser", "shop=beauty"], "hotel": ["tourism=hotel", "tourism=guest_house"],
    "school": ["amenity=school", "amenity=college", "amenity=university"], "bank": ["amenity=bank"],
    "car_repair": ["shop=car_repair"], "car_dealer": ["shop=car"], "clothes": ["shop=clothes"], "electronics": ["shop=electronics", "shop=mobile_phone"],
    "furniture": ["shop=furniture"], "hardware": ["shop=hardware", "shop=doityourself"], "real_estate": ["office=estate_agent"],
    "lawyer": ["office=lawyer"], "accountant": ["office=accountant"], "it_company": ["office=it", "office=company"],
    "coworking": ["amenity=coworking_space", "office=coworking"], "travel_agent": ["shop=travel_agency"], "florist": ["shop=florist"],
    "optician": ["shop=optician"], "laundry": ["shop=laundry", "shop=dry_cleaning"], "fuel": ["amenity=fuel"],
}


def http(url, data=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cached(key, fn, ttl=86400):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < ttl:
        return open(p, encoding="utf-8").read()
    t = fn()
    open(p, "w", encoding="utf-8").write(t)
    return t


def area_id(name):
    js = json.loads(cached("nominatim:" + name, lambda: http(NOMINATIM + "?" + urllib.parse.urlencode({"q": name, "format": "jsonv2", "limit": 5}))))
    for r in js:
        if r.get("osm_type") == "relation":
            return 3600000000 + int(r["osm_id"]), r.get("display_name")
        if r.get("osm_type") == "way":
            return 2400000000 + int(r["osm_id"]), r.get("display_name")
    raise SystemExit("could not find an area called %r: try a fuller name, or use --bbox south,west,north,east" % name)


def build_query(tags, area=None, bbox=None, limit=0):
    scope = "(area.a)" if area else "(%s)" % ",".join("%.6f" % x for x in bbox)
    parts = []
    for t in tags:
        k, _, v = t.partition("=")
        if not re.fullmatch(r"[\w:]+", k) or not re.fullmatch(r"[\w:;\- ]*", v):
            raise SystemExit("bad tag %r (use key=value)" % t)
        sel = '["%s"="%s"]' % (k, v) if v else '["%s"]' % k
        parts.append('nwr%s["name"]%s;' % (sel, scope))
    head = "[out:json][timeout:90];" + ("area(%d)->.a;" % area if area else "")
    return head + "(" + "".join(parts) + ");out center tags%s;" % (" %d" % limit if limit else "")


def overpass(q):
    def go():
        last = []
        for u in OVERPASS:
            try:
                t = http(u, data=urllib.parse.urlencode({"data": q}).encode(), timeout=150)
                if not t.lstrip().startswith("{"):     # the public servers answer 200 with an HTML error page when overloaded
                    raise OSError("server error page: " + re.sub(r"<[^>]+>|\s+", " ", t)[-160:].strip())
                return t
            except Exception as e:  # noqa: BLE001  try the next public server
                last.append("%s: %s" % (urllib.parse.urlparse(u).netloc, str(e)[:120]))
                time.sleep(2)
        raise SystemExit("Overpass did not answer (%s). The public servers are shared: wait a minute and retry." % "; ".join(last))
    return cached("overpass:" + q, go)


def phone(raw, cc=""):
    """Digits with a leading + when the number is international; national numbers get the country code if given."""
    if not raw:
        return ""
    first = re.split(r"[;,/]| or ", raw)[0]
    d = re.sub(r"[^\d+]", "", first)
    if d.startswith("00"):
        d = "+" + d[2:]
    if d.startswith("+"):
        return "+" + re.sub(r"\D", "", d) if 8 <= len(re.sub(r"\D", "", d)) <= 15 else ""
    d = re.sub(r"\D", "", d)
    if cc and d.startswith("0"):
        d = cc.lstrip("+") + d[1:]
        return "+" + d
    return d if 6 <= len(d) <= 15 else ""


def site(raw):
    if not raw:
        return ""
    u = raw.strip().split(";")[0].strip()
    if not re.match(r"https?://", u, re.I):
        u = "https://" + u
    return u.rstrip("/") if re.match(r"https?://[\w.\-]+\.[a-z]{2,}", u, re.I) else ""


def dist_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))


def clean(elements, cc=""):
    rows = []
    for e in elements:
        t = e.get("tags") or {}
        name = (t.get("name") or "").strip()
        lat, lon = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if not name or lat is None:
            continue
        cat = next(("%s=%s" % (k, t[k]) for k in ("amenity", "shop", "office", "healthcare", "tourism", "leisure", "craft") if t.get(k)), "")
        addr = ", ".join(x for x in (" ".join(y for y in (t.get("addr:housenumber"), t.get("addr:street")) if y),
                                     t.get("addr:suburb"), t.get("addr:city"), t.get("addr:postcode")) if x)
        r = {"name": name, "category": cat, "phone": phone(t.get("phone") or t.get("contact:phone") or t.get("contact:mobile"), cc),
             "website": site(t.get("website") or t.get("contact:website") or t.get("url")),
             "email": (t.get("email") or t.get("contact:email") or "").split(";")[0].strip(),
             "address": addr, "opening_hours": t.get("opening_hours", ""), "lat": round(float(lat), 6), "lon": round(float(lon), 6),
             "brand": t.get("brand", ""), "osm": "https://www.openstreetmap.org/%s/%s" % (e.get("type"), e.get("id"))}
        r["completeness"] = sum(bool(r[k]) for k in ("phone", "website", "email", "address", "opening_hours"))
        rows.append(r)
    rows.sort(key=lambda r: (-r["completeness"], r["name"].lower()))
    out = []
    for r in rows:                     # richer rows first, so a duplicate keeps the fuller record
        dup = next((o for o in out if (r["phone"] and r["phone"] == o["phone"]) or
                    (r["name"].lower() == o["name"].lower() and dist_m((r["lat"], r["lon"]), (o["lat"], o["lon"])) < 60)), None)
        if dup:
            for k in ("phone", "website", "email", "address", "opening_hours"):
                dup[k] = dup[k] or r[k]
            dup["completeness"] = sum(bool(dup[k]) for k in ("phone", "website", "email", "address", "opening_hours"))
        else:
            out.append(r)
    out.sort(key=lambda r: (-r["completeness"], r["name"].lower()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--area")
    ap.add_argument("--bbox", help="south,west,north,east")
    ap.add_argument("--kind", default="", help="comma list of built-in kinds (see --kinds)")
    ap.add_argument("--tag", action="append", default=[], help="raw OSM tag key=value (repeatable)")
    ap.add_argument("--require", default="", help="keep only rows that have these fields, e.g. phone,website")
    ap.add_argument("--country-code", default="", help="e.g. +44: added to national phone numbers")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--from-json", help="a saved Overpass JSON answer (no network)")
    ap.add_argument("--save-json", help="also save the raw Overpass answer here")
    ap.add_argument("--out", default="-")
    ap.add_argument("--kinds", action="store_true")
    a = ap.parse_args()
    if a.kinds:
        print("\n".join("%-14s %s" % (k, ", ".join(v)) for k, v in sorted(KINDS.items())))
        return
    label = a.area or a.bbox or a.from_json
    if a.from_json:
        raw = open(a.from_json, encoding="utf-8").read()
    else:
        tags = list(a.tag)
        for k in [x for x in a.kind.split(",") if x]:
            if k not in KINDS:
                sys.exit("unknown kind %r; run --kinds, or pass --tag key=value" % k)
            tags += KINDS[k]
        if not tags or not (a.area or a.bbox):
            ap.error("give --area or --bbox, and --kind or --tag")
        if a.area:
            aid, label = area_id(a.area)
            raw = overpass(build_query(tags, area=aid, limit=a.limit))
        else:
            raw = overpass(build_query(tags, bbox=[float(x) for x in a.bbox.split(",")], limit=a.limit))
        if a.save_json:
            open(a.save_json, "w", encoding="utf-8").write(raw)
    els = json.loads(raw).get("elements") or []
    rows = clean(els, a.country_code)
    need = [x for x in a.require.split(",") if x]
    kept = [r for r in rows if all(r.get(k) for k in need)]
    cols = ["name", "category", "phone", "website", "email", "address", "opening_hours", "lat", "lon", "brand", "completeness", "osm"]
    f = sys.stdout if a.out == "-" else open(a.out, "w", newline="", encoding="utf-8")
    f.write("# Data (c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright\n")
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(kept)
    if f is not sys.stdout:
        f.close()
    n = len(kept) or 1
    print("%d businesses in %s (%d raw elements, %d after merge); with phone %d%%, website %d%%, address %d%%" % (
        len(kept), label, len(els), len(rows), 100 * sum(bool(r["phone"]) for r in kept) // n,
        100 * sum(bool(r["website"]) for r in kept) // n, 100 * sum(bool(r["address"]) for r in kept) // n), file=sys.stderr)


if __name__ == "__main__":
    main()

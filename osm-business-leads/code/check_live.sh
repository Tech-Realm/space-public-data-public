#!/bin/sh
# Live check on a few streets of a well-mapped city centre. The public Overpass servers are shared and sometimes busy,
# so it tries up to 4 times before failing.
here="$(cd "$(dirname "$0")" && pwd)"
export OSM_CACHE="$(mktemp -d)"
for i in 1 2 3 4; do
  n=$(python3 "$here/osm_leads.py" --bbox 53.795,-1.550,53.801,-1.540 --kind cafe,restaurant --out - 2>/dev/null | grep -c "openstreetmap.org/")
  if [ "${n:-0}" -ge 5 ]; then echo "live ok: businesses found"; rm -rf "$OSM_CACHE"; exit 0; fi
  sleep $((i * 8))
done
rm -rf "$OSM_CACHE"; echo "live failed"; exit 1

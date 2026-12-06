#!/usr/bin/env python3
"""Offline check: run the cleaner on the recorded Overpass sample and assert the merge, normalising and ordering."""
import csv, json, os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
fx = os.path.join(here, "..", "outcome", "fixtures", "overpass-sample.json")
out = os.path.join(tempfile.mkdtemp(), "out.csv")
p = subprocess.run([sys.executable, os.path.join(here, "osm_leads.py"), "--from-json", fx, "--out", out],
                   capture_output=True, text=True)
assert p.returncode == 0, p.stderr
lines = open(out, encoding="utf-8").read().splitlines()
assert lines[0].startswith("# Data (c) OpenStreetMap contributors, ODbL 1.0"), lines[0]
rows = list(csv.DictReader(lines[1:]))
raw = json.load(open(fx, encoding="utf-8"))["elements"]
assert len(raw) == 13 and len(rows) == 11, (len(raw), len(rows))           # 1 duplicate merged, 1 unnamed dropped
assert all(r["name"] and r["lat"] and r["osm"].startswith("https://www.openstreetmap.org/") for r in rows)
scores = [int(r["completeness"]) for r in rows]
assert scores == sorted(scores, reverse=True), scores                      # fullest records first
assert all(r["phone"] == "" or r["phone"].startswith("+") for r in rows), [r["phone"] for r in rows]
top = rows[0]
assert top["opening_hours"] and top["phone"], top                          # the duplicate did not overwrite the fuller record
req = subprocess.run([sys.executable, os.path.join(here, "osm_leads.py"), "--from-json", fx, "--require", "phone,website", "--out", "-"],
                     capture_output=True, text=True).stdout.splitlines()
assert 2 <= len(req) - 2 < len(rows), len(req)
print("fixture ok: 13 elements -> 11 businesses, duplicate merged, unnamed dropped, phones normalised")

# Evidence: osm-business-leads

Recorded by `lp pack check` on the author machine (lp 1.0.7). Re-run it yourself: `logicpacks pack check osm-business-leads`.

## Checks

```yaml
checks:
  - name: clean-merge-normalise-fixture
    run: "python3 code/check_fixture.py"
    expect_stdout: "fixture ok: 13 elements -> 11 businesses, duplicate merged, unnamed dropped, phones normalised"
    expect_exit: 0
    timeout: 120
    network: false
  - name: query-builder-and-kinds
    run: "python3 -c \"import sys;sys.path.insert(0,'code');import osm_leads as o;q=o.build_query(o.KINDS['cafe'],bbox=[1,2,3,4],limit=5);assert q=='[out:json][timeout:90];(nwr[\\\"amenity\\\"=\\\"cafe\\\"][\\\"name\\\"](1.000000,2.000000,3.000000,4.000000););out center tags 5;',q;assert o.phone('0210 1112222','+351')=='+3512101112222' and o.site('example.com/')=='https://example.com';print(len(o.KINDS),'kinds ok')\""
    expect_stdout: "32 kinds ok"
    expect_exit: 0
    timeout: 120
    network: false
  - name: live-small-bbox
    run: "sh code/check_live.sh"
    expect_stdout: "live ok: businesses found"
    expect_exit: 0
    timeout: 300
    network: true
rubric:
  - "A real city query returns a plausible list with the OpenStreetMap credit line first."
```

## Version 1.0.0: 6 of 10 recorded runs passed

| when | route | inputs | env | result | secs |
|---|---|---|---|---|---|
| 2026-12-06T15:21:02 | overpass-public | default | darwin-a8f040c2 | FAIL | 14.6 |
| 2026-12-06T15:21:10 | overpass-public | default | darwin-a8f040c2 | FAIL | 5.8 |
| 2026-12-06T15:21:58 | overpass-public | default | darwin-a8f040c2 | FAIL | 31.41 |
| 2026-12-06T15:22:46 | overpass-public | default | darwin-a8f040c2 | FAIL | 43.49 |
| 2026-12-06T15:27:04 | overpass-public | default | darwin-a8f040c2 | PASS | 70.98 |
| 2026-12-06T15:27:59 | overpass-public | default | darwin-a8f040c2 | PASS | 55.51 |
| 2026-12-06T15:28:12 | overpass-public | default | darwin-a8f040c2 | PASS | 12.2 |
| 2026-12-06T15:41:57 | overpass-public | default | darwin-a8f040c2 | PASS | 45.36 |
| 2026-12-06T15:42:44 | overpass-public | default | darwin-a8f040c2 | PASS | 47.0 |
| 2026-12-06T15:44:39 | overpass-public | default | darwin-a8f040c2 | PASS | 114.39 |

## Inputs (fixtures)

- `outcome/fixtures/overpass-sample.json`


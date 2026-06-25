#!/usr/bin/env python3
"""Global v2.1 run with v1.3 fixed engine + per-region breakdown."""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import json, time, math
from collections import defaultdict

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)
from .okada_stress_tensor_v1_1 import dcfs, classify, haversine_km

print('GLOBAL v2.1 — Fixed s_vec + or-default + date-line')
print('=' * 55, flush=True)

cat_path = os.path.join(_PROJECT_ROOT, 'data', 'full_catalog.json')
try:
    with open(cat_path, encoding='utf-8') as f:
        cat = json.load(f)
except FileNotFoundError:
    print(f'ERROR: Catalog not found at {cat_path}')
    print('Run "python data/build_unified_catalog.py" first.')
    import sys; sys.exit(1)

# Region boxes (with Kamchatka date-line fix)
REGION_BOXES = {
    'Nankai-Trough': (30, 36, 130, 140),
    'Japan-Kuril': (25, 50, 130, 155),
    'Chile-Peru': (-55, -5, -80, -65),
    'Cascadia': (40, 50, -130, -120),
    'Alaska': (50, 65, -170, -130),
    'Sumatra-Andaman': (-15, 20, 90, 110),
    'Philippines-Marianas': (-5, 25, 120, 150),
    'Tonga-Kermadec': (-40, -15, -180, -170),
    'Mexico': (10, 25, -110, -95),
    'Caribbean': (10, 22, -90, -60),
    'Vanuatu': (-25, -10, 165, 175),
    'NewGuinea-Solomon': (-15, 0, 140, 165),
    'Indonesia-Banda': (-15, 5, 110, 135),
    'Kamchatka-Aleutian': (45, 65, 155, -170),
}

def in_box(lat, lon, box):
    lat_ok = box[0] <= lat <= box[1]
    if box[2] <= box[3]:
        lon_ok = box[2] <= lon <= box[3]
    else:
        lon_ok = lon >= box[2] or lon <= box[3]
    return lat_ok and lon_ok

# Assign regions
for e in cat:
    for rgn, box in REGION_BOXES.items():
        if in_box(e['lat'], e['lon'], box):
            e['region'] = rgn
            break
    else:
        e['region'] = None

usable = [e for e in cat if e['mag'] >= 7.0 and e.get('lat') and e.get('lon')]
t1 = [e for e in usable if e['mag'] >= 8.0]

print(f'Usable: {len(usable)}, T1 sources: {len(t1)}', flush=True)

# Per-region event count (pre-fix vs post-fix comparison)
print('\nPer-region event counts:')
for rgn in sorted(s for s in set(e.get('region','?') for e in usable) if s is not None):
    n = sum(1 for e in usable if e.get('region') == rgn)
    if rgn:
        print(f'  {rgn:25s}: {n:3d} events')

# Stress transfer
results = []
t_start = time.time()
n_total = len(t1) * len(usable)
reported = 0

for src in t1:
    for rec in usable:
        if rec['year'] <= src['year']:
            continue
        dist = haversine_km(src['lat'], src['lon'], rec['lat'], rec['lon'])
        if dist < 0.5:
            continue
        cff = dcfs(src, rec)
        results.append({
            'src_year': src['year'], 'src_mag': round(src['mag'], 1),
            'src_lat': round(src['lat'], 1), 'src_lon': round(src['lon'], 1),
            'src_region': src.get('region'),
            'rec_year': rec['year'], 'rec_mag': round(rec['mag'], 1),
            'rec_lat': round(rec['lat'], 1), 'rec_lon': round(rec['lon'], 1),
            'rec_region': rec.get('region'),
            'dcfs_kPa': round(cff, 1), 'type': classify(cff),
            'dist_km': round(dist, 0), 'gap_yr': rec['year'] - src['year'],
        })

# Stats
region_stats = defaultdict(lambda: {'total':0,'trig':0,'shad':0,'sum_kPa':0.0,'trig_srcs':defaultdict(int)})
for r in results:
    rr = r['rec_region'] or 'Unknown'
    region_stats[rr]['total'] += 1
    region_stats[rr]['sum_kPa'] += r['dcfs_kPa']
    if r['type'] == 'TRIGGER':
        region_stats[rr]['trig'] += 1
        src_key = f"{r['src_year']} M{r['src_mag']:.1f}"
        region_stats[rr]['trig_srcs'][src_key] += 1
    elif r['type'] == 'SHADOW':
        region_stats[rr]['shad'] += 1

total_trig = sum(r['type']=='TRIGGER' for r in results)
total_shad = sum(r['type']=='SHADOW' for r in results)
elapsed = time.time() - t_start

print(f'\nTotal: {len(results)} interactions, {total_trig} TRIGGER, {total_shad} SHADOW')
print(f'Elapsed: {elapsed:.0f}s')
print(f'\n{"Region":25s} {"Pairs":>6s} {"Trig":>5s} {"Shad":>5s} {"Prob":>7s} {"Sum kPa":>8s} {"Top sources":20s}')
print('-' * 85)

for rr in sorted(region_stats.keys(), key=lambda x: -region_stats[x]['trig']):
    s = region_stats[rr]
    prob = 100 * s['trig'] / s['total'] if s['total'] > 0 else 0
    top_srcs = sorted(s['trig_srcs'].items(), key=lambda x: -x[1])[:2]
    src_str = ' '.join(f'{y}({c})' for y, c in top_srcs) if top_srcs else '-'
    print(f'{rr:25s} {s["total"]:>6d} {s["trig"]:>5d} {s["shad"]:>5d} {prob:>6.3f}% {s["sum_kPa"]:>+8.1f} {src_str}')

# Save
out_path = os.path.join(_PROJECT_ROOT, 'data', 'interactions_global_v2_1.json')
json.dump(results, open(out_path, 'w', encoding='utf-8'), indent=2)
print(f'\nSaved: {out_path}')

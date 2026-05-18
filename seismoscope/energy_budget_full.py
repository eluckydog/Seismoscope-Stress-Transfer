"""Energy budget with full catalog (869-2026)."""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import json, math, numpy as np
from collections import defaultdict

SHEAR_MOD = 3.0e10
def moment(mag): return 10**(1.5 * mag + 9.05)
def to_mw(m): return 2/3 * (math.log10(max(m, 1)) - 9.05)

REGIONS = {
    'Nankai-Trough': {'c': 50, 'L': 700, 'W': 150},
    'Chile-Peru':    {'c': 74, 'L': 4000, 'W': 200},
    'Cascadia':      {'c': 40, 'L': 1000, 'W': 150},
    'Alaska':        {'c': 60, 'L': 2000, 'W': 150},
    'Sumatra-Andaman':{'c': 45, 'L': 2500, 'W': 150},
}
REGION_BOXES = {
    'Nankai-Trough': (30, 36, 130, 140),
    'Chile-Peru': (-55, -5, -80, -65),
    'Cascadia': (40, 50, -130, -120),
    'Alaska': (50, 65, -170, -130),
    'Sumatra-Andaman': (-15, 20, 90, 110),
}
def in_box(lat, lon, box):
    return box[0] <= lat <= box[1] and box[2] <= lon <= box[3]

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)

cat_path = os.path.join(_PROJECT_ROOT, 'data', 'full_catalog.json')
with open(cat_path, encoding='utf-8') as f:
    cat = json.load(f)

print('ENERGY BUDGET - Full Catalog (historical+instrumental)')
print('=' * 75)

for name, cfg in REGIONS.items():
    box = REGION_BOXES[name]
    events = [e for e in cat if in_box(e['lat'], e['lon'], box)]
    if not events:
        print(f'\n{name}: no events in box')
        continue
    
    min_y = min(e['year'] for e in events)
    max_y = max(e['year'] for e in events)
    span = max_y - min_y + 1
    total_mom = sum(moment(e['mag']) for e in events)
    total_mw = to_mw(total_mom)
    
    print(f'\n{"-" * 75}')
    print(f'{name} ({min_y}-{max_y}, {span} yr)')
    print(f'{"-" * 75}')
    print(f'  Events: {len(events)} M7+')
    
    # Source breakdown
    for src_name in ['historical_est', 'ISC_GEM', 'USGS_MT']:
        subset = [e for e in events if e.get('source') == src_name]
        if subset:
            sm = sum(moment(e['mag']) for e in subset)
            print(f'  {src_name:15s}: {len(subset):3d} events, {100*sm/total_mom:.0f}% of moment')
    
    for e in sorted(events, key=lambda x: -moment(x['mag']))[:6]:
        pct = 100 * moment(e['mag']) / total_mom
        src = e.get('source', '?')[:8]
        print(f'    {e["year"]:4d} M{e["mag"]:.1f} [{src:>8s}]: {pct:5.1f}%')
    
    L = cfg['L']; W = cfg['W']; V = cfg['c'] / 1000.0
    area = L * W * 1e6
    rate = SHEAR_MOD * area * V
    
    print(f'  Converge: {cfg["c"]} mm/yr, area: {area/1e6:.0f} km2')
    
    for coup in [0.3, 0.5, 0.7]:
        acc = rate * span * coup
        deficit = acc - total_mom
        if deficit > 0:
            status = f'赤字 +{to_mw(deficit):.1f} Mw'
        else:
            status = f'溢出 {to_mw(abs(deficit)):.1f} Mw'
        print(f'  {coup*100:.0f}% 耦合: 累积 Mw {to_mw(acc):.1f}, 释放 {100*total_mom/acc:.0f}%, {status}')

print(f'\n{"=" * 75}')

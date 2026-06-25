#!/usr/bin/env python3
"""
Build unified earthquake catalog from USGS MT + ISC-GEM + historical sources.

Usage:
    python build_unified_catalog.py
        (loads source data from data/source/ and outputs to data/)

    python build_unified_catalog.py --source-dir /path/to/source --output /path/to/catalog.json
        (custom paths)
"""
import json, sys, os, argparse; sys.stdout.reconfigure(encoding='utf-8')
import math
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)

# Parse CLI
parser = argparse.ArgumentParser(description='Build unified earthquake catalog')
parser.add_argument('--source-dir', default=os.path.join(SCRIPT_DIR, 'source'),
                    help='Directory containing m7plus_catalog.json and global_m7_mt.json')
parser.add_argument('--output', default=os.path.join(PROJECT_ROOT, 'data', 'full_catalog.json'),
                    help='Output path for unified catalog')
args = parser.parse_args()

# Regional default geometry (strike, dip, rake)
REGIONAL_GEOM = {
    'Alaska': (220, 15, 90),
    'Kamchatka-Aleutian': (250, 20, 90),
    'Japan-Kuril': (195, 20, 80),
    'Nankai-Trough': (240, 15, 90),
    'Philippines-Marianas': (45, 30, 90),
    'Sumatra-Andaman': (330, 15, 110),
    'Indonesia-Banda': (300, 30, 90),
    'NewGuinea-Solomon': (135, 30, 90),
    'Vanuatu': (175, 30, 90),
    'Tonga-Kermadec': (195, 30, 90),
    'Mexico': (280, 20, 90),
    'Caribbean': (260, 30, 90),
    'Chile-Peru': (10, 15, 110),
    'Scotia': (55, 30, 90),
    'Mediterranean': (0, 45, 90),
    'China_Intraplate': (0, 70, 0),
    'Himalayas': (100, 10, 90),
    'Caribbean': (260, 30, 90),
}

SUBDUCTION_BOXES = {
    'Alaska': (50, 65, -170, -130),
    'Kamchatka-Aleutian': (45, 65, 155, -170),
    'Japan-Kuril': (25, 50, 130, 155),
    'Philippines-Marianas': (-5, 25, 120, 150),
    'Sumatra-Andaman': (-15, 20, 90, 110),
    'Indonesia-Banda': (-15, 5, 110, 135),
    'NewGuinea-Solomon': (-15, 0, 140, 165),
    'Vanuatu': (-25, -10, 165, 175),
    'Tonga-Kermadec': (-40, -15, -180, -170),
    'Mexico': (10, 25, -110, -95),
    'Caribbean': (10, 22, -85, -60),
    'Chile-Peru': (-55, -5, -80, -65),
    'Scotia': (-65, -50, -70, -30),
}

# Special Nankai box
NANKAI_LAT_MIN, NANKAI_LAT_MAX = 30, 36
NANKAI_LON_MIN, NANKAI_LON_MAX = 130, 140

def assign_region(lat, lon):
    if NANKAI_LAT_MIN <= lat <= NANKAI_LAT_MAX and NANKAI_LON_MIN <= lon <= NANKAI_LON_MAX:
        return 'Nankai-Trough'
    for rgn, (lat_min, lat_max, lon_min, lon_max) in SUBDUCTION_BOXES.items():
        if lat_min <= lat <= lat_max and lon_min <= lon <= lon_max:
            return rgn
    return None

# Load source catalogs
isc_path = os.path.join(args.source_dir, 'm7plus_catalog.json')
usgs_path = os.path.join(args.source_dir, 'global_m7_mt.json')

try:
    with open(isc_path, encoding='utf-8') as f:
        isc_cat = json.load(f)
except FileNotFoundError:
    print(f'ERROR: ISC-GEM catalog not found at {isc_path}')
    print('Download from https://www.isc.ac.uk/iscgem/ and place in data/source/')
    sys.exit(1)

try:
    with open(usgs_path, encoding='utf-8') as f:
        usgs_cat = json.load(f)
except FileNotFoundError:
    print(f'ERROR: USGS MT catalog not found at {usgs_path}')
    print('Run fetch_mt_batch.py to download or place pre-fetched data in data/source/')
    sys.exit(1)

# Build unified catalog
unified = {}
added_regions = defaultdict(int)

for e in usgs_cat:
    eid = e.get('id') or f"usgs_{e['lat']}_{e['lon']}_{e['year']}"
    unified[eid] = {
        'id': eid, 'lat': e['lat'], 'lon': e['lon'], 'depth': e.get('depth', 10),
        'year': e['year'], 'mag': e['mag'],
        'strike': e.get('strike'), 'dip': e.get('dip'), 'rake': e.get('rake'),
        'region': assign_region(e['lat'], e['lon']),
        'source': 'USGS_MT', 'place': e.get('place', ''),
    }
    added_regions[unified[eid]['region'] or 'Unknown'] += 1

for e in isc_cat:
    if e['year'] < 1976 and e['year'] >= 1900:
        alt_id = f"isc_{e['lat']}_{e['lon']}_{e['year']}_{e['mag']:.1f}"
        if alt_id in unified:
            continue
        region = assign_region(e['lat'], e['lon'])
        strike, dip, rake = REGIONAL_GEOM.get(region, (0, 30, 90))
        unified[alt_id] = {
            'id': alt_id, 'lat': e['lat'], 'lon': e['lon'], 'depth': e.get('depth', 10),
            'year': e['year'], 'mag': e['mag'],
            'strike': strike, 'dip': dip, 'rake': rake,
            'region': region, 'source': 'ISC_GEM', 'place': '',
        }
        added_regions[region or 'Unknown'] += 1

unified_list = sorted(unified.values(), key=lambda x: (x['year'], -x['mag']))
print(f'Unified catalog: {len(unified_list)} events')
print(f'  USGS_MT (1976+): {sum(1 for e in unified_list if e["source"]=="USGS_MT")}')
print(f'  ISC_GEM (pre-1976): {sum(1 for e in unified_list if e["source"]=="ISC_GEM")}')

# Save
os.makedirs(os.path.dirname(args.output), exist_ok=True)
json.dump(unified_list, open(args.output, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
print(f'Saved: {args.output}')

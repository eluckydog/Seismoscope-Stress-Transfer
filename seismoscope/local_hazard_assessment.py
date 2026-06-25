#!/usr/bin/env python3
"""
Seismic Hazard Local Assessment v1.0
Location → local catalog → energy budget + stress state + Bayesian fusion
Not a prediction. A hazard index based on physical observables.
"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import json, math, numpy as np
from collections import defaultdict
import os
from datetime import datetime, timezone, timedelta
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)
from .okada_stress_tensor_v1_1 import haversine_km, dcfs, classify

# ─── Constants ───
SHEAR_MOD = 3.0e10
DEFAULT_COUPLING = 0.5

def seismic_moment(mag):
    return 10**(1.5 * mag + 9.05)

def moment_to_mw(m):
    return 2/3 * (math.log10(max(m, 1)) - 9.05)

# ─── Load data ───
CATALOG_PATH = os.path.join(_PROJECT_ROOT, 'data', 'full_catalog.json')
INTERACTIONS_PATH = os.path.join(_PROJECT_ROOT, 'data', 'interactions_global_v2_1.json')

try:
    with open(CATALOG_PATH, encoding='utf-8') as f:
        FULL_CAT = json.load(f)
except FileNotFoundError:
    raise RuntimeError(
        f"Catalog not found: {CATALOG_PATH}\n"
        "Run 'python data/build_unified_catalog.py' first to generate "
        "the unified catalog.")

try:
    with open(INTERACTIONS_PATH, encoding='utf-8') as f:
        INTERACTIONS = json.load(f)
except FileNotFoundError:
    raise RuntimeError(
        f"Interactions file not found: {INTERACTIONS_PATH}\n"
        "Run 'python seismoscope/global_v2_1_run.py' first to compute "
        "the global stress interaction network.")

# ─── Regional constants (for coupling rate estimate) ───
REGIONAL_CONSTS = {
    'Nankai-Trough': (50, 700, 150, 0.7),
    'Chile-Peru': (74, 4000, 200, 0.5),
    'Cascadia': (40, 1000, 150, 0.7),
    'Alaska': (60, 2000, 150, 0.5),
    'Sumatra-Andaman': (45, 2500, 150, 0.5),
    'Japan-Kuril': (83, 2000, 150, 0.5),
    'Kamchatka-Aleutian': (70, 2000, 150, 0.5),
    'Philippines-Marianas': (60, 2000, 150, 0.4),
    'Tonga-Kermadec': (100, 2000, 150, 0.2),
    'Mexico': (50, 1500, 150, 0.4),
    'Caribbean': (20, 1200, 150, 0.3),
    'Vanuatu': (80, 1000, 150, 0.3),
    'NewGuinea-Solomon': (90, 1500, 150, 0.4),
    'Indonesia-Banda': (60, 1000, 150, 0.4),
    'Mediterranean': (10, 500, 100, 0.3),
    'Himalayas': (40, 2000, 150, 0.7),
    'China_Intraplate': (5, 2000, 100, 0.5),
}
# Smaller boxes first for region disambiguation
REGION_BOXES = {
    'Nankai-Trough': (30, 36, 130, 140),
    'Chile-Peru': (-55, -5, -80, -65),
    'Cascadia': (40, 50, -130, -120),
    'Japan-Kuril': (25, 50, 130, 155),
    'Alaska': (50, 65, -170, -130),
    'Sumatra-Andaman': (-15, 20, 90, 110),
    'Kamchatka-Aleutian': (45, 65, 155, -170),
    'Philippines-Marianas': (-5, 25, 120, 150),
    'Tonga-Kermadec': (-40, -15, -180, -170),
    'Mexico': (10, 25, -110, -95),
    'Caribbean': (10, 22, -90, -60),
    'Vanuatu': (-25, -10, 165, 175),
    'NewGuinea-Solomon': (-15, 0, 140, 165),
    'Indonesia-Banda': (-15, 5, 110, 135),
    'Mediterranean': (30, 50, -10, 40),
    'Himalayas': (26, 33, 75, 95),
    'China_Intraplate': (20, 45, 73, 125),
}
def in_box(lat, lon, box):
    lat_ok = box[0] <= lat <= box[1]
    if box[2] <= box[3]:
        lon_ok = box[2] <= lon <= box[3]
    else:
        lon_ok = lon >= box[2] or lon <= box[3]
    return lat_ok and lon_ok

def find_region(lat, lon):
    for rgn, box in REGION_BOXES.items():
        if in_box(lat, lon, box):
            return rgn
    return None

def assess_location(lat, lon, radius_km=200):
    """Main entry point."""
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S %Z')
    
    if radius_km <= 0:
        print('Error: radius_km must be positive')
        return None
    print(f'{"=" * 70}')
    print(f'SEISMIC HAZARD LOCAL ASSESSMENT')
    print(f'{"=" * 70}')
    print(f'Timestamp: {now}')
    print(f'Center: {lat:.2f}°, {lon:.2f}°')
    print(f'Radius: {radius_km} km')
    print(f'{"─" * 70}')

    # ─── 1. Local catalog ───
    local = []
    for e in FULL_CAT:
        d = haversine_km(lat, lon, e['lat'], e['lon'])
        if d <= radius_km:
            local.append({**e, 'dist_km': d})

    local.sort(key=lambda x: x['year'])
    print(f'\n1. LOCAL SEISMICITY: {len(local)} M6.5+ events within {radius_km} km')

    if len(local) < 2:
        print(f'  ⚠  Insufficient events ({len(local)} < 2) for statistical analysis')
        for e in local:
            src = f"[{e['source'][:8]}]"
            print(f'  {e["year"]} M{e["mag"]:.1f} {src} at {e["dist_km"]:.0f} km')
        return

    # ─── 2. Gutenberg-Richter ───
    min_mag = min(e['mag'] for e in local)
    max_mag = max(e['mag'] for e in local)

    # M ≥ threshold counts
    mags = sorted([e['mag'] for e in local], reverse=True)
    thresholds = np.arange(math.floor(min_mag), math.ceil(max_mag) + 0.5, 0.5)
    counts = []
    for t in thresholds:
        counts.append(sum(1 for m in mags if m >= t))

    # Linear fit for b-value (log10 N = a - b M)
    valid = [(t, c) for t, c in zip(thresholds, counts) if c >= 3]
    if len(valid) >= 3:
        x = np.array([v[0] for v in valid])
        y = np.log10([v[1] for v in valid])
        coeffs = np.polyfit(x, y, 1)
        b = -coeffs[0]
        a = coeffs[1]
    else:
        b, a = 1.0, 4.0

    print(f'\n2. GUTENBERG-RICHTER')
    print(f'  log10(N) = {a:.2f} - {b:.2f} × M')
    print(f'  b-value: {b:.3f}  (global subduction avg ~1.0)')
    print(f'  Mmax observed: M{max_mag:.1f}')

    # Detect region from center point
    best_region = find_region(lat, lon)

    # M2+ annual rate (extrapolated)
    n_years = max(e['year'] for e in local) - min(e['year'] for e in local) + 1
    # Observed M6.5+ rate (primary, from actual events)
    observed_m6 = sum(1 for e in local if e['mag'] >= 6.5)
    obs_rate_m6 = observed_m6 / n_years
    # M8+ from local b-value + M6.5 rate
    obs_rate_m8 = obs_rate_m6 * 10**(-b * 1.5) if b > 0 else obs_rate_m6 / 10
    # Regional prior (area-scaled) as floor
    if best_region and best_region in REGIONAL_CONSTS:
        r_conv, r_L, r_W, r_coup = REGIONAL_CONSTS[best_region]
        r_area_km2 = r_L * r_W
        local_area_km2 = math.pi * radius_km**2
        area_fraction = min(1.0, local_area_km2 / r_area_km2)
        r_rate_m8 = area_fraction * (1.0 / 80)
    else:
        r_rate_m8 = 0.005
    rate_m8 = max(obs_rate_m8, r_rate_m8 * 0.5)
    rate_m6 = max(obs_rate_m6, rate_m8 * 10)
    print(f'  M6.5+ rate: {rate_m6:.3f} / yr (recurrence ~{1/rate_m6:.0f} yr)')
    print(f'  M8+ rate: {rate_m8:.4f} / yr (recurrence ~{1/rate_m8:.0f} yr)')

    # ─── 3. Energy budget ───
    span = max(e['year'] for e in local) - min(e['year'] for e in local) + 1
    total_moment = sum(seismic_moment(e['mag']) for e in local)
    total_mw = moment_to_mw(total_moment)

    # Estimate plate convergence rate from nearest regional box


    if best_region and best_region in REGIONAL_CONSTS:
        conv, L, W, coup = REGIONAL_CONSTS[best_region]
        area_m2 = L * W * 1e6
        rate_yr = SHEAR_MOD * area_m2 * min(coup, 1.0) * (conv / 1000.0) * (1 / (L * W / (math.pi * radius_km**2)))
        # Scale by area ratio
        local_area = math.pi * (radius_km * 1000) ** 2
        area_ratio = local_area / area_m2
        local_rate_yr = SHEAR_MOD * local_area * min(coup, 1.0) * (conv / 1000.0)
    else:
        conv = 50  # fallback
        local_rate_yr = 1.0e20
        L, W, coup = radius_km * 2, 100, 0.5

    accumulated = local_rate_yr * span
    deficit = accumulated - total_moment
    coupling_ratio = total_moment / accumulated if accumulated > 0 else 0

    print(f'\n3. LOCAL ENERGY BUDGET')
    print(f'  Timespan: {min(e["year"] for e in local)}-{max(e["year"] for e in local)} ({span} yr)')
    print(f'  Total released: Mw {total_mw:.1f} ({total_moment:.2e} N·m)')
    print(f'  Estimated plate rate: {conv} mm/yr ({best_region or "default"})')

    if deficit > 0:
        print(f'  Energy deficit: +{moment_to_mw(deficit):.1f} Mw ({deficit:.2e} N·m) ← ACCUMULATING')
        status_energy = 'DEFICIT'
    else:
        print(f'  Energy surplus: {moment_to_mw(abs(deficit)):.1f} Mw (surplus)')
        status_energy = 'SURPLUS'

    print(f'  Coupling ratio (released/accumulated): {100*coupling_ratio:.0f}%')

    # Years since last major event
    m8_local = [e for e in local if e['mag'] >= 8.0]
    if m8_local:
        last_m8 = m8_local[-1]
        years_since = 2026 - last_m8['year']
        print(f'  Last M8+: {last_m8["year"]} M{last_m8["mag"]:.1f} ({years_since} yr ago)')
    else:
        m6_local = [e for e in local if e['mag'] >= 6.5]
        if m6_local:
            last_m6 = m6_local[-1]
            years_since = 2026 - last_m6['year']
            print(f'  Last M6.5+: {last_m6["year"]} M{last_m6["mag"]:.1f} ({years_since} yr ago)')

    # ─── 4. Stress state ───
    print(f'\n4. COULOMB STRESS STATE')

    # Local interactions where this area is receiver
    local_recv = [r for r in INTERACTIONS
                  if haversine_km(lat, lon, r['rec_lat'], r['rec_lon']) <= radius_km]
    local_src = [r for r in INTERACTIONS
                 if haversine_km(lat, lon, r['src_lat'], r['src_lon']) <= radius_km]

    sum_dcfs = sum(r['dcfs_kPa'] for r in local_recv)
    n_trig = sum(1 for r in local_recv if r['type'] == 'TRIGGER')
    n_shad = sum(1 for r in local_recv if r['type'] == 'SHADOW')

    print(f'  Receiving stress from: {len(local_recv)} interactions')
    print(f'  Cumulative ΔCFS: {sum_dcfs:+.1f} kPa')
    print(f'  TRIGGER events: {n_trig}  |  SHADOW events: {n_shad}')

    if sum_dcfs > 10:
        print(f'  Stress regime: TRIGGERING (net positive)')
        stress_factor = min(1.5, 1.0 + sum_dcfs / 500)
    elif sum_dcfs < -10:
        print(f'  Stress regime: SHADOW (net compression)')
        stress_factor = max(0.5, 1.0 + sum_dcfs / 500)
    else:
        print(f'  Stress regime: NEUTRAL')
        stress_factor = 1.0

    # ─── 5. Bayesian fusion ───
    print(f'\n5. BAYESIAN HAZARD INDEX')

    # Prior: Poisson probability of M≥6.5 in next 30 years
    lam = rate_m6 * 30  # expected count in 30 years
    prior_30 = 1 - math.exp(-lam)

    # Time-dependent adjustment: if last M8+ was long ago, hazard increases
    if m8_local:
        expected_interval = max(1 / max(rate_m8, 0.0001), 10)
        time_factor = min(3.0, years_since / expected_interval)
    elif m6_local:
        expected_interval = max(1 / max(rate_m6, 0.0001), 5)
        time_factor = min(2.0, years_since / expected_interval)
    else:
        time_factor = 1.0

    # Energy adjustment
    if deficit > 0:
        energy_factor = min(2.0, 1.0 + math.log10(max(deficit / 1.0e21, 1)))
    else:
        energy_factor = max(0.5, 1.0 - math.log10(max(abs(deficit) / 1.0e21, 1)))

    # Regional analog: what fraction of similar zones had M8+ after similar ΔCFS?
    if best_region:
        same_rgn = [r for r in INTERACTIONS if r.get('src_region') == best_region]
        triggered_pct = sum(1 for r in same_rgn if r['type'] == 'TRIGGER') / max(len(same_rgn), 1)
        analog_factor = min(2.0, 1.0 + triggered_pct * 10)
    else:
        analog_factor = 1.0

    # Posterior index (0-100 scale, relative within this zone's reference frame)
    hazard_index = prior_30 * 100 * stress_factor * energy_factor * analog_factor * time_factor
    # Cap at 90 for M8 recurrence zones (never 100)
    if rate_m8 < 0.1:
        hazard_index = min(90, hazard_index)
    else:
        hazard_index = min(100, hazard_index)
    hazard_index = max(0.1, hazard_index)

    print(f'  Poisson P(M6.5+ in 30 yrs): {100*prior_30:.1f}%')
    print(f'  Stress factor:  {stress_factor:.2f}')
    print(f'  Time factor:    {time_factor:.2f}')
    print(f'  Energy factor:  {energy_factor:.2f}')
    print(f'  Analog factor:  {analog_factor:.2f}')
    print(f'')
    print(f'  ╔══════════════════════════════════════════╗')
    print(f'  ║  HAZARD INDEX (relative, 0-100 scale)    ║')
    print(f'  ║                                          ║')
    print(f'  ║              {hazard_index:5.1f} / 100                  ║')
    print(f'  ║                                          ║')
    print(f'  ╚══════════════════════════════════════════╝')

    if hazard_index < 20:
        print(f'  Interpretation: LOW - well within recurrence interval')
    elif hazard_index < 40:
        print(f'  Interpretation: MODERATE - approaching mean recurrence')
    elif hazard_index < 60:
        print(f'  Interpretation: ELEVATED - past mean recurrence, stress building')
    elif hazard_index < 80:
        print(f'  Interpretation: HIGH - significant energy deficit + favorable stress')
    else:
        print(f'  Interpretation: VERY HIGH - multiple indicators aligned')

    # ─── 6. Regional analog ───
    print(f'\n6. REGIONAL ANALOGS')
    if best_region:
        print(f'  Primary analog: {best_region}')
        analogs = {
            'Caribbean': 'Strike-slip + Lesser Antilles subduction, slow loading (20mm/yr)',
        'Nankai-Trough': 'Regular M8+ every 100-150 yr, pure self-loading',
            'Chile-Peru': 'Frequent M8+ (19 yr avg), fast convergence, triggered cascade',
            'Cascadia': 'Very rare M9+ (500+ yr), slow loading, active ETS',
            'Japan-Kuril': 'M9 in 2011 cleared most locked patches',
            'Sumatra-Andaman': 'M9 in 2004 dominated, but 1833 also large',
            'Kamchatka-Aleutian': 'Active arc, 1952 M9.0, 2025 M8.8',
            'Alaska': '1964 M9.2 dominated, western Aleutians active',
        }
        if best_region in analogs:
            print(f'  → {analogs[best_region]}')

    print(f'\n{"=" * 70}')
    print(f'LIMITATIONS')
    print(f'  • Catalog completeness: pre-1976 sparse outside ISC-GEM')
    print(f'  • Focal mechanisms for pre-1976 events use regional defaults')
    print(f'  • Point-source approximation for DCFS (not finite-fault)')
    print(f'  • Bayesian priors are informative not predictive')
    print(f'  • This is a hazard INDEX, not a probability forecast')
    print(f'{"=" * 70}')

    return {
        'hazard_index': hazard_index,
        'n_events': len(local),
        'b_value': b,
        'deficit_mw': moment_to_mw(deficit) if deficit > 0 else -moment_to_mw(abs(deficit)),
        'stress_sum_kPa': sum_dcfs,
        'prior_30yr_pct': 100 * prior_30,
        'region': best_region,
        'recurrence_m6_yr': 1 / rate_m6,
        'recurrence_m8_yr': 1 / rate_m8,
    }

if __name__ == '__main__':
    # Demo: evaluate three well-known seismic gaps
    print('DEMO: 3 locations\n')
    for name, lat, lon in [
        ('Nankai Trough (Tokai)', 34.5, 138.0),
        ('Cascadia (Oregon coast)', 44.0, -124.5),
        ('Sumatra (Mentawai gap)', -2.0, 99.5),
    ]:
        print(f'\n>>> {name}')
        assess_location(lat, lon, 300)

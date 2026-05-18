#!/usr/bin/env python3
"""
Okada Stress Tensor Engine v1.4
v1.4 fix: strike-slip detection — SS events bypass empirical model, use tensor physics
v1.3 fix: fault normal formula, M0 constant 9.05, doc threshold 300km
- Point-source double-couple for FAR-FIELD (>500km): correct tensor physics with per-event MT
- Falls back to existing v5.1 empirical model for NEAR-FIELD (<500km)
"""

import math, numpy as np

SHEAR_MOD = 3.0e10
POISSON = 0.25
EARTH_R = 6371.0
DCFS_CLIP = 50.0
DCFS_FRIC = 0.4

# Strike-slip detection
def is_strike_slip(event):
    """True if event mechanism is primarily strike-slip (rake near 0° or ±180°)."""
    rake = event.get('rake')
    if rake is None:
        return False
    return abs(rake) < 30 or abs(rake - 180) < 30 or abs(rake + 180) < 30

def mechanism_tag(event):
    """Return mechanism type: 'SS', 'TF', 'NM', or '?'."""
    rake = event.get('rake')
    if rake is None:
        return '?'
    if abs(rake) < 30 or abs(rake - 180) < 30 or abs(rake + 180) < 30:
        return 'SS'  # strike-slip
    if rake > 30 and rake < 150:
        return 'TF'  # thrust / reverse
    if rake < -30 and rake > -150:
        return 'NM'  # normal
    return '?'

# ============================================================
# CORE STRESS TENSOR (same as before, correct 1/r³ scaling)
# ============================================================

def haversine_km(lat1, lon1, lat2, lon2):
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2)**2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2)**2)
    return 2 * EARTH_R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def azimuth_deg(lat1, lon1, lat2, lon2):
    dlon = math.radians(lon2 - lon1)
    lat1_r = math.radians(lat1)
    lat2_r = math.radians(lat2)
    x = math.sin(dlon) * math.cos(lat2_r)
    y = (math.cos(lat1_r) * math.sin(lat2_r) -
         math.sin(lat1_r) * math.cos(lat2_r) * math.cos(dlon))
    return (math.degrees(math.atan2(x, y)) + 360) % 360

def local_cartesian(lat0, lon0, lat, lon):
    d_km = haversine_km(lat0, lon0, lat, lon)
    az = azimuth_deg(lat0, lon0, lat, lon)
    return d_km * math.cos(math.radians(az)), d_km * math.sin(math.radians(az))

def moment_tensor(strike_deg, dip_deg, rake_deg, M0=1.0):
    s = math.radians(strike_deg)
    d = math.radians(dip_deg)
    r = math.radians(rake_deg)
    ss, cs = math.sin(s), math.cos(s)
    sd, cd = math.sin(d), math.cos(d)
    sr, cr = math.sin(r), math.cos(r)
    M_nn = -(sd * cr * math.sin(2*s) + math.sin(2*d) * sr * ss**2)
    M_ee =  (sd * cr * math.sin(2*s) - math.sin(2*d) * sr * cs**2)
    M_dd =  (math.sin(2*d) * sr)
    M_ne =  (sd * cr * math.cos(2*s) + 0.5 * math.sin(2*d) * sr * math.sin(2*s))
    M_nd = -(cd * cr * cs + math.cos(2*d) * sr * ss)
    M_ed = -(cd * cr * ss - math.cos(2*d) * sr * cs)
    return np.array([
        [M_nn, M_ne, M_nd],
        [M_ne, M_ee, M_ed],
        [M_nd, M_ed, M_dd]
    ]) * M0

def seismic_moment(magnitude):
    return 10**(1.5 * magnitude + 9.05)

def stress_from_dc(M, x_n, x_e, x_d):
    """Stress tensor (Pa) at (x_n, x_e, x_d) [meters] from a DC at origin."""
    x = np.array([x_n, x_e, x_d])
    r2 = np.dot(x, x)
    if r2 < 1e-6:
        return np.zeros((3, 3))
    r = math.sqrt(r2)
    r3 = r2 * r
    n = x / r
    nMn = np.dot(n, M @ n)
    Mn = M @ n
    sigma = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            term_near = -3.0 * n[i] * n[j] * nMn
            term_mid = -(n[i] * Mn[j] + n[j] * Mn[i])
            term_far = (1.0 if i == j else 0.0) * nMn + M[i, j]
            sigma[i, j] = (1.0 / (4.0 * math.pi * r3)) * (term_near + term_mid + term_far)
    return sigma

def coulomb_dcfs(sigma_pa, rec_strike_deg, rec_dip_deg, rec_rake_deg):
    """ΔCFF = Δτ + μ' Δσ_n (King et al. 1994). σ_n > 0 = tension = unclamping."""
    strike = math.radians(rec_strike_deg)
    dip = math.radians(rec_dip_deg)
    rake = math.radians(rec_rake_deg)
    s_vec = np.array([
         math.cos(rake)*math.cos(strike) + math.sin(rake)*math.sin(strike)*math.cos(dip),
         math.cos(rake)*math.sin(strike) - math.sin(rake)*math.cos(strike)*math.cos(dip),
        -math.sin(rake)*math.sin(dip)
    ])
    n_vec = np.array([
        -math.sin(dip)*math.sin(strike),
         math.sin(dip)*math.cos(strike),
        -math.cos(dip)
    ])
    sigma_n = np.dot(n_vec, sigma_pa @ n_vec)
    tau = np.dot(s_vec, sigma_pa @ n_vec)
    return tau + DCFS_FRIC * sigma_n  # Pa

# ============================================================
# FAR-FIELD COMPUTATION (point-source DC)
# ============================================================

def compute_dcfs_farfield(src, rec, force_tensor=False):
    """ΔCFS (kPa) for far-field interactions using point-source DC tensor.
    
    Args:
        src: source event dict
        rec: receiver event dict
        force_tensor: if True, skip distance/strike-slip logic and always use tensor
    """
    dist = haversine_km(src['lat'], src['lon'], rec['lat'], rec['lon'])
    if dist < 0.5:
        return 0.0
    
    M0 = seismic_moment(src['mag'])
    M = moment_tensor((src.get('strike', 0)), (src.get('dip', 30)), (src.get('rake', 90)), M0)
    
    rec_n_km, rec_e_km = local_cartesian(src['lat'], src['lon'], rec['lat'], rec['lon'])
    rec_d_km = -(src.get('depth', 10) - rec.get('depth', 10))
    
    # km → m
    sigma = stress_from_dc(M, rec_n_km * 1000, rec_e_km * 1000, rec_d_km * 1000)
    
    dcfs_pa = coulomb_dcfs(sigma, (rec.get('strike') or 0), (rec.get('dip') or 30), (rec.get('rake') or 90))
    dcfs_kpa = max(-DCFS_CLIP, min(DCFS_CLIP, dcfs_pa / 1000.0))
    return dcfs_kpa

# ============================================================
# V5.1 NEAR-FIELD EMPIRICAL MODEL (for close pairs)
# ============================================================

RUPTURE_DIRECTIVITY = {
    (2004,9.1):(1300,100),(1960,9.5):(800,200),(1964,9.2):(600,200),
    (2011,9.1):(400,100),(2010,8.8):(400,100),(2005,8.6):(200,100),
}

REGIONAL_STRIKES = {
    'Sumatra-Andaman':330,'Chile-Peru':10,'Japan-Kuril':195,
    'Alaska':220,'Kamchatka-Aleutian':250,'Philippines-Marianas':45,
    'Mexico':280,'Tonga-Kermadec':195,'NewGuinea-Solomon':135,
    'Indonesia-Banda':300,'Vanuatu':175,'Caribbean':260,'Scotia':55,
    'Cascadia':350,'Nankai-Trough':240,
    'Himalayas':100,'China_Intraplate':0,
}
VECO = 30

def along(l1, n1, l2, n2, st):
    d = haversine_km(l1, n1, l2, n2)
    a = azimuth_deg(l1, n1, l2, n2)
    r = ((a - st) + 180) % 360 - 180
    return d * math.cos(math.radians(r))

def ampl(m):
    return 40.0 * 10**(1.5 * (m - 9.0) * (2.0 / 3.0))

def tdec(g):
    if g <= VECO:
        return 1.0
    return 0.6 + 0.4 * math.exp(-(g - VECO) / 40)

def extents(m, y):
    # Use global RUPTURE_DIRECTIVITY
    ruptures = RUPTURE_DIRECTIVITY
    k = (y, round(m * 10) / 10)
    if k in ruptures:
        return ruptures[k]
    L = 10**(-2.42 + 0.58 * m)
    if m >= 9:
        L = min(L, 1000)
    return (L / 2, L / 2)

def f_same(a, ne, se, tL):
    a, ext = abs(a), (ne if a >= 0 else se)
    if a < ext:
        return -0.6 * (1 - a / ext)
    x = (a - ext) / tL
    if x < 1.5:
        return 0.8 * math.exp(-(x - 0.3)**2 / 0.4)
    xs = x - 1.5
    return -0.15 * math.exp(-xs / 2) + 0.02 * math.exp(-xs / 0.5)

def f_cross(x):
    if x < 1:
        return 0.2
    if x < 3:
        return 0.1 * math.exp(-(x - 1.5)**2 / 1.0)
    if x < 8:
        return -0.15 * math.exp(-(x - 3) / 3)
    return -0.15 * (8 / x)**2

def compute_dcfs_nearfield(src, rec):
    """ΔCFS (kPa) using v5.1 empirical model for same-region near-field."""
    g = rec['year'] - src['year']
    if g <= 0:
        return 0.0
    
    m, y = src['mag'], src['year']
    ne, se = extents(m, y)
    tL = ne + se
    d = haversine_km(src['lat'], src['lon'], rec['lat'], rec['lon'])
    
    same_region = (src.get('region') == rec.get('region'))
    
    if same_region:
        st = REGIONAL_STRIKES.get(src.get('region', ''), 0)
        al = along(src['lat'], src['lon'], rec['lat'], rec['lon'], st)
        f = f_same(al, ne, se, tL)
    else:
        al = d
        f = f_cross(d / tL)
    
    # For strike-slip events, the empirical model is not calibrated.
    # Skip and return small signal from tensor model instead.
    if is_strike_slip(src) or is_strike_slip(rec):
        return 0.0  # signal will be handled by tensor fallback outside
    
    return DCFS_CLIP * math.tanh(ampl(m) * f * tdec(g) / DCFS_CLIP)

# ============================================================
# HYBRID API
# ============================================================

FAR_THRESHOLD_KM = 300  # Use point-source DC for cross-region > 300km

def dcfs(src_event, rec_event):
    """
    Compute ΔCFS (kPa) using hybrid approach:
    - Same region near-field + thrust mechanism: v5.1 empirical (accurate stress shadow)
    - Strike-slip or cross-region far-field: point-source DC with per-event MT (tensor physics)
    
    v1.4: Added strike-slip detection — SS events always use tensor model.
    """
    dist = haversine_km(src_event['lat'], src_event['lon'],
                         rec_event['lat'], rec_event['lon'])
    
    same_region = (src_event.get('region') == rec_event.get('region'))
    
    # Strike-slip events → use full tensor model (empirical not calibrated)
    if is_strike_slip(src_event) or is_strike_slip(rec_event):
        return compute_dcfs_farfield(src_event, rec_event)
    
    # Thrust events → hybrid
    if same_region or dist < FAR_THRESHOLD_KM:
        near = compute_dcfs_nearfield(src_event, rec_event)
        if near != 0.0:
            return near
        # near-field returning 0 (e.g. SS hit the empirical skip) → fallback
    
    return compute_dcfs_farfield(src_event, rec_event)

def classify(dcfs_kpa, trigger_threshold=10.0, shadow_threshold=-10.0):
    if dcfs_kpa >= trigger_threshold:
        return 'TRIGGER'
    elif dcfs_kpa <= shadow_threshold:
        return 'SHADOW'
    return 'NEUTRAL'

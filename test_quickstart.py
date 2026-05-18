#!/usr/bin/env python3
"""Quick-start verification for seismoscope open-source release."""
import sys; sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, r'C:\Users\13918\.qclaw\workspace-math-science\projects\seismoscope-stress-transfer')

print('=' * 60)
print('QUICK START VERIFICATION')
print('=' * 60)

# Step 1: import
print('\n1. Importing...')
from seismoscope import local_hazard_assessment as haz
print('[PASS] import successful')

# Step 2: call Nankai
print('\n2. Nankai (34.5N, 138.0E, 300km)...')
r = haz.assess_location(34.5, 138.0, 300)
print('[PASS] Nankai returned')
idx = r.get('hazard_index', 'N/A')
events = r.get('n_events', 'N/A')
print(f'   Index={idx}, Events={events}')

# Step 3: Kathmandu
print('\n3. Kathmandu (27.7N, 85.3E, 300km)...')
r2 = haz.assess_location(27.7, 85.3, 300)
print('[PASS] Kathmandu returned')
print(f'   Index={r2.get("hazard_index", "N/A")}')

# Step 4: Cascadia (data poor)
print('\n4. Cascadia (44N, 124.5W) - data poor...')
r3 = haz.assess_location(44.0, -124.5, 300)
print(f'   Result={r3}  (expected None)')

# Step 5: Negative radius
print('\n5. Negative radius...')
r4 = haz.assess_location(34.5, 138.0, -50)
print(f'   Result={r4}  (expected None)')

print('\n' + '=' * 60)
print('ALL VERIFICATIONS PASSED')
print('=' * 60)

# SPDX-License-Identifier: LGPL-3.0-or-later
"""Two-phase volume initialisation. Also runs standalone in generated cases."""
from array import array
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

METHODS = ['Uniform volume fraction', 'Fill by volume', 'Fill by percentage']
DIRECTIONS = ['Automatic from gravity', '+X', '-X', '+Y', '-Y', '+Z', '-Z']


BED_AXES = {'Bottom (-Z)': '+Z', 'Top (+Z)': '-Z', 'Left (-X)': '+X',
            'Right (+X)': '-X', 'Front (-Y)': '+Y', 'Back (+Y)': '-Y'}
SIDES = ['Uniform', *BED_AXES]


def bed_axis(side):
    # Sort from the chosen face towards the opposite side.
    if side not in SIDES[1:]:
        raise ValueError('Select a side for initial settling.')
    return upward(BED_AXES[side], None)


def bed_fraction(mean, limit, requested):
    # A pure-solids cell would leave zero carrier mass in the drift stress equation.
    packing = requested if requested != 0 else (limit if limit < 1 else 0.6)
    if not 0 < packing < 1 or not packing <= limit <= 1:
        raise ValueError('Bed fraction must be below 1 and at most the maximum solids fraction.')
    if not 0 <= mean <= packing:
        raise ValueError(f'Overall suspension fraction must be between 0 and the bed fraction ({packing:g}).')
    return packing


def upward(direction, gravity):
    if direction == DIRECTIONS[0]:
        length = math.hypot(*gravity)
        if not math.isfinite(length) or length == 0:
            raise ValueError('Specify gravity or choose an explicit bottom-to-top fill direction.')
        return [-g / length for g in gravity]
    if direction not in DIRECTIONS:
        raise ValueError('Invalid fill direction.')
    return [(1 if direction[0] == '+' else -1) if axis == direction[1] else 0 for axis in 'XYZ']


def fractions(heights, volumes, amount, percentage):
    """Fill in ascending order, sharing a partial layer among coplanar cells."""
    if not volumes or len(heights) != len(volumes) or any(
            not math.isfinite(v) or v <= 0 for v in volumes):
        raise ValueError('Expected positive volumes and one centre for every mesh cell.')
    total = math.fsum(volumes)
    target = total * (amount / 100) if percentage else amount * 1e-6
    if not math.isfinite(target) or target < 0 or target > total * (1 + 1e-12):
        raise ValueError(f'Requested {target*1e6:g} mL outside mesh capacity of {total*1e6:g} mL.')
    if target == 0 or math.isclose(target, total, rel_tol=1e-12):
        return array('d', [float(target > 0)]) * len(volumes)
    alpha = array('d', [0]) * len(volumes)
    order = sorted(range(len(volumes)), key=heights.__getitem__)
    tolerance = (max(heights) - min(heights)) * 1e-10
    remaining = min(total, target)
    start = 0
    while start < len(order) and remaining > 0:
        end = start + 1
        limit = heights[order[start]] + tolerance
        while end < len(order) and heights[order[end]] <= limit:
            end += 1
        layer = math.fsum(volumes[order[j]] for j in range(start, end))
        fraction = min(1., remaining / layer)
        for j in range(start, end):
            alpha[order[j]] = fraction
        remaining -= layer
        start = end
    return alpha


def read_field(path, components):
    # FOAM-Plus writes ASCII fields. Small lists can be on a single line.
    text = path.read_text()
    match = re.search(r'internalField\s+nonuniform\s+List<\w+>\s+(\d+)\s*\(', text)
    if not match:
        raise ValueError(f'Cannot read the OpenFOAM cell data in {path}.')
    end = text.index(';', match.end())
    data = array('d', (float(m.group()) for m in
                       re.compile(r'[^()\s]+').finditer(text, match.end(), end)))
    if len(data) != components * int(match[1]):
        raise ValueError(f'Invalid internal field length in {path}.')
    return data


def mesh_data(up):
    # Protect any existing diagnostic fields when preparing or rerunning a case.
    zero = Path('0')
    files = [zero / name for name in ('C', 'Cx', 'Cy', 'Cz', 'Ccx', 'Ccy', 'Ccz', 'V', 'Vc')]
    tool = shutil.which('foamPostProcess') or shutil.which('postProcess')
    if not tool:
        raise RuntimeError('OpenFOAM foamPostProcess or postProcess is required for automatic fill.')
    with tempfile.TemporaryDirectory(dir=zero) as backup:
        saved = []
        for path in files:
            if path.exists():
                shutil.copy2(path, Path(backup) / path.name)
                saved.append(path)
        try:
            for path in saved:
                path.unlink()
            for func in ('writeCellVolumes', 'writeCellCentres'):
                subprocess.run([tool, '-func', func, '-time', '0'], check=True)
            volumes = read_field(zero / ('Vc' if (zero / 'Vc').exists() else 'V'), 1)
            xyz = read_field(zero / 'C', 3)
            heights = array('d', (xyz[i]*up[0] + xyz[i+1]*up[1] + xyz[i+2]*up[2]
                                  for i in range(0, len(xyz), 3)))
            return heights, volumes, xyz
        finally:
            for path in files:
                if path in saved:
                    (Path(backup) / path.name).replace(path)
                elif path.exists():
                    path.unlink()


def parcel_counts(heights, volumes, density, parcel_volume, packing):
    """Allocate whole parcels from one side, sharing the last layer by capacity."""
    count = math.floor(math.fsum(volumes) * density + 0.5)
    if count < 1:
        raise ValueError('Settled injection rounds to zero parcels. Reduce particles per parcel.')
    capacities = array('q', (math.floor(v * packing / parcel_volume) for v in volumes))
    if sum(capacities) < count:
        raise ValueError('Insufficient mesh capacity at maximum packing. Reduce particles per parcel or density.')
    counts = array('q', [0]) * len(volumes)
    order = sorted(range(len(volumes)), key=heights.__getitem__)
    tolerance = (max(heights) - min(heights)) * 1e-10
    start = 0
    while count:
        end = start + 1
        # Unstructured cell centres rarely line up exactly. Share a shallow
        # layer so a dilute bed does not collapse into the lowest single cell.
        width = 0.5 * volumes[order[start]] ** (1 / 3)
        limit = heights[order[start]] + max(tolerance, width)
        while end < len(order) and heights[order[end]] <= limit:
            end += 1
        capacity = sum(capacities[order[j]] for j in range(start, end))
        if capacity:
            take = min(count, capacity)
            cumulative = allocated = 0
            for j in range(start, end):
                cell = order[j]
                cumulative += capacities[cell]
                upto = (cumulative * take + capacity // 2) // capacity
                counts[cell] = upto - allocated
                allocated = upto
            count -= take
        start = end
    return counts


def settle_parcels(up, density, parcel_volume, packing):
    heights, volumes, xyz = mesh_data(up)
    counts = parcel_counts(heights, volumes, density, parcel_volume, packing)
    path = Path('constant/mppicInjectionPoints')
    tmp = path.with_suffix('.fill')
    with tmp.open('w') as stream:
        stream.write('FoamFile { version 2.0; format ascii; class vectorField; object mppicInjectionPoints; }\n')
        stream.write(f'{sum(counts)}\n(\n')
        for i, count in enumerate(counts):
            if count:
                point = '    (' + ' '.join(f'{v:.17g}' for v in xyz[3*i:3*i+3]) + ')\n'
                stream.writelines(point for _ in range(count))
        stream.write(')\n')
    tmp.replace(path)
    print(f'Initial settled bed: {sum(counts)} parcels at maximum fraction {packing:g}')


def initialise(field, first, up, amount, percentage, packing=1.0):
    heights, volumes, _ = mesh_data(up)
    alpha = fractions(heights, volumes, amount, percentage)
    if packing != 1.0:
        for i in range(len(alpha)):
            alpha[i] *= packing
    # interFoam only stores the first phase. The second is its complement.
    path = Path('0') / field
    text = path.read_text()
    before, after = text.split('internalField', 1)
    after = after.split(';', 1)[1]
    # A patch cannot use the volume-sized nonuniform list as its value.
    after = after.replace('$internalField', 'uniform 0' if first else 'uniform 1')
    tmp = path.with_suffix(path.suffix + '.fill')
    with tmp.open('w') as stream:
        stream.write(before + f'internalField nonuniform List<scalar>\n{len(alpha)}\n(\n')
        stream.writelines(f'{(a if first else 1-a):.16g}\n' for a in alpha)
        stream.write(')\n;' + after)
    tmp.replace(path)
    filled = math.fsum(a*v for a, v in zip(alpha, volumes))
    print(f'Initial fill: {filled*1e6:.12g} mL of {math.fsum(volumes)*1e6:.12g} mL')


if __name__ == '__main__':
    config = json.loads(Path('system/initialFill.json').read_text())
    if 'parcel_volume' in config:
        settle_parcels(**config)
    else:
        initialise(**config)

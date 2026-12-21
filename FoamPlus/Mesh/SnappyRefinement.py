# SPDX-License-Identifier: LGPL-3.0-or-later
"""Surface refinement settings shared by the task panel and snappyHexMesh writer."""

import math


def validate(gap, distances, levels, wake, direction, length, radius, level):
    if not 0 <= gap <= 10:
        raise ValueError("Gap refinement must be between 0 and 10 extra levels.")
    if len(distances) != len(levels):
        raise ValueError("Enter one level per distance.")
    previous_distance, previous_level = 0, 10
    for distance, depth in zip(distances, levels):
        if not math.isfinite(distance) or distance <= previous_distance:
            raise ValueError("Distances must be positive and increase from the surface outwards.")
        if not 0 <= depth <= previous_level:
            raise ValueError("Levels must be between 0 and 10 and cannot increase with distance.")
        previous_distance, previous_level = distance, depth
    if wake:
        if not all(math.isfinite(v) and v > 0 for v in (length, radius)):
            raise ValueError("Wake length and radius must be positive.")
        if not 1 <= level <= 10:
            raise ValueError("Wake level must be between 1 and 10.")
        magnitude = math.hypot(*direction)
        if not math.isfinite(magnitude) or not magnitude:
            raise ValueError("Enter a non-zero wake direction.")


def maxLevel(surface, edge, extra):
    """Raise the surface ceiling without weakening explicit edge refinement."""
    if not 0 <= extra <= 10:
        raise ValueError("Curvature refinement must be between 0 and 10 extra levels.")
    return max(surface + extra, edge)


def settings(obj, scale):
    direction = tuple(obj.WakeDirection)
    length, radius = obj.WakeLength.Value, obj.WakeRadius.Value
    validate(obj.GapLevelIncrement, obj.RefinementDistances, obj.DistanceLevels,
             obj.WakeRefinement, direction, length, radius, obj.WakeLevel)
    bands = ' '.join(f'({distance * scale:.12g} {level})'
                     for distance, level in zip(obj.RefinementDistances, obj.DistanceLevels))
    return dict(GapIncrement=obj.GapLevelIncrement, HasDistanceBands=bool(bands),
                DistanceBands=bands)


def cylinder(obj, centre, scale):
    direction = tuple(obj.WakeDirection)
    factor = obj.WakeLength.Value / math.hypot(*direction)
    end = [x + factor * d for x, d in zip(centre, direction)]

    def point(coords):
        return ' '.join(f'{v * scale:.12g}' for v in coords)

    return dict(Start=point(centre), End=point(end), Radius=obj.WakeRadius.Value * scale,
                Level=obj.WakeLevel)

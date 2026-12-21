# SPDX-License-Identifier: LGPL-3.0-or-later
"""Local CPU defaults for new meshes and solver cases."""

import os


def availableCpus():
    """Count logical CPUs available to FreeCAD, respecting process affinity."""
    try:
        count = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        count = getattr(os, 'process_cpu_count', os.cpu_count)()
    return count or 1

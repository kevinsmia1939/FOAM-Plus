# SPDX-License-Identifier: LGPL-3.0-or-later
"""Eligibility for OpenFOAM wall y+ field output."""


def supported(physics):
    return (physics.Turbulence in ('RANS', 'LES', 'DES')
            and physics.Phase in ('Single', 'MultiRegion'))

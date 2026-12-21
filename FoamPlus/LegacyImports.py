# SPDX-License-Identifier: LGPL-3.0-or-later
"""Resolve legacy document proxies and macro imports to the FOAM-Plus classes."""

import importlib
import importlib.util
import sys


class _LegacyImports:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith("CfdOF."):
            return importlib.util.spec_from_loader(fullname, self)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        # Share the canonical module so proxy classes keep their FoamPlus names.
        name = module.__name__
        sys.modules[name] = importlib.import_module("FoamPlus" + name[len("CfdOF"):])


# Give an installed upstream workbench precedence.
if importlib.util.find_spec("CfdOF") is None:
    sys.meta_path.insert(0, _LegacyImports())
    sys.modules["CfdOF"] = importlib.import_module("FoamPlus")

# SPDX-License-Identifier: LGPL-3.0-or-later
"""OpenFOAM case operations that do not require a FreeCAD session."""

import os
from pathlib import Path
import re
import shutil
import tempfile


def _entry(text, key):
    match = re.search(r'^[ \t]*' + key + r'[ \t]+([^;\s]+)[ \t]*;', text, re.M)
    if not match:
        raise ValueError(f"Missing or unsupported {key} entry")
    return match


def configure(case, **entries):
    """Replace controlDict atomically so a running solver never reads a partial file."""
    path = Path(case) / 'system/controlDict'
    text = path.read_text()
    if entries.get('stopAt') == 'writeNow':
        if _entry(text, 'runTimeModifiable')[1].lower() not in ('true', 'yes', 'on', '1'):
            raise ValueError("Pause requires runTimeModifiable true in system/controlDict")
    for key, value in entries.items():
        match = _entry(text, key)
        text = text[:match.start(1)] + value + text[match.end(1):]
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w') as stream:
        tmp = Path(stream.name)
        stream.write(text)
    try:
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _time(path):
    if re.fullmatch(r'(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?', path.name):
        return float(path.name)
    return 0


def checkLauncher(case, windows=False):
    """Older Allrun scripts ignore arguments and would overwrite processor results."""
    case = Path(case)
    if windows:
        supported = ('param([switch]$Resume)' in (case / 'Allrun.ps1').read_text()
                     and 'Allrun.ps1 %1' in (case / 'Allrun.bat').read_text())
    else:
        supported = 'FOAMPLUS_RESUME="${1:-}"' in (case / 'Allrun').read_text()
    if not supported:
        raise ValueError("This case predates Resume. Back up the results before rewriting the case.")


def latest(case):
    case = Path(case)
    roots = [case]
    if re.search(r'^\s*runParallel\s+\$NPROC\s', (case / 'Allrun').read_text(), re.M):
        count = int(_entry((case / 'system/decomposeParDict').read_text(), 'numberOfSubdomains')[1])
        roots = [case / f'processor{i}' for i in range(count)]
    times = set()
    for root in roots:
        last = max((p for p in root.iterdir() if _time(p) > 0 and p.is_dir()),
                   key=_time, default=None)
        if last is None or not any(p.name != 'uniform' for p in last.iterdir()):
            raise ValueError(f"No saved solution in {root}")
        times.add(last.name)
    if len(times) != 1:
        raise ValueError("The processors have different latest times. Check the saved results.")
    return times.pop()


def reset(case):
    case = Path(case)
    if not (case / 'Allrun').is_file() or not (case / '0').is_dir():
        raise ValueError("Expected an OpenFOAM case with initial fields")
    configure(case, startFrom='startTime', stopAt='endTime')
    for path in case.iterdir():
        if path.is_symlink():
            continue
        if path.is_dir() and (_time(path) > 0 or re.fullmatch(r'processor\d+|postProcessing', path.name)):
            shutil.rmtree(path)
        elif path.is_file() and path.name.startswith('log.'):
            path.unlink()

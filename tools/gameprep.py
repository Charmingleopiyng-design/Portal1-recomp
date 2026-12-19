#!/usr/bin/env python3
"""Prepare the real game's Linux modules using a local installation config."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from elfprep import Elf


def is_elf32(path):
    try:
        with open(path, 'rb') as f:
            return f.read(5) == b'\x7fELF\x01'
    except OSError:
        return False


def plan(config):
    root = Path(config['linux_root'])
    candidates = (
        sorted((root / 'bin/linux32').glob('*.so')) +
        sorted((root / 'bin').glob('*.so')) +
        sorted((root / 'portal/bin/linux32').glob('*.so')) +
        sorted((root / 'portal/bin').glob('*.so')) +
        sorted((root / 'hl2/bin/linux32').glob('*.so')) +
        sorted((root / 'hl2/bin').glob('*.so'))
    )
    excluded = {
        'bsppack.so', 'crashhandler.so', 'dedicated.so', 'puzzlemaker_dll.so',
        'vrad_dll.so', 'vvis_dll.so', 'libsteam.so', 'libdxvk_d3d9.so',
        'shaderapivk.so', 'libSDL2-2.0.so.0',
        # Desktop Chromium web-browser / VR / telemetry / authoring plugins not needed on iOS:
        'libcef.so', 'libffmpegsumo.so', 'chromehtml.so', 'libharfbuzz.so',
        'libfontconfig.so', 'libfreetype.so', 'libTelemetryX86.so',
        'sourcevr.so', 'replay.so', 'video_webm.so', 'vtex_dll.so',
        'gamepadui.so', 'bugreporter_filequeue.so', 'bugreporter_public.so'
    }
    by_name = {}
    for p in candidates:
        if p.name not in excluded and p.name not in by_name and is_elf32(p):
            by_name[p.name] = p
    order = ['libtier0.so', 'libvstdlib.so', 'libsteam_api.so', 'libtogl.so']
    paths = [by_name.pop(name) for name in order if name in by_name] + sorted(by_name.values())
    result = []
    base = 0x10000000
    for p in paths:
        module = Elf(p, base, len(result) + 1)
        extent = max(load[2] + load[5] for load in module.loads)
        result.append((p, base, extent))
        step = 0x1000000 if len(result) <= 2 else 0x100000
        base = (base + extent + step - 1) & ~(step - 1)
    p = root / 'hl2_linux'
    if p.is_file() and is_elf32(p):
        module = Elf(p, base, len(result) + 1)
        extent = max(load[2] + load[5] for load in module.loads)
        result.append((p, base, extent))
        base += extent
    if base >= 0x70000000:
        raise ValueError('module plan overlaps reserved guest stack space')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path('config/local.json'))
    parser.add_argument('--out', type=Path, default=Path('build/game/prep'))
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    modules = plan(config)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'plan.json').write_text(json.dumps([{'path': str(p), 'base': hex(base), 'size': size}
                                                 for p, base, size in modules], indent=2) + '\n')
    command = [sys.executable, str(Path(__file__).with_name('elfprep.py')), '--out', str(args.out)]
    command.extend(f'{p}@{base:#x}' for p, base, _ in modules)
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()


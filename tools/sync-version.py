#!/usr/bin/env python3
"""Stamp/check static PWA release fields from release.json; no deployment."""
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
release = json.loads((ROOT / 'release.json').read_text())
public, pre, build = (release[k] for k in ('version', 'prerelease', 'build'))
number = r'(?:0|[1-9][0-9]*)'
assert re.fullmatch(rf'{number}\.{number}\.{number}', public), 'X.Y.Z expected'
assert pre == '' or re.fullmatch(r'rc\.[1-9][0-9]*', pre), 'release candidate or stable'
assert re.fullmatch(rf'{number}\.{number}', build), 'unique build.revision expected'
full = public + ('-' + pre if pre else '') + '+build.' + build
rev = 'r' + build
parser = argparse.ArgumentParser()
parser.add_argument('--check', action='store_true')
args = parser.parse_args()

def replace(pattern, value, source, expected=1):
    source, count = re.subn(pattern, lambda _: value, source)
    assert count == expected, (pattern, count)
    return source

def stamp(file, f):
    path = ROOT / file
    original = path.read_text()
    updated = f(original)
    if args.check:
        assert original == updated, 'Version drift: ' + file
    else:
        path.write_text(updated)

def html(s):
    s = replace(r'<meta name="phsr-pwa-shell" content="[^"]+">', f'<meta name="phsr-pwa-shell" content="{rev}">', s)
    s = replace(r'<meta name="phsr-build" content="[^"]+">', f'<meta name="phsr-build" content="{full}">', s)
    s = replace(r'manifest\.webmanifest\?v=[A-Za-z0-9.]+', f'manifest.webmanifest?v={rev}', s)
    s = replace(r'apple-touch-180\.png\?v=[A-Za-z0-9.]+', f'apple-touch-180.png?v={rev}', s)
    s = replace(r'<span class="build-id">[^<]+</span>', f'<span class="build-id">v{public}</span>', s)
    return s

stamp('index.html', html)
stamp('manifest.webmanifest', lambda s: replace(r'\.png\?v=[A-Za-z0-9.]+', f'.png?v={rev}', s, 3))
stamp('sw.js', lambda s: replace(r"const REVISION = '[^']+';", f"const REVISION = '{rev}';", s))
stamp('assets/pwa.mjs', lambda s: replace(r'\[content="[A-Za-z0-9.]+"\]', f'[content="{rev}"]', s))
print(f'{full} / shell {rev} / display v{public}: ' + ('consistent' if args.check else 'stamped'))

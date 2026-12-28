#!/usr/bin/env python3
"""Read-only verifier: deployed Pages bytes and MIME types equal this checkout.

Run after a Pages deployment on the intended checkout. No user data, network
writes or third-party calls. Requires Python 3.10+ and Node (already needed for
the calculator tests). By default verifies the canonical GitHub Pages URL.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = 'https://konst-andre.github.io/phsrbonus/'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base', default=DEFAULT)
parser.add_argument('--json', type=Path, help='optional verification output')
args = parser.parse_args()
base = args.base.rstrip('/') + '/'
origin = urlparse(base)
if origin.scheme not in ('https', 'http') or not origin.netloc or origin.query or origin.fragment:
    parser.error('Expected an absolute site base URL ending in its application path')

# Evaluate the SW's declared allowlist with a minimal stub, without a network
# or executing any event listeners. This is the exact list the worker installs.
js = """const vm=require('node:vm'),fs=require('node:fs');const c={URL,Map,self:{registration:{scope:process.argv[1]},addEventListener(){}}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[2],'utf8')+'\\nglobalThis.entries=[...assets.entries()].map(([url,re])=>[url,re.source]);',c);console.log(JSON.stringify(c.entries))"""
entries = json.loads(subprocess.check_output(['node', '-e', js, base, str(ROOT/'sw.js')], text=True))
entries += [(base+'sw.js', r'^(text|application)/(javascript|ecmascript)\b'), (base, r'^text/html\b')]

def check(entry):
    url, mime = entry
    p = urlparse(url)
    assert p.scheme == origin.scheme and p.netloc == origin.netloc and p.path.startswith(origin.path), 'Asset escaped app base'
    relative = p.path[len(origin.path):] or 'index.html'
    local = (ROOT / relative).resolve()
    assert local.is_relative_to(ROOT) and local.is_file(), f'Missing local asset: {relative}'
    req = Request(url, headers={'Cache-Control': 'no-cache', 'User-Agent': 'Pharma-Bonus-Release-Verification'})
    with urlopen(req, timeout=25) as response:
        data = response.read()
        content_type = response.headers.get('Content-Type', '')
        assert response.status == 200 and response.url == url, f'Unexpected response: {relative}'
        assert re.match(mime, content_type, re.I), (relative, content_type)
        actual = hashlib.sha256(data).hexdigest()
        assert actual == hashlib.sha256(local.read_bytes()).hexdigest(), f'Bytes differ: {relative}'
        if relative == 'index.html':
            assert not re.search(r'\b(?:private|no-store)\b', response.headers.get('Cache-Control', ''), re.I), 'PWA shell cache forbidden'
        return {'path': relative, 'sha256': actual, 'content_type': content_type}

with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    checks = list(pool.map(check, entries))
if args.json:
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(checks, indent=2))
print(f'PASS: {len(checks)-2} app-shell assets, worker and root HTML match the checkout and MIME contracts.')

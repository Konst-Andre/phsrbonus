#!/usr/bin/env python3
"""PhSR mobile QA launcher. Python >=3.10. No production writes."""
import importlib.metadata as md
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import tempfile

PROJECT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("PHSR_QA_CACHE", PROJECT / ".cache/phsr-ui")).resolve()
PW = "1.62.0"
STAMP = "20261221T000000Z"
ARCHIVE = "https://snapshot.debian.org/archive/"
DEPS = CACHE / "playwright-deps"
BROWSERS = CACHE / "playwright-browsers"
CHROME = DEPS / "root/usr/lib/chromium/chromium-headless-shell"
LIB = DEPS / "root/usr/lib/x86_64-linux-gnu"
PY = Path(sys.executable)
ENV = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(BROWSERS))

def run(*args, env=None, **kw):
    return sp.run([str(x) for x in args], check=True, env=ENV if env is None else env, **kw)

def actual_env():
    e = dict(ENV)
    if CHROME.is_file():
        e["PHSR_CHROMIUM_EXECUTABLE"] = str(CHROME)
    if LIB.is_dir():
        e["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(LIB), e.get("LD_LIBRARY_PATH")]))
    return e

def smoke():
    # This process deliberately starts after setting the loader and Playwright paths.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as api:
        for name in ("chromium", "webkit"):
            path = os.environ.get("PHSR_CHROMIUM_EXECUTABLE") if name == "chromium" else None
            b = getattr(api, name).launch(executable_path=path)
            try:
                page = b.new_page(viewport={"width":375,"height":812}, is_mobile=True, has_touch=True)
                page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><button>Перевірити</button><output></output><script>document.querySelector("button").onclick=()=>document.querySelector("output").textContent="375"</script>')
                page.get_by_role("button").tap()
                if page.locator("output").inner_text() != "375" or page.evaluate("[innerWidth,innerHeight]") != [375,812]:
                    raise RuntimeError(name + ": mobile page verification failed")
                print(f"{name} {b.version}: PASS 375×812 + tap", flush=True)
            finally:
                b.close()

def try_smoke(show=False):
    p = sp.run([str(PY), __file__, "--smoke"], env=actual_env(), capture_output=True, text=True)
    if p.returncode == 0 or show:
        print(p.stdout, end="")
        if p.returncode:
            print(p.stderr, file=sys.stderr)
    return not p.returncode

def ensure_framework():
    global PY
    try:
        if md.version("playwright") == PW:
            return
    except md.PackageNotFoundError:
        pass
    v = CACHE / "venv"
    exe = v / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not exe.is_file():
        run(PY, "-m", "venv", v)
    PY = exe
    probe = sp.run([PY,"-c","import importlib.metadata as m;print(m.version('playwright'))"], capture_output=True, text=True)
    if probe.returncode or probe.stdout.strip() != PW:
        run(PY, "-m", "pip", "install", f"playwright=={PW}")

def debian_fallback():
    osrel = Path("/etc/os-release")
    if not (osrel.is_file() and 'VERSION_CODENAME=trixie' in osrel.read_text() and platform.machine() == "x86_64"):
        raise RuntimeError("No tested portable fallback on this OS. See the first Playwright error.")
    # Lock source Contents/Packages and signature trust to Debian's archive key.
    key = Path("/usr/share/keyrings/debian-archive-keyring.gpg")
    if not key.is_file():
        raise RuntimeError("Debian signing keyring required; refusing unsigned packages")
    d = DEPS
    for sub in ("apt/lists/partial","apt/archives/partial","apt/empty","debs","root"):
        (d/sub).mkdir(parents=True,exist_ok=True)
    sources = d/"snapshot.list"
    opts = f"[arch=amd64 signed-by={key} check-valid-until=no]"
    sources.write_text("".join(f"deb {opts} {ARCHIVE}{group}/{STAMP}/ {suite} main\n"
                       for group,suite in (("debian","trixie"),("debian","trixie-updates"),("debian-security","trixie-security"))))
    cfg = d/"apt.conf"
    cfg.write_text("\n".join(f'{opt} "{val}";' for opt,val in {
        "Dir::Etc::Parts":d/"apt/empty","Dir::Etc::main":"/dev/null",
        "Dir::Etc::sourceparts":d/"apt/empty","Dir::Etc::sourcelist":sources,
        "Dir::State::lists":d/"apt/lists","Dir::Cache::archives":d/"apt/archives",
        "Dir::Cache::pkgcache":d/"apt/pkgcache.bin","Dir::Cache::srcpkgcache":d/"apt/srcpkgcache.bin",
        "Acquire::Languages":"none","APT::Update::Error-Mode":"any"}.items()))
    aptenv = dict(ENV, APT_CONFIG=str(cfg))
    run("apt-get","update",env=aptenv)
    pkgs = ["chromium-headless-shell","chromium-common","libgtk-4-1","libgraphene-1.0-0","libcairo2","libcairo-script-interpreter2","liblzo2-2"]
    # Fresh private dir prevents accidentally extracting a stray package from a previous run.
    with tempfile.TemporaryDirectory(dir=d/"debs") as dl:
        run("apt-get","download",*pkgs,cwd=dl,env=aptenv)
        for deb in sorted(Path(dl).glob("*.deb")):
            run("dpkg-deb","-x",deb,d/"root")
    run(PY,"-m","playwright","install","webkit")

def main():
    if sys.argv[1:2] == ["--smoke"]:
        smoke()
        return
    if len(sys.argv) > 1 and (sys.argv[1] != "--" or len(sys.argv) < 3):
        raise SystemExit("Usage: python tools/bootstrap-browser-tests.py [-- command args...]")
    CACHE.mkdir(parents=True, exist_ok=True)
    ensure_framework()
    if try_smoke():
        print("Runtime healthy; no download.",flush=True)
    else:
        cmd = [PY,"-m","playwright","install"]
        if os.environ.get("PHSR_SYSTEM_DEPS") == "1":
            cmd.append("--with-deps")  # only opt in on a system/CI runner you own
        try:
            run(*cmd,"chromium","webkit")
        except sp.CalledProcessError:
            print("Default installation failed; trying isolated official packages.",flush=True)
        if not try_smoke():
            debian_fallback()
            if not try_smoke(show=True):
                raise SystemExit("Browser preflight failed; the UI check did not run.")
    if len(sys.argv) > 2:
        cmd = sys.argv[2:]
        if cmd[0] in ("python", "python3"):
            cmd[0] = str(PY)
        run(*cmd,env=actual_env())
if __name__ == "__main__":
    main()

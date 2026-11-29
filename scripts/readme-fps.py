"""Reads every vendored runtime's README on GitHub for fps figures and prints
the ones that are new since the last check (readme-fps.json keeps the last
seen lines). Run hourly by the update loop; it never edits the rankings.

    python -I scripts/readme-fps.py          # print new fps lines, save the snapshot
    python -I scripts/readme-fps.py --dry    # print only
"""
import base64, json, pathlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

root = pathlib.Path(__file__).resolve().parent.parent
state = root / "readme-fps.json"
FPS = re.compile(r"\b\d{1,3}(?:[.,]\d+)?\s*(?:-|–|to)?\s*(?:\d{1,3}(?:[.,]\d+)?\s*)?fps\b", re.I)


def upstream(d):
    t = (d / "NEONBRIDGE.toml").read_text(encoding="utf-8") if (d / "NEONBRIDGE.toml").exists() else ""
    m = re.search(r'^upstream = "https://github\.com/([^/"]+/[^/"#]+)', t, re.M)
    return m.group(1).removesuffix(".git") if m else None


def fps_lines(repo):
    o = subprocess.run(["gh", "api", f"repos/{repo}/readme", "-q", ".content"], capture_output=True, text=True)
    if o.returncode:
        return None
    text = base64.b64decode(o.stdout).decode("utf-8", "replace")
    out = []
    for line in text.splitlines():
        if FPS.search(line):
            line = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|[*_`]", "", line)).strip(" |-")
            if line and line not in out:
                out.append(line[:240])
    return out


runtimes = [(d.name, upstream(d)) for d in sorted((root / "vendor").iterdir()) if d.is_dir()]
runtimes = [(n, r) for n, r in runtimes if r and not r.startswith("DesignWithTommy/")]
with ThreadPoolExecutor(8) as ex:
    found = dict(zip([n for n, _ in runtimes], ex.map(lambda nr: fps_lines(nr[1]), runtimes)))
old = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
first = not old
new = {}
for n, lines in found.items():
    if lines is None:
        new[n] = old.get(n, [])
        continue
    new[n] = lines
    if not first:
        for l in lines:
            if l not in old.get(n, []):
                print(f"{n}: {l}")
if "--dry" not in sys.argv:
    state.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
if first:
    print(f"readme-fps: first snapshot, {sum(map(len, new.values()))} fps lines from {len(new)} READMEs")

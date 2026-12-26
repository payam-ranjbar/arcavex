#!/usr/bin/env python3
"""font-finder.py - Font discovery & installation helper for Arcavex.

Standardized external sources:
  * google-webfonts-helper API (https://gwfh.mranftl.com/api/fonts) - the standard
    self-hosting mirror of the Google Fonts catalog (metadata + direct TTF zips).
  * google/fonts GitHub repo - license files (OFL/LICENSE/UFL).

It is not a generic downloader: it knows the font CATCHES of the Arcavex engine
(discovered 2026-09-19, see `catches` command) and predicts the family name the
engine will actually resolve BEFORE you write a template against it.

Commands:
  search <query> [--subset arabic|latin|...] [--category ...] [--limit N] [--refresh]
  info <id>                      full metadata for one family
  inspect <file.ttf...>          read internal family names + predict engine resolution
  install <id> [--home DIR] [--variants regular,700] [--subsets latin,arabic]
                                 download TTFs + license into a task-local ARCAVEX_HOME,
                                 run the catches check on every file
  doctor                         confirm engine sees installed families (arcavex doctor)
  catches                        print the engine font gotchas this tool checks for

Requires only the Python standard library. Exit code 0 = clean, 1 = catches found.
"""

import argparse
import datetime
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

GWFH = "https://gwfh.mranftl.com/api/fonts"
GF_REPO = "https://raw.githubusercontent.com/google/fonts/main"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".font-cache.json")
CACHE_MAX_AGE_DAYS = 14

# Families bundled in Arcavex 0.1.0 - never install these.
BUNDLED = {"Estedad", "Inter", "Lalezar", "Vazirmatn"}

# Weight/style keywords DirectWrite strips from the END of a family name (Windows).
WEIGHT_KEYWORDS = {
    "thin", "extralight", "extra light", "light", "regular", "medium",
    "semibold", "semi bold", "bold", "extrabold", "extra bold", "black",
    "italic", "oblique",
}


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "arcavex-font-finder/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def load_catalog(refresh=False):
    if os.path.exists(CACHE) and not refresh:
        age = datetime.date.today() - datetime.date.fromtimestamp(os.path.getmtime(CACHE))
        if age.days <= CACHE_MAX_AGE_DAYS:
            return json.load(open(CACHE, encoding="utf-8"))
    data = json.loads(http_get(GWFH).decode("utf-8"))
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(data, f)
    return data


def find_font(catalog, ident):
    ident_l = ident.lower()
    for f in catalog:
        if f["id"] == ident_l or f["family"].lower() == ident_l:
            return f
    return None


# ---------------------------------------------------------------- name table
def read_name_table(path):
    """Minimal TTF/OTF name-table reader. Returns {nameID: [values]}."""
    out = {}
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:4] == b"wOFF" or data[:4] == b"wOF2":
        return out
    num_tables = struct.unpack(">H", data[4:6])[0]
    for i in range(num_tables):
        off = 12 + i * 16
        tag = data[off:off + 4]
        if tag == b"name":
            toff = struct.unpack(">I", data[off + 8:off + 12])[0]
            count = struct.unpack(">H", data[toff + 2:toff + 4])[0]
            str_off = struct.unpack(">H", data[toff + 4:toff + 6])[0]
            for j in range(count):
                rec = toff + 6 + j * 12
                pid, _eid, _lid, nid, ln, so = struct.unpack(">HHHHHH", data[rec:rec + 12])
                raw = data[toff + str_off + so: toff + str_off + so + ln]
                try:
                    s = raw.decode("utf-16-be") if pid == 3 else raw.decode("latin-1")
                except UnicodeDecodeError:
                    continue
                out.setdefault(nid, []).append(s.strip() or None)
            break
    return out


def predict_engine_family(family):
    """Predict the family name the engine resolves on Windows (Skia/DirectWrite).

    Verified behavior 2026-09-19: DirectWrite strips a trailing weight keyword
    ("Archivo Black" -> "Archivo") regardless of name-table retagging.
    """
    fam = (family or "").strip()
    low = fam.lower()
    for kw in sorted(WEIGHT_KEYWORDS, key=len, reverse=True):
        if low != kw and low.endswith(" " + kw):
            return fam[: len(fam) - len(kw)].strip()
    return fam


def inspect_file(path):
    names = read_name_table(path)
    fam = next((x for x in names.get(1, []) if x), None)
    typo = next((x for x in names.get(16, []) if x), None)
    full = next((x for x in names.get(4, []) if x), None)
    return {"file": os.path.basename(path), "family": fam, "typographic": typo,
            "full_name": full, "windows_resolved": predict_engine_family(fam)}


# ---------------------------------------------------------------- commands
def cmd_search(args):
    cat = load_catalog(args.refresh)
    q = args.query.lower()
    hits = []
    for f in cat:
        if q not in f["id"] and q not in f["family"].lower():
            continue
        if args.subset and args.subset not in f["subsets"]:
            continue
        if args.category and f.get("category") != args.category:
            continue
        hits.append(f)
    hits.sort(key=lambda f: f.get("popularity") or 0)
    for f in hits[: args.limit]:
        flag = " [bundled]" if f["family"] in BUNDLED else ""
        warn = "  !! Windows family resolves as '%s'" % predict_engine_family(f["family"]) \
            if predict_engine_family(f["family"]) != f["family"] else ""
        print("%-32s %-12s subsets=%-28s variants=%s%s%s"
              % (f["id"], f.get("category", "?"), ",".join(f["subsets"]),
                 ",".join(f["variants"]), flag, warn))
    print("-- %d hit(s) of %d fonts in catalog (cached %s)"
          % (len(hits), len(cat), os.path.basename(CACHE)), file=sys.stderr)


def cmd_info(args):
    f = find_font(load_catalog(False), args.id)
    if not f:
        sys.exit("not found: %s" % args.id)
    print(json.dumps(f, indent=1))
    if f["family"] in BUNDLED:
        print("\nNOTE: bundled in Arcavex 0.1.0 - no install needed.")
    pred = predict_engine_family(f["family"])
    if pred != f["family"]:
        print("\nCATCH: on Windows this family resolves as '%s'. Add a locale mapping:" % pred)
        print('  fonts: {"%s": %s}' % (f["family"], pred))


def cmd_inspect(args):
    bad = 0
    for p in args.files:
        r = inspect_file(p)
        if not r["family"]:
            print("%s: no readable name table" % r["file"]); bad = 1; continue
        print("%-40s family=%r typographic=%r" % (r["file"], r["family"], r["typographic"]))
        if r["windows_resolved"] != r["family"]:
            print("  !! CATCH: on Windows resolves as %r - templates must reference that"
                  " (or add a locale mapping). Reference family is NEVER the filename." % r["windows_resolved"])
            bad = 1
        if r["family"] in BUNDLED:
            print("  !! already bundled - remove from ARCAVEX_HOME/fonts")
            bad = 1
    sys.exit(bad)


def fetch_license(font_id):
    tried = []
    for base in ("ofl", "apache", "ufl"):
        for d in (font_id, font_id.replace("-", "")):
            for fn in ("OFL.txt", "LICENSE.txt", "UFL.txt"):
                url = "%s/%s/%s/%s" % (GF_REPO, base, d, fn)
                try:
                    return http_get(url), fn, url
                except Exception:
                    tried.append(url)
    return None, None, "; ".join(tried[-3:])


def cmd_install(args):
    cat = load_catalog(False)
    f = find_font(cat, args.id)
    if not f:
        sys.exit("not found: %s" % args.id)
    if f["family"] in BUNDLED:
        print("bundled already (%s) - nothing to install." % f["family"]); return
    home = args.home or os.environ.get("ARCAVEX_HOME")
    if not home:
        sys.exit("no --home and ARCAVEX_HOME is not set - refuse to install globally."
                 "\nPass the task-local home, e.g. --home <project>/.arcavex-home")
    fdir = os.path.join(home, "fonts")
    os.makedirs(fdir, exist_ok=True)

    variants = [v.strip() for v in args.variants.split(",")] if args.variants else f["variants"]
    subsets = [s.strip() for s in args.subsets.split(",")] if args.subsets else f["subsets"]
    unknown_v = [v for v in variants if v not in f["variants"]]
    if unknown_v:
        sys.exit("unknown variant(s) %s; available: %s" % (unknown_v, f["variants"]))
    unknown_s = [s for s in subsets if s not in f["subsets"]]
    if unknown_s:
        sys.exit("unknown subset(s) %s; available: %s" % (unknown_s, f["subsets"]))

    url = "%s/%s?download=zip&subsets=%s&variants=%s&formats=ttf" % (
        GWFH, f["id"], ",".join(subsets), ",".join(variants))
    print("downloading %s ..." % url, file=sys.stderr)
    blob = http_get(url)
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        zp = os.path.join(td, "f.zip")
        open(zp, "wb").write(blob)
        for n in zipfile.ZipFile(zp).namelist():
            if n.endswith(".ttf"):
                dest = os.path.join(fdir, os.path.basename(n))
                shutil.copyfileobj(open(zipfile.ZipFile(zp).extract(n, td), "rb"),
                                   open(dest, "wb"))
                r = inspect_file(dest)
                print("installed %-44s family=%r -> Windows resolves %r"
                      % (r["file"], r["family"], r["windows_resolved"]))
                if r["windows_resolved"] != r["family"]:
                    print("  !! CATCH: locale mapping needed:  fonts: {\"%s\": %s}"
                          % (r["family"], r["windows_resolved"]))
                    bad = 1
    lic, fn, tried = fetch_license(f["id"])
    if lic:
        lp = os.path.join(fdir, "%s-%s" % (f["id"], fn))
        open(lp, "wb").write(lic)
        print("license: %s" % lp, file=sys.stderr)
    else:
        print("!! NO LICENSE FILE FOUND - do not use before resolving licensing."
              "\n   tried: %s" % tried, file=sys.stderr)
        bad = 1
    print("\nnext: arcavex doctor  (confirm the family count/name), then reference the"
          "\nRESOLVED family name in the template - never the file stem.", file=sys.stderr)
    sys.exit(bad)


def cmd_doctor(_args):
    arc = shutil.which("arcavex") or os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Programs", "Arcavex", "arcavex.exe")
    if not os.path.exists(arc):
        sys.exit("arcavex binary not found")
    sys.exit(subprocess.call([arc, "doctor"]))


CATCHES = """FONT CATCHES for the Arcavex engine (learned 2026-09-19, engine 0.1.0, Windows):

1. Windows weight-keyword stripping: Skia/DirectWrite drops a trailing weight
   keyword from the family name ("Archivo Black" registers as "Archivo"). No
   retagging of the TTF avoids it. Fix: locale mapping  fonts: {"Archivo Black": Archivo}
   in template.yaml for every locale. This tool predicts the resolved name for you.
2. Family name is NEVER the file stem. The engine resolves the internal
   name-table family (nameID 1). Always `inspect` after installing.
3. Prefer static instance TTFs over variable fonts (gwfh serves per-variant
   statics - that is what `install` downloads).
4. Bundled families (0.1.0): Estedad, Inter, Lalezar, Vazirmatn. Don't install;
   don't name-collide with them.
5. Every font needs its license file alongside it in ARCAVEX_HOME/fonts -
   `install` fetches it from the google/fonts repo automatically.
6. Install into the TASK-LOCAL ARCAVEX_HOME only (never the global engine).
   Confirm with `arcavex doctor` afterwards.
7. Bilingual fa/en projects: need the `arabic` subset for Farsi - but the arabic
   subset alone is not proof of correct Persian shaping; render real Farsi copy
   and inspect digits/punctuation/Latin acronyms at full resolution.
8. Headline fit floors are verified per family (e.g. an events template headline
   floors were verified against Archivo Black). Never silently substitute a
   display face; re-run the fit matrix if the family changes.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query")
    s.add_argument("--subset"); s.add_argument("--category"); s.add_argument("--limit", type=int, default=25)
    s.add_argument("--refresh", action="store_true"); s.set_defaults(fn=cmd_search)
    s = sub.add_parser("info"); s.add_argument("id"); s.set_defaults(fn=cmd_info)
    s = sub.add_parser("inspect"); s.add_argument("files", nargs="+"); s.set_defaults(fn=cmd_inspect)
    s = sub.add_parser("install"); s.add_argument("id")
    s.add_argument("--home"); s.add_argument("--variants"); s.add_argument("--subsets")
    s.set_defaults(fn=cmd_install)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    sub.add_parser("catches").set_defaults(fn=lambda a: print(CATCHES))
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

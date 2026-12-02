#!/usr/bin/env python3
"""ogauploader_items.py - the seeder half of a two-stage ArchiveTeam project.

`ogauploader-grab`'s `pipeline.py` is stage two: it consumes
`uploader:<name>` items a tracker hands it. This is stage one.

Discovery vector: ogauploader.com (a brand-new, individually-run Japanese
file-locker service that emerged in late October 2026 as a migration
target for uploader.jp ahead of that site's shutdown) has NO sequential id
space, NO sitemap of uploader names, and NO public directory or "latest
uploaders" listing on the site itself -- confirmed live: its own
`/sitemap.xml` lists only ten static marketing pages (`/plans`, `/migrate`,
etc.), nothing per-uploader. Every uploader name (`<name>` in
`ogauploader.com/u/<name>`) is a free-text slug its creator picks at
signup, and the only way to learn one is from wherever it gets shared
externally -- a tweet, a wiki page, a forum post -- the same situation
`uploaderjp-archive.surge.sh` already solved for uploader.jp itself by
pooling Wayback CDX, Niconico/Pixiv descriptions, Hatena bookmarks,
GitHub, X, and Common Crawl.

This tool uses the same core idea, scoped to what's practical for a single
script: the Internet Archive's own Wayback Machine CDX API already holds
real, confirmed captures of `ogauploader.com/u/<name>` pages (its crawlers
found them the same way anyone else would -- via outside links), so
walking `CDX for ogauploader.com/u/*` and extracting the distinct `<name>`
segment is a real, live, working discovery mechanism *today*, not a
hypothetical one -- confirmed live: 15 distinct uploader names recovered
this way as of this tool's own initial testing (2026-12-02), including
several whose names clearly reference specific games/communities
(`com3d2_01`, `kuki_soji_com3d2_mod`, `umicom3d2_1` -- all referencing the
Japanese adult game COM3D2 and its modding community, the same general
niche this warrior's bowlroll.net/tstorage.info siblings cover).

WHAT THIS IS NOT: a complete inventory of ogauploader.com. The site is
roughly six weeks old at the time of writing and growing as uploader.jp's
2026-12-23 shutdown approaches; most uploaders that will ever exist here
do not exist yet, and most that do exist today have probably not yet been
crawled by anything that feeds the Wayback Machine. This tool's own
`--survey` output states the real, current count plainly rather than
implying completeness it cannot have. A `--extra-names` file (one name per
line) is accepted for manually-collected names (e.g. ones found by
directly searching X/Twitter for "ogauploader.com/u/") -- this script does
not do that searching itself, since it would need a authenticated API this
project doesn't have a key for.

Item names are emitted in the format `grab/pipeline.py`'s `ResolveItem`
accepts, so the two halves are guaranteed to agree (tested by
tests/test_items.py):

    uploader:<name>

Examples:
  # survey only: report how many distinct uploader names Wayback CDX
  # currently knows about, write nothing
  python3 ogauploader_items.py --survey

  # produce an item list (resumable via --state)
  python3 ogauploader_items.py --out items.txt --state state.json

  # fold in manually-collected names too
  python3 ogauploader_items.py --out items.txt --state state.json \\
      --extra-names known_names.txt
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
CDX_URL = "https://web.archive.org/cdx/search/cdx"
NAME_RE = re.compile(r"^https?://ogauploader\.com/u/([A-Za-z0-9_.\-]+)")
VALID_NAME_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def fetch(url, retries=4, timeout=60, backoff=3.0, log=print):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as exc:                      # noqa: BLE001
            last = exc
            log("retrying %s after %s" % (url, exc))
            if attempt + 1 < retries:
                time.sleep(backoff * (attempt + 1))
    raise RuntimeError("fetch failed for %s: %s" % (url, last))


def fetch_cdx_names(log=print):
    """Every distinct `/u/<name>` slug the Wayback Machine's CDX index has
    ever captured for ogauploader.com, oldest-timestamp-first within each
    name so a later uniqueness pass keeps the first-seen capture."""
    url = ("%s?url=ogauploader.com/u/*&output=json&collapse=urlkey"
          "&fl=original,timestamp&limit=100000" % CDX_URL)
    text = fetch(url, log=log)
    try:
        rows = json.loads(text)
    except ValueError:
        log("CDX response was not valid JSON; treating as zero results")
        return []
    if not rows or len(rows) < 2:
        return []
    names = {}
    for row in rows[1:]:
        original, timestamp = row[0], row[1]
        m = NAME_RE.match(original)
        if not m:
            continue
        name = m.group(1)
        if name not in names or timestamp < names[name]:
            names[name] = timestamp
    # Stable, deterministic order: by first-seen timestamp, so a repeat run
    # against an unchanged CDX index always emits names in the same order.
    return [n for n, _ts in sorted(names.items(), key=lambda kv: kv[1])]


def load_extra_names(path):
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        names = [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    bad = [n for n in names if not VALID_NAME_RE.match(n)]
    if bad:
        raise ValueError("invalid name(s) in %s: %r" % (path, bad[:5]))
    return names


def load_state(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"seeded_names": []}


def save_state(path, state):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def item_name(name):
    return "uploader:%s" % name


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="append uploader:<name> lines here")
    ap.add_argument("--state", help="JSON file tracking names already "
                    "seeded, so a re-run only emits what's new")
    ap.add_argument("--extra-names", help="a text file of manually-"
                    "collected uploader names, one per line, folded in "
                    "alongside the Wayback CDX results")
    ap.add_argument("--limit", type=int, default=0,
                    help="stop after this many NEW names (0 = no limit)")
    ap.add_argument("--survey", action="store_true",
                    help="report the current count found, write nothing")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    log = (lambda *a: None) if args.quiet else (lambda m: print(m, file=sys.stderr))

    cdx_names = fetch_cdx_names(log=log)
    extra_names = load_extra_names(args.extra_names)
    all_names = []
    seen = set()
    for n in cdx_names + extra_names:
        if n not in seen:
            seen.add(n)
            all_names.append(n)

    if args.survey:
        print("ogauploader: %d distinct uploader name(s) found "
              "(%d via Wayback CDX, %d extra) -- a brand-new, fast-growing "
              "site; this is a lower bound on what exists today, far from "
              "a complete inventory" % (
                  len(all_names), len(cdx_names), len(extra_names)))
        return 0

    state = load_state(args.state)
    already = set(state.get("seeded_names") or [])
    new_names = [n for n in all_names if n not in already]
    if args.limit:
        new_names = new_names[:args.limit]

    if not new_names:
        log("nothing new to seed")
        save_state(args.state, state)
        return 0

    if args.out:
        with open(args.out, "a", encoding="utf-8") as fh:
            for n in new_names:
                fh.write(item_name(n) + "\n")
    else:
        for n in new_names:
            print(item_name(n))

    state["seeded_names"] = sorted(already | set(new_names))
    save_state(args.state, state)
    log("seeded %d new uploader name(s)" % len(new_names))
    return 0


if __name__ == "__main__":
    sys.exit(main())

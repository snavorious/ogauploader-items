# ogauploader-items

The seeder half of a two-stage ArchiveTeam-style project for
[ogauploader.com](https://ogauploader.com/). [`ogauploader-grab`](https://github.com/snavorious/ogauploader-grab)'s
`pipeline.py` is stage two: it consumes `uploader:<name>` items a tracker
hands it. This is stage one.

## Discovery vector

ogauploader.com, a brand-new (launched late October 2026) Japanese
rental-locker file host, has no sequential id space, no sitemap of
uploader names, and no public directory or "latest uploaders" listing on
the site itself -- confirmed live: its own `/sitemap.xml` lists only ten
static marketing pages (`/plans`, `/migrate`, `/security`, ...), nothing
per-uploader. An uploader name (`<name>` in `ogauploader.com/u/<name>`) is
a free-text slug its creator picks at signup, and the only way to learn
one is wherever it gets shared externally -- a tweet, a wiki page, a forum
post -- the same situation [`uploaderjp-archive.surge.sh`](https://uploaderjp-archive.surge.sh/)
already solved for uploader.jp itself by pooling Wayback CDX, Niconico/
Pixiv descriptions, Hatena bookmarks, GitHub, X, and Common Crawl.

This tool uses the same core idea, scoped to what one script can do
without extra API keys: the Internet Archive's own **Wayback Machine CDX
API** already holds real captures of `ogauploader.com/u/<name>` pages --
its crawlers found them via outside links, the same way anyone would --
so walking the CDX index for `ogauploader.com/u/*` and extracting the
distinct `<name>` segment is a real, working mechanism *today*, confirmed
live: **15 distinct uploader names** recovered this way as of 2026-12-02,
several clearly referencing the Japanese adult game COM3D2's modding
community (`com3d2_01`, `kuki_soji_com3d2_mod`, `umicom3d2_1`) -- the same
general niche this warrior family's bowlroll.net/tstorage.info siblings
cover.

```
python3 ogauploader_items.py --survey
python3 ogauploader_items.py --out items.txt --state state.json
python3 ogauploader_items.py --out items.txt --state state.json \
    --extra-names known_names.txt
```

`--state` tracks which names have already been seeded, so a re-run of an
unchanged CDX result emits nothing new, and a newly-discovered name on a
later run is seeded exactly once. `--extra-names` accepts a text file of
manually-collected names (one per line, e.g. found by directly searching
X/Twitter for "ogauploader.com/u/"), folded in and deduped against
whatever the CDX query already found -- this tool does not do that
searching itself, since it would need an authenticated API this project
has no key for.

**What this is not: a complete inventory of ogauploader.com.** The site
is roughly six weeks old at the time of writing and growing as
uploader.jp's 2026-12-23 shutdown deadline approaches; most uploaders
that will ever exist here do not exist yet, and most that do exist today
have probably not yet been crawled by anything that feeds the Wayback
Machine. `--survey`'s own output states this plainly rather than implying
a completeness this method cannot have. Expect this seeder's useful yield
to grow over time as more of the site gets indexed -- re-running it
periodically is the intended usage pattern, not a one-time walk.

**What this is not, second item**: a guarantee every seeded name still
has public, open files by the time a warrior gets to it -- an uploader's
owner can delete files or add a password at any time, same as any other
seeder's output going briefly stale. The grab pipeline discovers and
records that outcome, not a failure of this seeder.

## Tests

```
python3 tests/test_items.py
```

Fully offline -- mocks every HTTP call.

## License

MIT.

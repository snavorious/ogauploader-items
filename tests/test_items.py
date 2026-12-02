#!/usr/bin/env python3
"""Unit tests for ogauploader_items.py (no network needed)."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
import ogauploader_items as OI


def _fake_cdx_json(rows):
    """rows: list of (name, timestamp). Matches the real CDX response
    shape for `&fl=original,timestamp` (confirmed live): a header row of
    exactly those two column names, then one [original, timestamp] row
    per capture -- NOT the full default 7-column schema, since `fl`
    changes which columns come back and in what order."""
    header = ["original", "timestamp"]
    body = [["https://ogauploader.com/u/%s" % name, ts] for name, ts in rows]
    return json.dumps([header] + body)


def test_fetch_cdx_names_dedupes_and_orders_by_first_seen():
    real = OI.fetch
    OI.fetch = lambda url, **kw: _fake_cdx_json([
        ("zzzuser", "20261112000000"),
        ("aaauser", "20261101000000"),
        ("zzzuser", "20261115000000"),   # a repeat capture of the same name
        ("aaauser", "20261050000000"),   # an earlier capture of the same name
    ])
    try:
        names = OI.fetch_cdx_names(log=lambda *_: None)
    finally:
        OI.fetch = real
    assert names == ["aaauser", "zzzuser"]
    print("test_items: fetch_cdx_names dedupes repeat captures of the same "
          "name and orders by each name's own first-seen timestamp")


def test_fetch_cdx_names_ignores_non_uploader_urls():
    real = OI.fetch
    OI.fetch = lambda url, **kw: json.dumps([
        ["original", "timestamp"],
        ["https://ogauploader.com/", "20261101000000"],
        ["https://ogauploader.com/plans", "20261101000000"],
        ["https://ogauploader.com/u/realuser", "20261101000000"],
    ])
    try:
        names = OI.fetch_cdx_names(log=lambda *_: None)
    finally:
        OI.fetch = real
    assert names == ["realuser"]
    print("test_items: fetch_cdx_names only extracts real /u/<name> "
          "captures, not the site's own static marketing pages")


def test_load_extra_names_validates():
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    tmp.write("gooduser1\n# a comment\n\nanother_good-one\n")
    tmp.close()
    try:
        names = OI.load_extra_names(tmp.name)
        assert names == ["gooduser1", "another_good-one"]
    finally:
        os.unlink(tmp.name)

    tmp2 = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    tmp2.write("bad name with spaces\n")
    tmp2.close()
    try:
        try:
            OI.load_extra_names(tmp2.name)
            raise AssertionError("an invalid name must be rejected")
        except ValueError:
            pass
    finally:
        os.unlink(tmp2.name)
    print("test_items: load_extra_names skips comments/blanks and rejects "
          "a name that doesn't match the real slug shape")


def test_main_seeds_and_state_dedupes_across_runs():
    real = OI.fetch_cdx_names
    OI.fetch_cdx_names = lambda log=print: ["usera", "userb"]
    tmp = tempfile.mkdtemp()
    out_path = os.path.join(tmp, "items.txt")
    state_path = os.path.join(tmp, "state.json")
    try:
        rc = OI.main(["--out", out_path, "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["uploader:usera", "uploader:userb"]

        # A second run against the same (unchanged) CDX result must emit
        # nothing new -- state.json is what prevents the same uploader
        # from being handed out to the tracker twice.
        rc = OI.main(["--out", out_path, "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["uploader:usera", "uploader:userb"]   # unchanged

        # A newly-discovered third name on a later run IS emitted.
        OI.fetch_cdx_names = lambda log=print: ["usera", "userb", "userc"]
        rc = OI.main(["--out", out_path, "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["uploader:usera", "uploader:userb", "uploader:userc"]
    finally:
        OI.fetch_cdx_names = real
    print("test_items: a re-run against an unchanged CDX result seeds "
          "nothing new; a newly-discovered name on a later run is seeded "
          "exactly once, via --state")


def test_main_folds_in_extra_names():
    real = OI.fetch_cdx_names
    OI.fetch_cdx_names = lambda log=print: ["usera"]
    tmp = tempfile.mkdtemp()
    extra_path = os.path.join(tmp, "extra.txt")
    with open(extra_path, "w") as fh:
        fh.write("usera\nmanualuser\n")   # a deliberate overlap with CDX
    out_path = os.path.join(tmp, "items.txt")
    try:
        rc = OI.main(["--out", out_path, "--extra-names", extra_path,
                     "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["uploader:usera", "uploader:manualuser"]
    finally:
        OI.fetch_cdx_names = real
    print("test_items: --extra-names folds in manually-collected names, "
          "deduped against whatever Wayback CDX already found")


def main():
    test_fetch_cdx_names_dedupes_and_orders_by_first_seen()
    test_fetch_cdx_names_ignores_non_uploader_urls()
    test_load_extra_names_validates()
    test_main_seeds_and_state_dedupes_across_runs()
    test_main_folds_in_extra_names()
    print("test_items: all passed")


if __name__ == "__main__":
    main()

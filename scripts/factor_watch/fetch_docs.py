#!/usr/bin/env python3
"""Factor watch, step 1: list and download new Peter Brandt (Factor) PDFs.

The Factor site is WordPress; its media list (wp-json/wp/v2/media) is public and the PDFs sit in public uploads, so a
cloud run needs no sign-in. This script lists the newest PDFs, skips ones already in the seen file, downloads the
rest, writes the text (pdftotext -layout) and one small PNG per page (pdftoppm) so the run can read the chart
annotations, and prints one manifest line per new document. It does NOT mark them seen: the run acknowledges them
with --ack only after positions.tsv is written, so a run that dies mid-way re-reads the same documents next time.

Private: the PDFs and their text are the owner's subscription content. Write them under project files, never into
this public repo. Standard library + poppler-utils only.

Usage: python3 -I fetch_docs.py --seen SEEN.txt --out DIR [--days 21] [--limit 40] [--media-json FILE]
       python3 -I fetch_docs.py --seen SEEN.txt --ack NAME [NAME ...]   (after positions.tsv is updated)
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, urllib.parse, urllib.request

API = "https://www.peterlbrandt.com/wp-json/wp/v2/media?mime_type=application/pdf&per_page={n}&orderby=date&order=desc"
UA = {"User-Agent": "Mozilla/5.0 (compatible; desk-reader/1.0)"}


def norm_name(url: str) -> str:
    """Canonical file name: the site re-uploads some PDFs under a mangled name that embeds the original URL."""
    base = url.rsplit("/", 1)[-1]
    base = re.sub(r"^https?w*\.?peterlbrandt\.comwp-contentuploads\d{6}", "", base)
    return base.lower()


def kind_of(title: str) -> str:
    t = title.lower()
    if "interim" in t:
        return "INTERIM"
    if "factor-update" in t or "factor update" in t or "factor report" in t:
        return "WEEKLY"
    if "study" in t or "summary" in t or "effect" in t:
        return "STUDY"
    return "POST"


def fetch(url: str, timeout=60) -> bytes:
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=%"), headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def pending_path(seen_path: str) -> str:
    """Documents found but not yet applied to positions.tsv (join_desk reads it beside positions.tsv)."""
    return os.path.join(os.path.dirname(os.path.abspath(seen_path)), "seen_pending.txt")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seen", required=True)
    ap.add_argument("--out")
    ap.add_argument("--ack", nargs="+", metavar="NAME", help="mark these document names seen, then exit")
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--media-json", help="offline: read the media list from this file (tests)")
    ap.add_argument("--no-download", action="store_true", help="list only (tests)")
    a = ap.parse_args(argv)

    seen = set()
    if os.path.exists(a.seen):
        seen = {l.strip() for l in open(a.seen, encoding="utf-8") if l.strip()}
    pend = pending_path(a.seen)
    if a.ack:
        add = [n.strip().lower() for n in a.ack if n.strip() and n.strip().lower() not in seen]
        with open(a.seen, "a", encoding="utf-8") as f:
            for n in dict.fromkeys(add):
                f.write(n + "\n")
        done = seen | set(add)
        if os.path.exists(pend):
            keep = [l for l in open(pend, encoding="utf-8") if l.strip() and l.split("|")[2].strip() not in done]
            open(pend, "w", encoding="utf-8").writelines(keep)
        print(f"acknowledged: {len(set(add))}")
        return
    if not a.out:
        ap.error("--out is required unless --ack is given")
    try:
        media = json.load(open(a.media_json)) if a.media_json else json.loads(fetch(API.format(n=a.limit)))
        if not isinstance(media, list):
            raise ValueError("media list is not a JSON list")
    except Exception as e:
        # Discovery failed: we cannot know whether he exited or reversed anything. Leave a marker that join_desk
        # prints as STATE NOT CURRENT; the next successful discovery rewrites the pending file and clears it.
        keep = [l for l in open(pend, encoding="utf-8")] if os.path.exists(pend) else []
        keep = [l for l in keep if "|DISCOVERY|" not in l]
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        open(pend, "w", encoding="utf-8").writelines(keep + [f"{today}|DISCOVERY|media list failed ({type(e).__name__})\n"])
        print(f"FAILED media list: {e} (marked STATE NOT CURRENT)")
        print("new documents: 0")
        return
    cutoff = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%S")
    docs, names = [], set()
    for m in sorted(media, key=lambda m: m.get("date", "")):
        url = m.get("source_url", "")
        if not url.lower().endswith(".pdf") or m.get("date", "") < cutoff:
            continue
        name = norm_name(url)
        if name in seen or name in names:
            continue
        names.add(name)
        docs.append({"date": m["date"][:16], "name": name, "url": url, "kind": kind_of(name)})
    # A document still pending from an earlier run stays pending even if it has left the window or the API page:
    # retry it from the URL kept in the pending file until it is acknowledged.
    if os.path.exists(pend):
        for l in open(pend, encoding="utf-8"):
            f = l.rstrip("\n").split("|")
            if len(f) >= 4 and f[1] != "DISCOVERY" and f[2] not in seen and f[2] not in names:
                names.add(f[2])
                docs.append({"date": f[0], "name": f[2], "url": "|".join(f[3:]), "kind": f[1]})
    docs.sort(key=lambda d: d["date"])

    # Every unseen document is pending until --ack, whether or not it downloads today.
    with open(pend, "w", encoding="utf-8") as f:
        for d in docs:
            f.write(f"{d['date']}|{d['kind']}|{d['name']}|{d['url']}\n")
    os.makedirs(a.out, exist_ok=True)
    new = []
    for d in docs:
        stem = re.sub(r"[^a-z0-9]+", "-", d["name"][:-4])[:90].strip("-")
        pdf = os.path.join(a.out, stem + ".pdf")
        pages = 0
        if not a.no_download:
            try:
                open(pdf, "wb").write(fetch(d["url"]))
                subprocess.run(["pdftotext", "-layout", pdf, pdf[:-4] + ".txt"], check=True, timeout=120)
                pngdir = pdf[:-4] + "_pages"
                os.makedirs(pngdir, exist_ok=True)
                subprocess.run(["pdftoppm", "-r", "60", "-png", pdf, os.path.join(pngdir, "p")], check=True, timeout=300)
                pages = len([f for f in os.listdir(pngdir) if f.endswith(".png")])
            except Exception as e:
                # Stop here: later documents must not be applied (and acknowledged) before this one, or a weekly
                # retried tomorrow would overwrite them. They all come back on the next run.
                print(f"FAILED {d['name']}: {e} (later documents held back until it downloads)")
                break
        new.append(d)
        print(f"NEW | {d['date']} | {d['kind']} | {d['name']} | {pdf[:-4]}.txt | pages {pages}")
    print(f"new documents: {len(new)}")
    if new:
        print("ACK AFTER STEP 3: --ack " + " ".join(d["name"] for d in new))


if __name__ == "__main__":
    main()

"""Descriptive stance tags for the first MPM year and all 2022–26 decisions.

Run python boj_stance.py to replay from public-source excerpts. To refresh, place
the BoJ statement and Outlook exports (URL-tagged Exa Markdown, one or more per
*.txt file) in work/boj and run with --extract. The coverage set is chosen
before any event join, independent of whether a purchase was made that day.

Compare the adopted overnight rate with the preceding meeting. Compare the
majority's rate-rise commitment with its last explicit guidance, allowing
for interleaved meetings that give no forward rate guidance. A rate increase,
new explicit rate-rise guidance, or removal of a prior explicit condition
counts. This narrow policy-rate comparison excludes balance sheet changes,
dissenting proposals, speeches, later minutes, and market reactions.
"""
import argparse
import csv
import datetime as dt
import re

from boj import ROOT, write


def rows(name):
    with (ROOT / name).open(encoding="utf-8") as source:
        return list(csv.DictReader(source))


def scope():
    return [r["date"] for r in rows("boj.csv")
            if (int(r["date"][:4]) == 1998 or int(r["date"][:4]) >= 2022)
            and r["date"] < "2026-12-17"]


def documents():
    """Split BoJ sources. A single fetch may contain multiple PDFs."""
    sources = {}
    for file in sorted((ROOT / "work" / "boj").glob("*.txt")):
        for item in file.read_text(encoding="utf-8").split("URL: ")[1:]:
            url, _, body = item.partition("\n")
            if not url.startswith(("https://www.boj.or.jp/en/mopo/mpmdeci/mpr_",
                                   "https://www.boj.or.jp/en/mopo/outlook/gor")):
                continue
            if "[Showing characters" in body:
                continue
            sources[url.strip()] = " ".join(body.split())
    return sources


TARGET = re.compile(r"(?:remain at around|negative interest rate of minus) "
                    r"(?:\d+ to )?\d+(?:\.\d+)? percent")
UP = re.compile(r"continue to raise the policy interest rate", re.I)
COND = re.compile(r"if the (?:aforementioned )?outlook [^.]{0,100}?will be realized", re.I)
LOWER = re.compile(r"policy interest rates to remain at their present or lower levels", re.I)
AMBIGUOUS = re.compile(r"will adjust the degree of monetary accommodation", re.I)
UPSIDE = re.compile(r"risk of underlying CPI inflation deviating upward", re.I)


def extract(targets):
    docs = documents()
    decisions = [r["date"] for r in rows("boj.csv")]
    needed = set(targets)
    for date in targets:
        if int(date[:4]) > 1998:
            needed.add(decisions[decisions.index(date) - 1])
    cells = []
    for date in sorted(needed):
        day = dt.date.fromisoformat(date)
        stem = day.strftime("/mpr_%Y/k%y%m%d")
        urls = [u for u in docs if stem in u]
        assert len(urls) == 1, (date, urls)
        url = urls[0]
        statement = docs[url]
        day_string = f"{day:%B} {day.day}, {day.year}"
        assert day_string in statement, (date, url)
        release = re.search(
            r"Release dates and times: .{0,260}?-- [A-Za-z]+, " + f"{day:%B} {day.day}" +
            r"(?:, \d{4})?\s*at (\d{1,2}:\d{2})", statement
        )
        # Select majority directive first. Any higher rejected alternative
        # reported in the statement is recorded separately.
        quotes = TARGET.findall(statement)
        dissent = quotes[1] if len(quotes) > 1 and "defeated" in statement else ""
        if day.year == 1998:
            target = re.search("leave monetary policy unchanged|further ease the stance", statement, re.I)[0]
        else:
            target = quotes[0]
        # An April Outlook can be published on a May decision date.
        reports = [u for u, body in docs.items() if "/outlook/gor" in u and day_string in body[:90]]
        assert len(reports) <= 1, (date, reports)
        outlook = reports[0] if reports else ""
        policy = docs[outlook] if outlook else statement
        policy = re.sub(r"(?<=will) \d+ (?=continue)", " ", policy)
        section = re.split(r"As for the (?:future )?conduct of monetary policy,", policy)[-1]
        if section != policy:
            section = section.split("With the price stability target")[0]
        signals = [m[0] for pattern in (COND, UP, LOWER, AMBIGUOUS, UPSIDE)
                   if (m := pattern.search(section))]
        if not signals and "accommodative financial conditions will be maintained" in section:
            signals.append("accommodative financial conditions will be maintained")
        cells.append(dict(date=date, release_jst=release[1] if release else "",
                          role="calendar" if date in targets else "comparison",
                          source=url, target_excerpt=target, dissent_excerpt=dissent,
                          outlook_source=outlook, guidance_excerpts=" … ".join(signals)))
    write("boj_policy_cells.csv", cells)


def number(text):
    if not text or "unchanged" in text or "further ease" in text:
        return None
    return float(re.findall(r"\d+(?:\.\d+)?", text)[-1]) * (-1 if "minus" in text else 1)


def yn(value):
    return "Y" if value else "N"


def generate():
    calendar = [r["date"] for r in rows("boj.csv")]
    evidence = {r["date"]: r for r in rows("boj_policy_cells.csv")}
    assert [d for d in evidence if evidence[d]["role"] == "calendar"] == scope()
    results, coverage = [], []
    last_guidance_day = ""
    for date, row in evidence.items():
        for field, title in (("source", "statement"), ("outlook_source", "same-day Outlook")):
            if row[field]:
                coverage.append(dict(source="BoJ " + title, url=row[field], start=date, end=date,
                                     rows=1, notes="Via Exa. Majority rate and guidance comparison. "
                                     + ("Calendar." if row["role"] == "calendar" else "Prior decision.")))
        if row["role"] != "calendar":
            last_guidance_day = date
            continue
        current = row["guidance_excerpts"]
        target, proposal = number(row["target_excerpt"]), number(row["dissent_excerpt"])
        previous_day = calendar[calendar.index(date) - 1] if target is not None else ""
        previous = evidence.get(previous_day, {})
        prior = evidence.get(last_guidance_day, {}).get("guidance_excerpts", "")
        hike = target is not None and target > number(previous["target_excerpt"])
        higher_vote = proposal is not None and proposal > target
        new_explicit = bool(UP.search(current) and not UP.search(prior))
        removed_condition = bool(UP.search(current) and UP.search(prior)
                                 and COND.search(prior) and not COND.search(current))
        tighter = new_explicit or removed_condition
        if "further ease" in row["target_excerpt"]:
            note = "The Board eased its stance."
        elif hike:
            note = "Adopted higher policy rate."
        elif removed_condition:
            note = ("Hold. Same-day Outlook retained rate rises but dropped the prior explicit "
                    "outlook condition. Timing and pace remain data-dependent.")
        elif new_explicit:
            note = "Hold with new explicit rate-rise guidance."
        elif UP.search(current):
            note = "Hold. Existing rate-rise guidance reiterated."
            if UPSIDE.search(current) and not UPSIDE.search(prior):
                note += " Fresh upside inflation warning without a faster rate commitment."
        elif AMBIGUOUS.search(current):
            note = ("Hold. Conditional adjustment of accommodation in the Outlook stops "
                    "short of explicit rate-rise guidance.")
        elif LOWER.search(current):
            note = "Policy rate held with flat-to-lower rate guidance."
        else:
            note = "Policy rate held without new explicit rate-rise guidance."
        if higher_vote:
            note += " A higher rate was proposed and defeated."
        results.append(dict(date=date, release_jst=row["release_jst"],
                            hawkish=yn(hike or tighter), hike=yn(hike),
                            tighter_guidance=yn(tighter), hawkish_dissent=yn(higher_vote) if target is not None else "",
                            rationale=note, source=row["source"], outlook_source=row["outlook_source"],
                            prior_decision=previous_day, prior_source=previous.get("source", ""),
                            prior_guidance=last_guidance_day if current else ""))
        if current:
            last_guidance_day = date
    write("boj_stance.csv", results)
    write("boj_stance_coverage.csv", coverage)
    print(f"{len(results)} calendar policy decisions, {len(coverage)} cited documents")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    if args.extract:
        extract(scope())
    generate()


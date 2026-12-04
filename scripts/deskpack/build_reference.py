"""Build desk_reference.md (Astra study base rates) from the verification notes in project files.

Run: python3 -I build_reference.py /mnt/project-files/astra_results > desk_reference.md
Generated from the verified files only; never hand-written. Sections that are code audits, data products or
builds are skipped: the card holds market findings and how to use them.
"""
import glob, os, re, sys

SKIP = re.compile(r"\b(A1[146]|A2[34]|A11|A4[13-6]|A49|code audit|re-audit|rules audit|workflow sweep|still running|still uploading)\b", re.I)
KEEP = re.compile(r"(Read|Result|Implication|Verdict|Use:|Finding|Lean|No rule|no rule|does NOT|not a |OOS|q [<=]|hit|base rate|Sharpe|null)", re.I)
TRADE_ID = re.compile(r"\b[PSM]\d{2}\b")


def main(folder):
    out = ["DESK REFERENCE — Astra study base rates (generated from astra_results/VERIFICATION_*.md; verified results only)",
           "Use: cite a line when a theme or card falls inside its scope. A study that found nothing is a reason NOT to lean on that signal. Never moves p beyond what a rule in force allows.", ""]
    for path in sorted(glob.glob(os.path.join(folder, "VERIFICATION_*.md"))):
        lines = open(path, encoding="utf-8").read().splitlines()
        sec, body, skip = None, [], False

        def flush():
            if sec and not skip and body:
                out.append(sec)
                out.extend(body)
                out.append("")

        bullet = None

        def end_bullet():
            if bullet and KEEP.search(" ".join(bullet)):
                body.extend(TRADE_ID.sub("<card>", b) for b in bullet)

        for ln in lines:
            if ln.startswith("## "):
                end_bullet(); bullet = None
                flush()
                sec, body = ln, []
                skip = bool(SKIP.search(ln))
                continue
            if sec is None or skip:
                continue
            if ln.startswith("- "):
                end_bullet(); bullet = [ln]
            elif ln.startswith("  ") and bullet:
                bullet.append(ln)
            else:
                end_bullet(); bullet = None
        end_bullet()
        flush()
        # round 11 / 13 notes are a table and paragraphs, not "## " sections
        extra = []
        for ln in lines:
            m = re.match(r"\| (A3[89]|A40|A42) [^|]*\|[^|]*\|[^|]*\| (.*) \|$", ln)
            if m:
                extra.append(f"- {m.group(1)}: {m.group(2)}")
            if re.match(r"(A47|A34|A33) ", ln):
                extra.append("- " + ln)
        if extra:
            out.append("## " + os.path.basename(path)[:-3].replace("VERIFICATION_", "Astra ") + " (short verdicts)")
            out.extend(TRADE_ID.sub("<card>", e) for e in extra)
            out.append("")
    out.append("END OF DESK REFERENCE")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

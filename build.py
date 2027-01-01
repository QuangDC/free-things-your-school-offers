#!/usr/bin/env python3
"""Checks every file in schools/ and writes README.md, lists/, for/ and data.json. Needs Python 3.11 or newer, nothing else.

  python3 build.py --check   only check the files (used on pull requests)
  python3 build.py           check, then rewrite README.md, lists/ and data.json
"""
import datetime
import html
import json
import pathlib
import re
import sys
import tomllib

from groups import ALL, NEEDS, STUDY, groups_of
from majors import MAJORS

ROOT = pathlib.Path(__file__).parent
CATEGORIES = ["software", "cloud", "storage", "ai", "learning", "library", "news", "hardware", "transport", "health", "food", "culture", "printing", "career", "other"]
COUNTRIES = json.loads((ROOT / "countries.json").read_text("utf-8"))
OFFER = {"name", "category", "summary", "who", "how", "limits", "source", "checked", "found_by"}
SHARED = {"countries", "majors"}  # only in any-school.toml: where the offer holds (nothing = everywhere) and who it is for (nothing = worked out from the words)
NOTE = "<!-- Made by build.py. Edit intro.md or the files in schools/ instead. -->"
FIRST = ["US", "AU", "GB"]  # shown before the other countries, which follow by name
CHECKS = json.loads((ROOT / "checks.json").read_text("utf-8")) if (ROOT / "checks.json").exists() else {"opened": "", "offers": {}}  # made by recheck.py
LINK = r"https?://[^\s<>|()\[\]\"]+"
LEGEND = "✅ = the page says it is free · ❔ = the page names it but does not clearly say it is free · ⚠️ = the link needs a look · 🤖 = found by a script, not read closely yet"
NEEDED = OFFER - {"limits", "how", "found_by"}


def read(path, today):
    """Returns (data, problems) for one file."""
    bad = []
    try:
        d = tomllib.loads(path.read_text("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        return None, [f"cannot be read: {e}"]
    anyone = path.name == "any-school.toml"
    if not anyone:
        for k in ("name", "country", "website"):
            if not isinstance(d.get(k), str) or not d[k].strip():
                bad.append(f"`{k}` is missing")
        if d.get("website") and not re.fullmatch(LINK, str(d["website"])):
            bad.append("`website` must be one full web address")
        if d.get("country") and d["country"] not in COUNTRIES:
            bad.append(f"country `{d['country']}` is not a known two-letter code (see countries.json)")
        elif d.get("country") and path.parent.name != d["country"]:
            bad.append(f"the file should be in schools/{d['country']}/")
        if not re.fullmatch(r"[a-z0-9-]+\.toml", path.name):
            bad.append("use only small letters, numbers and - in the file name")
    extra = set(d) - {"name", "local_name", "country", "website", "offers"}
    if extra:
        bad.append(f"unknown field: {', '.join(sorted(extra))}")
    offers = d.get("offers")
    if not isinstance(offers, list) or not offers or not all(isinstance(o, dict) for o in offers):
        return d, bad + ["add at least one [[offers]] block"]
    seen = set()
    for n, o in enumerate(offers, 1):
        at = f"offer {n} ({o.get('name', 'no name')})"
        for k in sorted(NEEDED):
            if not str(o.get(k, "")).strip():
                bad.append(f"{at}: `{k}` is missing")
        known = OFFER | SHARED if anyone else OFFER
        if set(o) - known:
            bad.append(f"{at}: unknown field: {', '.join(sorted(set(o) - known))}")
        for k, allowed in (("countries", set(COUNTRIES)), ("majors", {m[0] for m in MAJORS})) if anyone else ():
            if not isinstance(o.get(k, []), list) or not all(isinstance(x, str) and x in allowed for x in o.get(k, [])):
                bad.append(f"{at}: `{k}` must be a list of: {', '.join(sorted(allowed)) if k == 'majors' else 'two-letter codes from countries.json'}")
        if o.get("category") and o["category"] not in CATEGORIES:
            bad.append(f"{at}: category must be one of: {', '.join(CATEGORIES)}")
        if o.get("source") and not re.fullmatch(LINK, str(o["source"])):
            bad.append(f"{at}: `source` must be one full web address (write brackets as %28 and %29)")
        if o.get("found_by", "script") != "script":
            bad.append(f"{at}: `found_by` can only be \"script\"; remove the line once you have read the page yourself")
        if o.get("checked"):
            c = o["checked"]
            if type(c) is not datetime.date:
                bad.append(f"{at}: write `checked` as a date without quotes, for example 2026-12-30")
            elif c > today + datetime.timedelta(days=1):
                bad.append(f"{at}: `checked` is in the future")
        for k in ("name", "summary", "who", "how", "limits"):
            if len(str(o.get(k, ""))) > 260:
                bad.append(f"{at}: `{k}` is too long, keep it under 260 characters")
        key = str(o.get("name", "")).strip().lower()
        if key and key in seen:
            bad.append(f"{at}: listed twice")
        seen.add(key)
    return d, bad


def cell(s):
    """Plain text that cannot break the table or add its own formatting."""
    s = " ".join(str(s).split())
    return re.sub(r"([\\`*_\[\]<>|#~])", r"\\\1", s)


TITLES = {g[0]: g[1] for g in ALL} | {"other": "Everything else"}
STUDY_FILES = {g[0] for g in STUDY}


def digital(o):
    """Software, apps and subscriptions, as opposed to things like meals, buses or tutoring."""
    return o["category"] in {"software", "cloud", "storage", "ai", "news"} or bool(re.search(r"linkedin learning|coursera|udemy|datacamp|o'reilly|skillshare|pluralsight|codecademy|duolingo|mango languages|rosetta|kanopy|naxos|medici\.tv|headspace|togetherall|talkcampus|timelycare|welltrack|silvercloud|big interview|studiosity|tutor\.com|brainfuse|nettutor|thinkingstorm|smarthinking", o["name"], re.I))


def mark(o):
    """What the last automatic visit to the page found."""
    c = o.get("link", {})
    if c.get("result") in ("gone", "missing", "doubt"):
        return " ⚠️" if c.get("times", 0) >= 2 and (c["result"] == "gone" or c.get("was")) else ""
    return {"free": " ✅", "listed": " ❔"}.get(c.get("result"), "")


def only(o):
    """Where an offer for any school holds, when that is not everywhere."""
    c = o.get("countries") or []
    return "" if not c else "Some countries only. " if len(c) > 3 else f"{' and '.join(COUNTRIES[x] for x in c)} only. "


def items(offers, today):
    """A plain list: no tables and no folded sections, so it also shows in the GitHub phone app. Rows are (offer, other groups)."""
    out = []
    for o, also in sorted(offers, key=lambda x: x[0]["name"].lower()):
        end = lambda s: s.strip() if s.strip().endswith((".", "!", "?")) else s.strip() + "."
        text = only(o) + " ".join(end(cell(o.get(k, ""))) for k in ("summary", "limits", "how") if o.get(k, "").strip())
        old = " ⚠️ old" if (today - o["checked"]).days > 365 else ""
        old += " 🤖" if o.get("found_by") else ""
        more = f" Also for: {', '.join(also)}." if also else ""
        out.append(f"- **[{cell(o['name'])}]({o['source']})**: {text} *For: {end(cell(o['who']))}*{more} Checked {o['checked']}{mark(o)}{old}")
    return "\n".join(out)


def by_field(offers, today, level="##"):
    """One school's offers: fields of study first, then things every student can use. Each offer is shown once."""
    parts = {}
    for o in offers:
        first, *rest = groups_of(o)
        parts.setdefault(first, []).append((o, [TITLES[g] for g in rest]))
    order = sorted((g for g in TITLES if g in parts), key=lambda g: g not in STUDY_FILES)
    out = []
    apps = sorted((o for o in offers if digital(o)), key=lambda o: o["name"].lower())
    if apps:
        out.append(f"{level} Software and subscriptions · {len(apps)}\n\n" + ", ".join(f"[{cell(o['name'])}]({o['source']})" for o in apps) + "\n\nDetails for each one are under its field below.\n")
    return "\n".join(out + [f"{level} {TITLES[g]} · {len(parts[g])}\n\n{items(parts[g], today)}\n" for g in order])


def by_group(data, codes):
    """Writes one page per field of study and per need in for/, returns the two tables for README.md."""
    (ROOT / "for").mkdir(exist_ok=True)
    for old in (ROOT / "for").glob("*.md"):
        old.unlink()
    found = {}
    for f, d in sorted(data.items(), key=lambda x: x[1].get("name", "").lower()):
        for o in d["offers"]:
            for g in groups_of(o):
                found.setdefault(g, {}).setdefault(d.get("country", ""), {}).setdefault(f, (d, []))[1].append(o)
    rows = {}
    titles = [g[:3] for g in ALL] + [("other", "Everything else", "Wi-Fi, laundry, child care and other things that fit nowhere else.")]
    for slug, title, use in titles:
        places = found.get(slug, {})
        if not places:
            continue
        count = sum(len(o) for c in places.values() for _, o in c.values())
        n = sum(len(c) for k, c in places.items() if k)
        page = [NOTE, f"# {title}\n\n**Good for:** {use}\n\n{count} offers · {n} schools · [All groups](../README.md) · 🤖 = found by a script, not read yet\n"]
        if "" in places:
            page.append("## Open to students of any eligible school\n\n" + "\n".join(f"- [{cell(o['name'])}]({o['source']}): {only(o)}{cell(o['summary'])}" for _, L in places[""].values() for o in L) + "\n")
        for c in codes:
            if c in places:
                page.append(f"## {COUNTRIES[c]} · {len(places[c])} school{'s' if len(places[c]) > 1 else ''}\n")
                for d, L in places[c].values():
                    page.append(f"- **{cell(d['name'])}**: " + ", ".join(f"[{cell(o['name'])}]({o['source']}){' 🤖' if o.get('found_by') else ''}" for o in L))
                page.append("")
        (ROOT / "for" / f"{slug}.md").write_text("\n".join(page).rstrip() + "\n", "utf-8")
        rows[slug] = f"| **[{title}](for/{slug}.md)** | {use} | {count} | {n} |"
    head = "| {} | Good for | Offers | Schools |\n|---|---|---|---|\n"
    pick = lambda groups: "\n".join(rows[g[0]] for g in groups if g[0] in rows)
    return ("## 3. Compare schools by field\n\n" + head.format("Field") + pick(STUDY) + "\n\n**By what you need**\n\n" + head.format("Need") + pick(NEEDS)
            + ("\n" + rows["other"] if "other" in rows else "") + "\n\nOne offer can be in several groups.\n")


def main():
    today = datetime.date.today()
    files = sorted((ROOT / "schools").rglob("*.toml"))
    data, failed = {}, 0
    for f in files:
        d, bad = read(f, today)
        for b in bad:
            failed += 1
            print(f"{f.relative_to(ROOT)}: {b}")
        data[f] = d
        if not bad:
            for o in d["offers"]:
                o["link"] = CHECKS["offers"].get(f.relative_to(ROOT / "schools").as_posix() + "#" + o["name"], {})
    stray = [f for f in (ROOT / "schools").rglob("*") if f.is_file() and f.suffix != ".toml" and not f.name.startswith(".")]
    for f in stray:
        failed += 1
        print(f"{f.relative_to(ROOT)}: only .toml files belong here")
    if failed:
        print(f"\n{failed} thing(s) to fix.")
        return 1
    schools = [(f, d) for f, d in data.items() if f.name != "any-school.toml"]
    print(f"All good: {len(schools)} schools, {sum(len(d['offers']) for d in data.values())} offers.")
    if "--check" in sys.argv:
        return 0

    parts, codes = [], sorted({d["country"] for _, d in schools}, key=lambda c: (FIRST.index(c) if c in FIRST else len(FIRST), COUNTRIES[c]))
    total = sum(len(d["offers"]) for d in data.values())
    robot = sum(bool(o.get("found_by")) for d in data.values() for o in d["offers"])
    parts.append(f"**{total} offers · {len(schools)} schools · {len(codes)} countries**\n\n{total - robot} offers were read and confirmed on the official page. {robot} are marked 🤖: a script found them and they still need a reader." + (f"\n\nEvery link was last opened by a script on **{CHECKS['opened']}**: {sum(mark(o) == ' ✅' for d in data.values() for o in d['offers'])} pages say in so many words that the offer is free." if CHECKS["opened"] else "") + f"\n\n{LEGEND}\n")
    parts.append("## 1. Find your school\n\nPick a country, then your school. Inside, everything is sorted by field of study.\n\n| Country | Schools | Offers |\n|---|---|---|")
    (ROOT / "lists").mkdir(exist_ok=True)
    for old in (ROOT / "lists").rglob("*.md"):
        old.unlink()
    for c in codes:
        here = sorted((x for x in schools if x[1]["country"] == c), key=lambda x: x[1]["name"].lower())
        count = sum(len(d["offers"]) for _, d in here)
        parts.append(f"| **[{COUNTRIES[c]}](lists/{c}.md)** | {len(here)} | {count} |")
        top = f"# {COUNTRIES[c]}\n\n**{count} offers · {len(here)} schools** · [All countries](../README.md) · [Add your school](../CONTRIBUTING.md)\n"
        (ROOT / "lists" / c).mkdir(exist_ok=True)
        index = []
        for f, d in here:
            local = f" ({cell(d['local_name'])})" if d.get("local_name") and d["local_name"] != d["name"] else ""
            n, apps = len(d["offers"]), sum(map(digital, d["offers"]))
            index.append(f"- **[{cell(d['name'])}]({c}/{f.stem}.md)**{local} · {n} offer{'s' if n > 1 else ''}" + (f", {apps} software and subscriptions" if apps else ""))
            page = f"# {cell(d['name'])}{local}\n\n**{n} offer{'s' if n > 1 else ''}** · [School website]({d['website']}) · [All schools in {COUNTRIES[c]}](../{c}.md) · [Edit this school](../../{f.relative_to(ROOT).as_posix()})\n\n{LEGEND}\n"
            (ROOT / "lists" / c / f"{f.stem}.md").write_text("\n".join([NOTE, page, by_field(d["offers"], today)]).rstrip() + "\n", "utf-8")
        (ROOT / "lists" / f"{c}.md").write_text("\n".join([NOTE, top + "\nPress a school to see what it offers, sorted by field of study.\n"] + index) + "\n", "utf-8")
    anyone = next((d for f, d in data.items() if f.name == "any-school.toml"), None)
    if anyone:
        parts.append("\n## 2. Free at any school\n\nOpen to students of any eligible school, once you prove you study there.\n\n" + by_field(anyone["offers"], today, "###") + "\n")
    parts.append("\n" + by_group(data, codes))
    head = (ROOT / "intro.md").read_text("utf-8")
    (ROOT / "README.md").write_text(NOTE + "\n" + head.replace("{{LIST}}", "\n".join(parts).rstrip()), "utf-8")
    (ROOT / "data.json").write_text(json.dumps([{"file": f.relative_to(ROOT).as_posix(), **d, "offers": [{**o, "groups": groups_of(o)} for o in d["offers"]]} for f, d in data.items()], ensure_ascii=False, indent=1, default=str) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

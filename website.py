#!/usr/bin/env python3
"""Makes the website from schools/ and checks.json into _site/. Needs Python 3.11 or newer, nothing else.

  python3 website.py            then open it with: python3 -m http.server -d _site
"""
import datetime
import json
import pathlib
import re
import shutil
import sys
import tomllib
import unicodedata
from html import escape as esc

from build import CHECKS, COUNTRIES, ROOT, mark, only
from groups import NEEDS, STUDY, groups_of
from majors import MAJORS, majors_of

OUT = ROOT / "_site"
REPO = "https://github.com/QuangDC/free-things-your-school-offers"
ORDER = ["office-notes-storage", "ai-tools", "laptops-equipment", "books-library", "printing", "getting-around", "food", "health", "help-with-classes", "memberships", "job-hunting", "legal-tax-money", "fun-culture", "majors", "other"]
TITLES = {g[0]: g[1] for g in NEEDS} | {"majors": "Tools for certain majors", "other": "Everything else"}
STUDY_SLUGS = {g[0] for g in STUDY}
SMALL = {"of", "the", "and", "at", "in", "for", "de", "des", "du", "la", "le", "di", "da", "do", "und", "fur", "et", "y", "e"}
PACK = "GitHub Student Developer Pack"


def plain(s):
    """Small letters without accents, the same way app.js does it."""
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d").replace("ł", "l").replace("ø", "o").replace("ß", "ss").replace("ı", "i"))
    return re.sub(r"['’‘ʻ`]|(?<=\w)&(?=\w)", "", "".join(c for c in s if not unicodedata.combining(c)))


# Short names that cannot be worked out from the name or the web address.
ALIASES = {"AU/university-of-sydney": "usyd", "US/university-of-california-berkeley": "ucb cal"}


# Another name of the school, for the search only: the English one when the list has the name in the school's own language, or an old one.
OTHER = json.loads((ROOT / "other_names.json").read_text("utf-8"))


def more_words(d):
    """Extra words the search knows: the other name, and "university" for Universität, Università, Uniwersytet..."""
    extra = OTHER.get(d["path"][:-5], "")
    if re.search(r"\b(universi[dt]|univerz|uniwers|sveucilist|yliopisto|egyetem)", plain(d["name"])) and "university" not in plain(f"{d['name']} {extra}"):
        extra += " university"
    return extra.strip()


def nicknames(d):
    """Short names people type: first letters (HUST, and BKHN from the local name), U of T, and the name in the web address (ucla.edu)."""
    found = []
    for name in (d["name"], d.get("local_name", "")):
        words = [w for w in re.findall(r"[a-z0-9\u0370-\u052f]+", plain(name)) if w not in SMALL | {"и", "та", "імені", "имени", "και"}]
        if len(words) > 1:
            found.append("".join(w[0] for w in words))
            short = [w for w in words if w not in {"truong", "dai", "hoc", "vien"}]
            if len(short) > 1:
                found.append("".join(w[0] for w in short))
    if m := re.match(r"(?:the )?university of ([a-z])", plain(d["name"])):
        found += ["uo" + m[1], "uof" + m[1]]
    if m := re.match(r"universite de ([a-z])", plain(d["name"])):
        found.append("ude" + m[1])
    host = re.sub(r"^www\d?\.", "", d["website"].split("/")[2].lower()).split(":")[0].split(".")
    ends = {"edu", "ac", "co", "com", "org", "net", "gov", "gob", "sch", "univ"}
    label = next((p for p in reversed(host[:-1]) if p not in ends), host[0])
    return " ".join(dict.fromkeys([*found, label, label.replace("-", ""), *ALIASES.get(d["path"][:-5], "").split()]))


def sentence(s):
    s = s.strip()
    return s if not s or s.endswith((".", "!", "?", "。")) else s + "."


def state(o):
    """(short name, label, explanation) of what the last visit to the page found."""
    m = mark(o)
    if "✅" in m:
        return "free", "Free", ""
    if "⚠" in m:
        return "ask", "Ask first", "The official page changed since this was added. It may have ended."
    if "❔" in m:
        return "ask", "Ask first", "The official page names this but does not clearly say it is free."
    if o["link"].get("result") in ("missing", "doubt", "gone"):
        return "ask", "Ask first", "Our script opened the official page but could not confirm this on it. Read the page before you count on it."
    return "ask", "Ask first", "Our script could not open the official page again, so check that it is still free."


def facts(o):
    rows = [("Who", sentence(o["who"])), ("How", sentence(o.get("how", ""))), ("Limits", sentence(o.get("limits", "")))]
    return [(k, v) for k, v in rows if v]


def item(o, open_, where=True):
    """where: say in which countries an offer for any school holds."""
    s, label, why = state(o)
    day = o["checked"]
    body = "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in facts(o)) + (f"<dt>Cost</dt><dd>{why}</dd>" if why else "")
    return (f'<li data-m="{" ".join(o["majors"])}"><details{" open" if open_ else ""}><summary><b>{esc(o["name"])}</b> <i class="{s}">{label}</i>'
            f'<span>{esc((only(o) if where else "") + sentence(o["summary"]))}</span></summary><dl>{body}</dl>'
            f'<p><a class="go" href="{esc(o["source"])}" rel="noopener">Open the official page</a> <small>Checked {day.day} {day:%b %Y}</small></p></details></li>')


def sections(offers):
    parts = {}
    for o in offers:
        needs = [g for g in o["groups"] if g not in STUDY_SLUGS and g != "other"]
        parts.setdefault(needs[0] if needs else "majors" if set(o["groups"]) & STUDY_SLUGS or o["majors"] else "other", []).append(o)
    few, out = len(offers) <= 5, []
    for g in ORDER:
        if g in parts:
            rows = sorted(parts[g], key=lambda o: (state(o)[0] != "free", o["name"].lower()))
            out.append(f'<section><h2>{TITLES[g]}</h2><ul class="list">{"".join(item(o, few) for o in rows)}</ul></section>')
    return "".join(out)


def page(path, title, about, body, kind=""):
    up = "../" * path.count("/")
    html = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)}</title><meta name="description" content="{esc(about)}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(about)}">'
            f'<meta name="color-scheme" content="light dark"><link rel="icon" href="{up}icon.svg"><link rel="stylesheet" href="{up}style.css"><script defer src="{up}app.js"></script></head>'
            f'<body data-up="{up}" data-kind="{kind}"{f' data-country="{path[:2]}"' if kind == "school" else ""}><header><a href="{up or "./"}">Free things your school offers</a></header><main>{body}</main>'
            f'<footer><p>Most entries on this site were found and checked by software, not by a person. Open the official page before you count on one.</p>'
            f'<p><a href="{REPO}/issues/new/choose">Something is wrong or missing</a> <a href="{REPO}">How this list is made</a></p>'
            f'<p>Not run by, or connected to, any school or company named here.</p></footer></body></html>')
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html, "utf-8")


PICK = ('<label class="pick" hidden>I study <select id="major"><option value="">any subject</option>'
        + "".join(f'<option value="{m[0]}">{esc(m[1])}</option>' for m in MAJORS) + "</select></label>")


def main():
    schools, anyone = [], None
    for f in sorted((ROOT / "schools").rglob("*.toml")):
        d = tomllib.loads(f.read_text("utf-8"))
        for o in d["offers"]:
            o["link"] = CHECKS["offers"].get(f.relative_to(ROOT / "schools").as_posix() + "#" + o["name"], {})
            o["groups"] = groups_of(o)
            o["majors"] = o["majors"] if "majors" in o else majors_of(o, o["groups"], d.get("name", ""))
        if f.name == "any-school.toml":
            anyone = d
        else:
            d["path"] = f"{d['country']}/{f.stem}.html"
            schools.append(d)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for f in (ROOT / "web").iterdir():
        shutil.copy(f, OUT / f.name)
    (OUT / ".nojekyll").write_text("")

    def land(c, subjects=False):
        """What every student in this country gets, whatever the school; with subjects=True what only some majors get."""
        L = sorted((o for o in anyone["offers"] if c in o.get("countries", []) and bool(o["majors"]) == subjects), key=lambda o: o["name"].lower())
        title = f"For some subjects, at any school in {COUNTRIES[c]}" if subjects else f"For every student in {COUNTRIES[c]}"
        return f'<section class="land"><h2>{esc(title)}</h2><ul class="list">{"".join(item(o, False, False) for o in L)}</ul></section>' if L else ""

    for d in schools:
        n, free = len(d["offers"]), sum(state(o)[0] == "free" for o in d["offers"])
        local = d.get("local_name", "") if d.get("local_name") != d["name"] else ""
        count = f"{free} free thing{'s' * (free != 1)}" if free else ""
        ask = f"{n - free} to ask about" if n > free else ""
        names = ", ".join(o["name"] for o in d["offers"][:5])
        page(d["path"], f"{d['name']}: {'free things for students' if free else 'things students can ask for'}", f"{names}. Official links, who can get it and how."[:300],
             f'<h1>{esc(d["name"])}</h1>' + (f'<p class="local">{esc(local)}</p>' if local else "")
             + f'<p class="sub">{" and ".join(x for x in (count, ask) if x)} for students.</p><p class="links"><a href="{d["country"]}.html">{esc(COUNTRIES[d["country"]])}</a> <a href="{esc(d["website"])}" rel="noopener">School website</a></p>'
             .replace(f'href="{d["country"]}.html"', f'href="../{d["country"]}.html"')
             + PICK + '<div id="mine"></div><div id="all">' + sections(d["offers"]) + '</div>' + land(d["country"])
             + '<section id="any"><h2>Also free at any school</h2><p>Software, subscriptions and memberships you can ask for yourself. Pick your subject above to see the ones for you. <a href="../any.html">See them all</a></p></section>', "school")

    pack = [o for o in anyone["offers"] if PACK in o["who"]]
    rest = [o for o in anyone["offers"] if PACK not in o["who"]]
    page("any.html", "Free for students at any school", "Software, subscriptions and tools every student can ask for, with official links.",
         '<h1>Free at any school</h1><p class="sub">Ask for these yourself. Most want proof that you are a student, and some depend on your country or age.</p>' + PICK + '<div id="mine"></div><div id="all">' + sections(rest)
         + f'</div><section id="pack"><h2>{PACK}</h2><p>One sign-up on GitHub opens all {len(pack)} of these. Mostly for people who write code.</p><p id="fits"></p><ul class="list">{"".join(item(o, False) for o in sorted(pack, key=lambda o: o["name"].lower()))}</ul></section>', "any")
    (OUT / "any.json").write_text(json.dumps([{"m": o["majors"], "c": o.get("countries", []), "pack": PACK in o["who"], "html": item(o, False)} for o in sorted(anyone["offers"], key=lambda o: o["name"].lower())], ensure_ascii=False, separators=(",", ":")), "utf-8")

    by = {}
    for d in schools:
        by.setdefault(d["country"], []).append(d)
    for c, L in by.items():
        rows = "".join(f'<li><a href="{d["path"]}">{esc(d["name"])}</a> <small>{len(d["offers"])}{" · " + esc(d["local_name"]) if d.get("local_name") and d["local_name"] != d["name"] else ""}</small></li>' for d in sorted(L, key=lambda d: plain(d["name"])))
        page(f"{c}.html", f"Free things for students in {COUNTRIES[c]}", f"What {len(L)} schools in {COUNTRIES[c]} give their students for free.",
             f'<h1>{esc(COUNTRIES[c])}</h1><p class="sub">{len(L)} school{"s" * (len(L) != 1)}. The number is how many things we found.</p>{land(c)}{land(c, True)}<h2>Schools</h2><ul class="names">{rows}</ul>')
    (OUT / "schools.json").write_text(json.dumps({"countries": {c: COUNTRIES[c] for c in by}, "schools": [[d["path"][3:-5], d["country"], d["name"], d.get("local_name", ""), nicknames(d), len(d["offers"]), more_words(d)] for d in schools]}, ensure_ascii=False, separators=(",", ":")), "utf-8")

    total = sum(len(d["offers"]) for d in schools)
    places = "".join(f'<li><a href="{c}.html">{esc(COUNTRIES[c])}</a> <small>{len(by[c])}</small></li>' for c in sorted(by, key=lambda c: plain(COUNTRIES[c])))
    page("index.html", "Free things your school offers", f"Type your school to see what it already gives you for free. {len(schools)} schools in {len(by)} countries.",
         '<h1>Before you pay, check your school.</h1><p class="lead">Software, laptops, bus rides, tutoring, food. Many schools give these to students for free, and few students hear about it.</p>'
         '<form id="find" role="search"><label for="q">Your school</label><input id="q" type="search" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Name or short name, like RMIT" enterkeyhint="go">'
         f'<div id="found" aria-live="polite"></div></form>{PICK}'
         f'<p id="last"></p><p class="sub">{total:,} things at {len(schools):,} schools. School not here? <a href="any.html">See what is free at any school</a></p>'
         f'<section><h2>Browse by country</h2><ul class="names">{places}</ul></section>', "home")
    print(f"Website ready: {len(schools)} schools, {total + len(anyone["offers"])} offers, {sum(1 for _ in OUT.rglob('*.html'))} pages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

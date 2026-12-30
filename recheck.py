#!/usr/bin/env python3
"""Opens every link in schools/ again and writes what it found to checks.json. No AI, nothing to install.

  python3 recheck.py                    open every link
  python3 recheck.py --sample 200       only some of them, to try a change
  python3 recheck.py --problems         print the links that need a person, as a Markdown list

Results: free        the page names the offer and says it is free
         listed      the page names the offer, but does not say in so many words that it is free
         doubt       next to the offer the page says it is not for students, not free, or no longer there
         missing     the page opens, but no longer names the offer
         gone        the page does not exist any more
         blocked     the site did not let the script in, so nothing is known
It obeys robots.txt and never opens two pages of one site at the same time.
"""
import collections
import concurrent.futures
import datetime
import gzip
import html
import json
import os
import pathlib
import random
import re
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

ROOT = pathlib.Path(__file__).parent
FILE = ROOT / "checks.json"
AGENT = "Mozilla/5.0 (compatible; link-checker)"
PROBLEM = {"doubt", "missing", "gone"}
# How pages write the common offers. Any other offer is looked up by the longer words in its name.
WORDS = {
    "Tutoring": r"tutor", "Counselling": r"counsell?ing|counsell?or", "Laptops for students": r"laptop|chromebook|hotspot|loaner",
    "Microsoft 365": r"(microsoft|office|m) ?-?365|(microsoft|ms) office|office suite", "Bus, shuttle or transit rides": r"\bbus(es)?\b|shuttle|transit|metro|\brail\b|u-?pass|\brides?\b|fare",
    "Food pantry": r"pantry|food (bank|shelf|cupboard)|groceries", "Camera and equipment loans": r"camera|equipment|calculator|projector|audio|tripod", "Free printing": r"print",
    "Campus gym": r"\bgym|fitness|recreation|work ?out", "Career closet": r"closet|attire|clothing|clothes|\bsuits?\b", "Legal help": r"legal|attorney|lawyer",
    "Period products": r"period|menstrual|tampon|\bpads\b|hygiene", "Tax return help": r"\btax|\bVITA\b", "Makerspace and 3D printing": r"3-?d[ -]print|maker ?space",
    "Adobe Creative Cloud": r"creative cloud|adobe", "Tutor.com": r"tutor\.com", "MATLAB": r"matlab", "SPSS statistics software": r"spss", "SPSS Statistics": r"spss",
    "Autodesk software": r"autodesk|autocad", "ChatGPT Edu": r"chatgpt", "Google Gemini": r"gemini", "Microsoft Copilot": r"copilot", "Welltrack Boost": r"well ?track",
    "Claude for Education": r"claude", "New York Times": r"new york times|nyt(imes)?\b", "Wall Street Journal": r"wall street journal|\bwsj\b", "LinkedIn Learning": r"linkedin ?learning|lynda",
}
FREE = re.compile(r"(?<!sugar[ -])(?<!feel )(?<!toll[ -])(?<!smoke[ -])(?<!drug[ -])(?<!hands[ -])\bfree\b(?! (trial|time|speech|will|throw))|\b(no|without|zero)[ -]?(additional |extra |any |added )?(cost|charge|fee)s?\b|complimentary|included (in|with) (your )?(tuition|fees)|paid for by the|(covered|funded) by (the )?(student|activity|tuition)|gratuit|gratis|kostenlos|kostenfrei|kosteloos|kostnadsfri|maksut(on|ta|tom)|ilmai(nen|sek|sia|seksi)|tasuta|zdarma|bezpłatn|darmow|bezplatn|brezplačn|besplatn|ingyen|nemokam|bezmaksas|ókeypis|δωρεάν|ücretsiz|бесплатн|безкоштовн|безплатн|cuma-cuma|percuma|miễn phí|無料|無償|免费|免費|무료|무상|ฟรี|مجان|رایگان|חינם|निःशुल्क|मुफ्त|বিনামূল্যে", re.I)
DOUBT = re.compile(r"\bnot (free|(offered|available|open) (to|for) students)|no longer (available|offered|provided)|has been discontinued|students (must|can|may|need to|will need to) (purchase|buy)", re.I)
DEAD = re.compile(r"page (was |could |can ?)?not (be )?found|404 (error|not found)|error 404|page (you requested )?(no longer|does ?n.t) exist", re.I)
COMMON = {"free", "student", "students", "access", "campus", "university", "college", "school", "with", "from", "your", "service", "services", "software", "programme", "program", "library", "online", "through", "including"}


def fetch(url, wait=15, cap=1_500_000):
    ask = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,*/*"})
    with urllib.request.urlopen(ask, timeout=wait) as r:
        body = r.read(cap)
        kind = r.headers.get_content_type()
        chars = r.headers.get_content_charset() or "utf-8"
        where = r.geturl()
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    try:
        return where, kind, body.decode(chars, "replace")
    except LookupError:
        return where, kind, body.decode("utf-8", "replace")


def lines(page):
    page = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>|<!--.*?-->", " ", page)
    page = re.sub(r"(?i)</?(p|li|div|h\d|br|tr|td|th|ul|ol|section|article|dd|dt|summary|button)\b[^>]*>", "\n", page)
    page = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return [s for s in (re.sub(r"\s+", " ", x).strip() for x in page.split("\n")) if s]


def pattern(name):
    if name in WORDS:
        return re.compile(WORDS[name], re.I)
    words = [w for w in re.findall(r"[\w'+&.-]{3,}", name) if w.lower() not in COMMON and (len(w) > 3 or w.isupper())]
    return re.compile("|".join(re.escape(w) for w in words) or re.escape(name), re.I)


def judge(name, text):
    """Looks at the lines that name the offer and the few lines after them."""
    rx, found = pattern(name), "missing"
    doubt = False
    for i, line in enumerate(text):
        if not rx.search(line):
            continue
        if found == "missing":
            found = "listed"
        if len(line) > 60:  # a paragraph: the word "free" must be near the offer
            near = " ".join(line[max(0, m.start() - 220):m.end() + 220] for m in rx.finditer(line))
            if len(line) < 260 and i + 1 < len(text):
                near += " " + text[i + 1][:220]
        else:               # a heading: look at what follows it
            near = line + " " + " ".join(text[i + 1:i + 5])[:500]
        if DOUBT.search(near):
            doubt = True
        elif FREE.search(near):
            return "free"
    return "doubt" if doubt else found


def site(jobs, stop):
    """All links of one site, one after another. jobs: {url: [(key, offer name)]}"""
    out, robots = {}, None
    for n, (url, wanted) in enumerate(jobs.items()):
        if time.time() > stop:
            break
        base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
        if robots is None:
            robots = urllib.robotparser.RobotFileParser()
            try:
                robots.parse(fetch(base + "/robots.txt", 8, 300_000)[2].splitlines())
            except Exception as e:
                if getattr(e, "code", 0) in (401, 403):
                    robots.disallow_all = True
                else:
                    robots.allow_all = True
        result, text = "", None
        if not robots.can_fetch(AGENT, url):
            result = "blocked"
        for attempt in range(2):
            if result:
                break
            if n or attempt:
                time.sleep(1 + attempt)
            try:
                where, kind, page = fetch(url)
                if "html" not in kind and "text" not in kind:
                    result = "blocked"  # a PDF, for example, which this script cannot read
                    break
                text = lines(page)
                title = re.search(r"(?is)<title[^>]*>(.*?)</title>", page)
                home = urllib.parse.urlsplit(where).path.strip("/") == "" and urllib.parse.urlsplit(url).path.strip("/") != "" and not urllib.parse.urlsplit(where).query
                if (title and DEAD.search(title[1])) or (len(text) < 60 and DEAD.search(" ".join(text))) or home:
                    result = "gone"
                elif sum(map(len, text)) < 400:
                    result = "blocked"  # an empty shell that needs a real browser
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    if attempt:
                        result = "gone"
                else:
                    result = "blocked"
            except Exception:
                if attempt:
                    result = "blocked"
        for key, name in wanted:
            out[key] = result or judge(name, text)
    return out


def everything():
    for f in sorted((ROOT / "schools").rglob("*.toml")):
        d = tomllib.loads(f.read_text("utf-8"))
        for o in d["offers"]:
            yield f.relative_to(ROOT / "schools").as_posix() + "#" + o["name"], d, o


def problems(checks):
    """Offers that failed on two different days: every dead link, and pages that used to name the offer and stopped."""
    where = "https://github.com/" + os.environ.get("GITHUB_REPOSITORY", "QuangDC/free-things-your-school-offers")
    out = []
    for key, d, o in everything():
        c = checks["offers"].get(key, {})
        if c.get("result") in PROBLEM and c.get("times", 0) >= 2 and (c["result"] == "gone" or c.get("was")):
            why = {"gone": "the page is gone", "missing": "the page no longer names it", "doubt": "the page says it is not for students, not free, or no longer there"}[c["result"]]
            out.append(f"- [ ] **{d.get('name', 'Any school')}**, [{o['name']}]({o['source']}): {why} ([file]({where}/blob/main/schools/{key.split('#')[0]}))")
    return out


def main():
    checks = json.loads(FILE.read_text("utf-8")) if FILE.exists() else {"opened": "", "offers": {}}
    if "--problems" in sys.argv:
        found = problems(checks)
        if found:
            print("\n".join(found[:300]))
        return
    today, start = datetime.date.today().isoformat(), time.time()
    jobs = collections.defaultdict(lambda: collections.defaultdict(list))
    keys = set()
    for key, _, o in everything():
        keys.add(key)
        jobs[urllib.parse.urlsplit(o["source"]).netloc.lower()][o["source"]].append((key, o["name"]))
    sites = list(jobs.values())
    random.Random(today).shuffle(sites)
    if "--sample" in sys.argv:
        sites = sites[:int(sys.argv[sys.argv.index("--sample") + 1])]
    new = {}
    with concurrent.futures.ThreadPoolExecutor(48) as pool:
        for part in pool.map(lambda j: site(j, start + 1500), sites):
            new.update(part)
    old = {k: v for k, v in checks["offers"].items() if k in keys}
    for key, result in new.items():
        before = old.get(key, {})
        if result == "blocked" and before.get("result") not in (None, "blocked"):
            continue  # keep the last thing that is known
        if before.get("result") == result:
            again = before.get("times", 1) + (before.get("day") != today and result in PROBLEM)
            old[key] = {**before, "times": again, "day": today} if result in PROBLEM else before
        else:
            old[key] = {"result": result, "day": today} | ({"times": 1} if result in PROBLEM else {})
            good = before.get("was") or (before.get("result") if before.get("result") in ("free", "listed") else None)
            if result in PROBLEM and good:
                old[key]["was"] = good
    if "--sample" not in sys.argv:
        FILE.write_text(json.dumps({"opened": today, "offers": dict(sorted(old.items()))}, ensure_ascii=False, indent=0) + "\n", "utf-8")
    print(len(new), "offers in", round(time.time() - start), "s:", dict(collections.Counter(new.values()).most_common()))
    if "--show" in sys.argv:
        for key, result in new.items():
            if result in PROBLEM:
                print(result, "|", key)


if __name__ == "__main__":
    main()

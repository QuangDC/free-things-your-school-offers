"""Sorts offers by field of study and by need. An offer can be in several groups. Each group:
(file name, title, what it is good for, words to look for in the name (and, for fields of study, the summary), categories that always belong)"""
import re

STUDY = [
    ("computing", "Computing and IT", "Writing code, putting a site or app online, practising cloud and databases.",
     r"\.me domain|name\.com|\.tech domain|\.tech\b|stripe|appwrite|\bclerk\b|new relic|doppler|zyte|arduino|adafruit|pageclip|simple analytics|astra security|deepnote|camber|testmail|browserstack|lambdatest|polypane|requestly|travis ci|codescene|codecov|deepscan|blackfire|honeybadger|devcycle|sqlgate|popsql|vaadin|xojo|poeditor|appfigures|imgbot|qt educational|boot\.dev|educative|cod[eé]dex|scrimba|symfonycasts|gorails|interview cake|algoexpert|aws educate|neve wordpress|axure|github|jetbrains|gitkraken|\btower pro|termius|working copy|datadog|sentry|\bazure\b|heroku|mongodb|localstack|codespace|google skills|master\.dev|bootstrap|\bunity\b|git client|developer|virtual (student )?(lab|computer|desktop|workspace)|vmware|it training", ()),
    ("design-media", "Design, art, film and media", "Editing photos and video, drawing screens, filming, building a portfolio.",
     r"iconscout|icons8|visme|axure|neve wordpress|lumion|polypane|adobe|\bcanva\b|figma|\bsketch (for|design)|foundry|nuke|\bunity\b|camtasia|camera|microphone|lighting|drawing tablet|\bav equipment|media (lab|studio)|multimedia|creative technology|creative and engineering|art and design|\bart\b|box of broadcasts|film stream|film(s|making)", ()),
    ("engineering-architecture", "Engineering and architecture", "Drawing and testing parts and buildings, making prototypes.",
     r"lumion|shapr3d|\bcreo\b|arduino|adafruit|autodesk|autocad|solidworks|\bansys\b|archicad|vectorworks|matlab|simulink|maker ?space|3d print|fabricat|tool lending|hand tools|invention studio|co-lab|arcgis|cityengine|labview|engineering|\bVR\b", ()),
    ("science-maths-data", "Science, maths and data", "Statistics, modelling, maps, chemistry drawings, thesis data.",
     r"\bcarto\b|deepnote|camber|sqlgate|popsql|datacamp|matlab|mathematica|\bspss\b|\bsas\b|\bjmp\b|gurobi|mosek|nvivo|chemdraw|chemoffice|arcgis|statistic|calculator|planetarium|telescope|data science|research software|\beviews\b|\bstata\b|sigmaplot|\bsystat\b|labview|pymol|singlecrystal|\bcapstone\b|qualtrics|\brevman\b|survey software|structural equation|minitab|\bmaple\b|graphpad", ()),
    ("business", "Business, economics and marketing", "Following markets and companies, learning job skills. For Excel and PowerPoint, see Papers, notes and storage.",
     r"wall street journal|\bwsj\b|financial times|the economist|linkedin learning|coursera|\beviews\b|economics|qualtrics|survey software|\bcanva\b|job simulation|\bjmp\b", ()),
    ("writing-languages-humanities", "Writing, languages, journalism and humanities", "Reading the news, checking your writing, citing sources, learning a language.",
     r"grammarly|new york times|newspaper|pressreader|telegraph|journal-constitution|endnote|nvivo|\brevman\b|languages?\b|english conversation|rosetta|writing (advice|lab|cent)|read ?& ?write|box of broadcasts|museum", ("news",)),
]
# No groups yet for law or medicine: almost nothing in the list is made for those students.
NEEDS = [
    ("office-notes-storage", "Papers, notes and storage", "Writing essays, making slides, keeping files safe. Useful in every field.",
     r"dashlane|hazeover|pomodone|lucidchart|todiagram|visme|microsoft|office 365|onedrive|notion|\bmiro\b|zoom pro|acrobat|mailbox|password manager|anti-?virus|security software|jaws|zoomtext|panopto|mirrorop|read ?& ?write|software (bundle|for personal|downloads?)|study (apps|software)|course software|it shop|tigerware|iuware|appsanywhere", ("storage",)),
    ("ai-tools", "AI tools", "Explaining, summarising, coding help. Check your course rules first.", r"chatgpt|copilot|gemini|notebooklm|clarity ai|grammarly|firefly|ai assistant", ("ai",)),
    ("laptops-equipment", "Laptops and equipment to borrow", "When yours breaks, or you never had one.", r"laptop|chromebook|ipad|hotspot|equipment|headphone|calculator|camera|power charger", ("hardware",)),
    ("help-with-classes", "Help with classes", "Someone to explain a hard subject, free courses, exam practice.", r"tutor|study (help|sessions)|exam practice|learning (skills|labs?|hub)|writing (advice|lab|cent)|linkedin learning|coursera|studiosity|brainfuse|nettutor|thinkingstorm|smarthinking", ("learning",)),
    ("books-library", "Books and library", "Textbooks, articles and databases you would otherwise pay for.", r"textbook|\be-?books?\b|interlibrary|library (borrowing|databases|services|research)|digital library|second-?hand book", ("library",)),
    ("printing", "Printing", "Paper pages, posters and 3D prints.", r"\bprint(ing|s)?\b", ("printing",)),
    ("getting-around", "Getting around", "Buses, trains, shuttles, bikes and safe rides home.", r"\bbus(es)?\b|shuttle|transit|bike|escort", ("transport",)),
    ("food", "Food", "Groceries and meals when money is short.", r"pantry|food bank|groceries|breakfast", ("food",)),
    ("health", "Health, counselling and gym", "Someone to talk to, check-ups, a place to exercise, period products.", r"counsell?ing|\bgym\b|fitness|period products", ("health",)),
    ("memberships", "Student memberships", "Journals, courses and job boards from the professional bodies of your field.", r"^(?!.*\b(sport|art|museum|vvta)\b).*\b(student|teacher)s?'? membership", ()),
    ("job-hunting", "Finding a job", "Clothes for the interview, photos, skills for your CV.", r"career|interview|headshot|professional cloth|linkedin learning|internship|closet", ("career",)),
    ("legal-tax-money", "Legal, tax and money help", "Trouble with a landlord, a contract, a tax form or a bill.", r"\bynab\b|legal (?!database)|legal$|attorney|law for learners|\btax\b|notary|financial (help|counselling|coaching)|advice (bureau|centre)|student advice|casework|single stop|free store", ()),
    ("fun-culture", "Museums, films, sport and fun", "Cheap ways to have a good weekend.", r"museum|botanic|kanopy|film|movie|tickets?\b|game|kayak|music|artspass|art collection", ("culture",)),
]
ALL = [(*g[:3], re.compile(g[3], re.I), g[4]) for g in STUDY + NEEDS]
_STUDY = {g[0] for g in STUDY}


def groups_of(offer):
    """File names of every group this offer belongs to; ["other"] when none fits."""
    long = offer["name"] + ("" if offer.get("found_by") else " " + offer["summary"])
    return [s for s, _, _, words, cats in ALL if offer["category"] in cats or words.search(long if s in _STUDY else offer["name"])] or ["other"]

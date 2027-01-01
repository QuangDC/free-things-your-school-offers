"""The majors a student can pick on the website, and which offers belong to each.
(short name, title, groups from groups.py that always belong, words to look for in the offer's name, words in `who` that mean it is for this major)"""
import re

MAJORS = [
    ("cs", "Computer science, IT", ("computing",), r"datacamp|matlab|\baws\b|amazon web services|cloud comput|high-throughput|high.performance comput|supercomput|vmware|virtual firewall|cisco", r"software (development|engineering) students|cyber ?security|comput(er|ing) (science|students)|\bIT students|informatics"),
    ("data", "Data science, maths, statistics", ("science-maths-data",), r"jupyter|\bdata\b|high-throughput|high.performance comput|comsol", r"math|statistic|data science"),
    ("engineering", "Engineering", ("engineering-architecture",), r"minitab|labview|\bjmp\b|laser cut|civil 3d|civil suite|comsol|solid ?edge|siemens nx|\bcatia\b|aspen|multisim|\bcad\b", r"engineering"),
    ("architecture", "Architecture, construction", (), r"autodesk|autocad|archicad|vectorworks|lumion|sketchup|rhino|revit|3d print|maker ?space|plotter|poster print|creative cloud|creative suite|arcgis|cityengine|civil 3d|civil suite|bentley", r"architect|construction"),
    ("science", "Physics, chemistry, biology", ("science-maths-data",), r"endnote|zotero|lab coat|3d print|labarchives|lab notebook|comsol|high-throughput", r"chemi|biolog|physic|science students"),
    ("health", "Medicine, nursing, health", (), r"labarchives|lab notebook|medical article|\bspss\b|graphpad|endnote|zotero|revman|nvivo|redcap|anatomy|uptodate|amboss|osmosis|stethoscope|scrubs|uniforms?\b|\bstata\b|\bsas\b|\bjmp\b", r"nurs(ing|es?) |medicine|medical (school|student|scien)|pharmacy student|\bdental student|public health|health science|\bBPT\b|veterinar"),
    ("psychology", "Psychology, social sciences", (), r"\bspss\b|nvivo|qualtrics|survey software|\bstata\b|\bsas\b|\bjmp\b|endnote|zotero|structural equation|atlas\.ti|maxqda|statistic", r"psychology (student|major|grad)|social (science|work) student"),
    ("business", "Business, economics, marketing", ("business",), r"\bstata\b|\bspss\b|bloomberg|tableau|power bi|professional cloth|job simulation|^business (resources|development)", r"business (school|student|major)|economics student|\bMBA\b|management student"),
    ("law", "Law, politics", ("news",), r"casebook|lexis|westlaw|legal research|moot|the economist|new york times|wall street journal|financial times|washington post|newspaper|pressreader|endnote|zotero", r"\blaw (school |)students|college of law|law school"),
    ("education", "Education, teaching", (), r"\bcanva\b|camtasia|figma|content exam|\bmtel\b|\bpraxis\b|teacher|teaching material|screen ?record|book ?creator", r"(teacher|(college|school|faculty) of) education|teaching students|student teachers|teacher licensure"),
    ("design", "Art, design", ("design-media",), r"3d print|maker ?space|rhino|sketchup|plotter|poster print|museum|art suppl|cinema 4d|procreate|blender", r"\b(art|design) students|\bart, design|school of (art|design)"),
    ("media", "Film, music, media", ("design-media",), r"\bmusic|sibelius|piano|practice room|podcast|recording|instrument loan|naxos|kanopy|cinema 4d|davinci|premiere|pro tools|ableton", r"music(al)? (student|major|event)|film students|media students"),
    ("humanities", "Languages, literature, history, journalism", ("writing-languages-humanities",), r"zotero|duolingo|mango languages|podcast", r"journalism|language students|humanities"),
    ("environment", "Geography, farming, environment", (), r"arcgis|\bcarto\b|\bgis\b|\bmaps?\b|drone|\bspss\b|\bjmp\b|greenhouse|garden plot", r"agricultur|geograph|forestry|environmental (science|studies)"),
]
_ALL = [(m[0], m[2], re.compile(m[3], re.I), re.compile(m[4], re.I)) for m in MAJORS]
# Things for the body and the stomach are for every student, also when a word such as "psychology" is in the name.
_EVERYONE = {"food", "transport", "health"}


def majors_of(offer, groups, school=""):
    """Short names of every major this offer is meant for; empty when it is for everyone."""
    who = offer["who"].replace(school, "") if school else offer["who"]
    found = []
    for slug, own, words, people in _ALL:
        if people.search(who) or offer["category"] not in _EVERYONE and (words.search(offer["name"]) or any(g in own for g in groups)):
            found.append(slug)
    return found

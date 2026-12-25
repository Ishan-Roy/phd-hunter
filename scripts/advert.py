"""What an advert says about the conditions that decide an application. Not a command: import it.

Regex heuristics over untrusted text, in English plus the wording Swedish,
German and Dutch portals use. They point at what to verify in /evaluate; they
are not verdicts.
"""
import re

import matching
import pages
import store
from dates import candidates, find_deadline

LANGS = ["Dutch", "German", "French", "Swedish", "Norwegian", "Danish", "Finnish", "Italian", "Spanish",
         "Portuguese", "Scandinavian", "Luxembourgish", "Czech", "Polish", "Estonian"]
PRE = r"fluen\w*|proficien\w*|command (?:of|in)|knowledge of|mastery of|speak\w*|spoken|written|native|\b[ABC][12]\b|communicat\w+ in|interviews? in|teach\w* in|skills in|competen\w+ in"
POST = r"(?:language )?(?:skills|proficiency|is required|is a must|is essential|is necessary|required|fluen\w*|\(?[ABC][12]\b|speaker|speaking)"
SOFT = r"\bplus\b|any other|other relevant|further languages?|additional languages?|advantage|asset|not required|not necessary|no .{0,15}(?:required|needed)|strength|preferr|willing|desirab|bonus|nice to have|optional|course|training|learn|merit|beneficial|welcome|helpful|encourag"

# The same question in the words of Swedish, Norwegian, Danish, German, Dutch, French and Italian adverts.
NATIVE = {
    "German": r"deutsch(?:kenntniss\w*|en? sprache)?|tyska?|duits", "Swedish": r"svenska|schwedisch\w*", "Norwegian": r"norska?|norwegisch\w*",
    "Danish": r"danska?|d[aä]nisch\w*", "Dutch": r"nederlands(?:e taal)?|niederl[aä]ndisch\w*", "French": r"fran[cç]ais|franska|franz[oö]sisch\w*|frans",
    "Italian": r"(?:lingua )?italian[ao]|italienisch\w*", "Finnish": r"suomen kiel\w*|finska|finnisch\w*",
    "Scandinavian": r"(?:skandinavisk\w*|nordisk\w*) spr[aåo]\w+",
}
KNOW = (r"kenntniss|beherrsch|flie(?:ß|ss)end|verhandlungssicher|muttersprach|sprachniveau|in wort|kunskaper i\b|behärsk|tal och skrift|uttrycka|flytande|färdighet\w* i\b|"
        r"arbetsspråk|kommunicera|kunnskap\w* i\b|ferdighet\w* i\b|behersk|flytende|kundskab\w* i\b|skriftlig|muntlig|mundtlig|läsa och förstå|beheers|kennis van|vloeiend|"
        r"taalvaardig|ma[iî]trise|courant|padronanza|conoscenza|\b[BC][12]\b|C-Niveau")
# A language, not an adjective: "kunskaper i svenska", but not "det svenska rättssystemet".
AS_NOUN = (r"(?=-|\s*(?:$|[.,;:()/–]|(?:och|eller|samt|som|är|i|på|under|krävs|båd[ea]|såväl|muntlig\w*|skriftlig\w*|und|oder|sowie|in|ist|sind|auf|mindestens|wird|"
           r"en|of|is|op|og|er|kreves|både|et|ou|est|au|e|o|è)\b|språk|sprache|taal))")
SOFT_NATIVE = (r"von vorteil|wünschenswert|erwünscht|idealerweise|bereitschaft|erlern|(?:nicht|kein\w*) (?:erforderlich|notwendig|voraussetzung)|kr[aä]vs? inte|kräver inte|kreves ikke|niet (?:vereist|nodig)|meriterande|fördel|inget krav|inte ett krav|tillägna|önskvärt|"
               r"lära sig|fordel|ønskelig|\bplus\b|pluss|villig|\bpr[eé]\b|voordeel|bereid|atout|souhait|appréci|preferenzial|grundläggande|grundkenntniss")
PAPERWORK = (r"ansök(?:an|ning)|översatt|översätt|sammanfattning|bilagor|intyg|skriven på|skrivet på|skrivas|uppsats(?:en)? |bewerbungsunterlagen|bewerbung (?:auf|in)|übersetz|"
             r"søknad|ansøgning|oversatt|sollicitatie|candidature")
START = r"job description|offer description|about the position|your role|the position|project description|what you will do|your tasks"
NUMBERS = {w: i for i, w in enumerate("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), 2)}

FIELDS = ("salary", "duration", "contacts", "degree_line", "start", "places", "credits")


def _line(m, limit):
    return re.sub(r"\s+", " ", m.group(0)).strip()[:limit] if m else ""


def doctoral_role(txt):
    """Does the advert itself say it leads to a doctorate? "yes", "no", or "" when it says neither.

    EURAXESS shows an employer's own mark ("Positions: PhD Positions") and the degree asked for.
    """
    marked = re.search(r"\bPositions?\s+((?:PhD|Master|Bachelor|Postdoc|Other|Research support)\w* Positions?)", txt, re.I)
    if marked and marked.group(1).lower().startswith("phd"):
        return "yes"
    start = re.search(r"offer description|job description", txt, re.I)
    body = txt[start.start():] if start else txt
    leads = re.search(r"\b(?:ph\.?d\.?|doctoral) (?:student|candidate|researcher|fellow|position|project|thesis|research|studies|scholarship|dissertation|training|program)|"
                      r"(?:pursu\w+|obtain\w*|complet\w+|leading to|work\w* (?:on|towards)|writing|opportunity (?:for|to)) (?:an? |the |your |their )?(?:own )?(?:ph\.?d|doctora)|"
                      r"doktorand|promotion(?:sstelle|svorhaben)?\b(?= (?:zu|ist|wird|m[oö]glich|angestrebt|besteht))|zur promotion|doctorat|dottorat|doctoraat|stipendiat", body, re.I)
    holds = re.search(r"Education Level\s+PhD|(?:must|should|have to) (?:hold|have) (?:an? )?(?:completed |relevant )?(?:ph\.?d|doctora)|completed (?:ph\.?d|doctora)|(?:ph\.?d|doctoral degree) (?:in [^.]{3,60} )?(?:is )?required|"
                      r"post-?doc(?:toral)? (?:position|researcher|fellow)", txt, re.I)
    if holds and not (leads and re.search(r"\b(?:ph\.?d\.?|doctoral) (?:student|candidate|position|studentship)", body, re.I)):
        return "no"
    return "yes" if leads else ("no" if marked or re.search(r"First Stage Researcher", txt) else "")


MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|spring|summer|autumn|fall|winter)"
START_CUE = re.compile(
    r"(?:start(?:ing)? date|(?:preferred|expected|earliest|planned) start\w*|start of (?:the )?(?:employment|position|contract|project)|(?:vacancy|position|contract|employment) start(?:s|ing)|"
    r"starting (?:from|on|as of|in)|to start|commenc\w+|tilltr[aä]de|startdatum|stellenantritt|eintrittstermin|beginn(?:datum)?|ab dem|zum n[aä]chstm[oö]glichen)[^\n]{0,70}", re.I)


def _start(txt):
    """The first mention of a start that comes with a date, a month or "as soon as possible"."""
    for cue in START_CUE.finditer(txt):
        near = cue.group(0)
        if re.search(r"as soon as possible|n[aä]chstm[oö]glich|zo spoedig mogelijk|sn[ao]rast|omg[aå]ende|enligt [oö]verenskommelse|by agreement|asap|immediately", near, re.I):
            return "as soon as possible"
        when = candidates(near)
        if when:
            _, date, other = when[0]
            return (other if other and other.day == 1 else date).isoformat()  # 03/01 or 01/03: contracts begin on the first
        month = re.search(rf"\b(?:early |mid-?|late )?{MONTH}(?:(?: or |[ /–-]+){MONTH})?\s+20\d\d\b", near, re.I)
        if month:
            return month.group(0)
    return ""


CLOSED = re.compile(
    r"no longer (?:available|accepting|open)|position (?:has been|is) filled|vacancy (?:is|has been|has) (?:closed|expired|filled)|"
    r"this (?:job|vacancy|position|advert\w*) (?:has expired|is closed|has closed|is no longer)|applications? (?:are|is) (?:now )?closed|"
    r"deadline (?:has|is) (?:now )?(?:passed|expired|over)|job not found|page not found|404 not found|ad has expired|offer (?:has )?expired|"
    r"stelle ist (?:nicht mehr|bereits)|nicht mehr verfügbar|bewerbungsfrist (?:ist )?abgelaufen|vacature is (?:gesloten|verlopen)|"
    r"annonsen (?:är|er) (?:inte|ikke) längre|(?:sista ansökningsdag|ansökningstiden) har (?:passerat|gått ut)", re.I)
NOT_YET = re.compile(r"\b(?:until|till|unless|once|after|when|if|as soon as|before|should|nachdem|wenn|sobald|bis|efter|när|når|zodra|nadat|totdat)\b[^.!?\n]*$", re.I)


def closed(txt):
    """The advert's own words that it is closed, or "". "Open until the position is filled" is not."""
    head = txt[:6000]
    return next((m.group(0) for m in CLOSED.finditer(head) if not NOT_YET.search(head[max(0, m.start() - 90):m.start()])), "")


def _places(txt):
    m = re.search(r"\b(\d{1,2}|" + "|".join(NUMBERS) + r")\s+(?:\(\d+\)\s+)?(?:new |open |fully[- ]funded |funded |full-time |salaried |talented |early[- ]stage |structured |MSCA )*"
                  r"(?:ph\.?d\.?|doctoral)[- ](?:positions?|students?|candidates?|fellow(?:ship)?s?|researchers?|scholarships?|studentships?|projects?)\b(?! (?:have|at the department|currently))", txt[:4000], re.I)
    n = m and (int(m.group(1)) if m.group(1).isdigit() else NUMBERS[m.group(1).lower()])
    return n if n and 2 <= n <= 60 else None


def native_languages(txt):
    """{language: "required" or "plus"} from an advert that is not in English."""
    found = {}
    for sent in re.split(r"(?<=[.!?;])\s+|\n|\s[-•*]\s", txt):
        if not re.search(KNOW, sent, re.I) or re.search(PAPERWORK, sent, re.I):
            continue
        sent = re.sub(r"svenska \(alternativt danska eller norska\)", "skandinaviskt språk", sent, flags=re.I)  # a fixed phrase in Swedish adverts
        for lang, names in NATIVE.items():
            m = re.search(rf"\b(?:{names})\b{AS_NOUN}", sent, re.I)
            if not m or not re.search(KNOW, sent[max(0, m.start() - 90):m.end() + 45], re.I):
                continue
            beside = sent[max(0, m.start() - 22):m.end() + 22]
            if re.search(r"eng[le]\w+ (?:\w+/)?(?:eller|oder|of|ou|o)\b|\b(?:eller|oder|of|ou|o) (?:(?:på|i|in|auf|het|en) )?(?:engl|engels|anglais|ingles)", beside, re.I):
                continue  # English alone is enough
            if re.search(r"(?:eller|/) ?(?:i |på )?(?:något |ett |et )?(?:annat |annet |andet )?(?:skandinavisk|nordisk)", sent[m.end():m.end() + 60], re.I):
                lang = "Scandinavian"  # any of them will do
            verdict = "plus" if re.search(SOFT_NATIVE, sent[max(0, m.start() - 100):m.end() + 85], re.I) else "required"
            if found.get(lang) != "required":
                found[lang] = verdict
    return found


def digest(txt, limit=3000):
    """The advert without the menus above it: from its first heading or its first real paragraph."""
    heading, paragraph = re.search(START, txt, re.I), re.search(r"^.{110,}$", txt, re.M)
    first = min((m.start() for m in (heading, paragraph) if m), default=0)
    return re.sub(r"\s+", " ", txt[first:]).strip()[:limit]


def analyse(txt, hidden=""):
    """(signals, info) for the text of one advert. `hidden` is text the page kept out of sight."""
    signals, info = [], {}
    sentences = re.split(r"(?<=[.!?;])\s+|\n", txt)
    for lang in LANGS:
        verdicts = set()
        near = rf"(?:{PRE})[^.;:]{{0,45}}\b{lang}\b|\b{lang}\b(?: and \w+| or \w+|,[ \w]+)?\s{{0,2}}{POST}"
        for sent in sentences:
            if not re.search(near, sent, flags=re.I):
                continue
            if re.search(r"translat|ordinance|certified|\bAct\b|transcript|documents? (?:must|in)|applications? (?:may|can|must|should|shall) be (?:written|submitted)", sent, flags=re.I):
                continue
            if re.search(rf"\bEnglish(?: and/or|,? or) {lang}\b|\b{lang}(?: and/or|,? or) English\b", sent, flags=re.I):
                continue  # English alone is enough
            verdicts.add("plus" if re.search(SOFT, sent, flags=re.I) else "required")
        if "required" in verdicts:
            signals.append(f"lang-required:{lang}")
        elif "plus" in verdicts:
            signals.append(f"lang-plus:{lang}")
    for lang, verdict in native_languages(txt).items():
        if not any(s.endswith(":" + lang) for s in signals):
            signals.append(f"lang-{verdict}:{lang}")
    low = txt.lower()
    if re.search(r"research proposal|project proposal|project outline|research statement|research plan|project description \(|research idea|forskningsplan|projektskizze|forschungskonzept|onderzoeksvoorstel", low):
        signals.append("needs-proposal")
    if re.search(r"\bielts\b|\btoefl\b|cambridge (?:c1|c2|certificate)", low):
        signals.append("needs-english-test")
    if re.search(r"\bgmat\b|\bgre\b", low):
        signals.append("gmat-gre")
    if re.search(r"publication record|track record of publi|list of publications|proven publication", low):
        signals.append("wants-publications")
    if re.search(r"self[- ]funded|self[- ]financ|tuition fees? (?:of|are|is|must|will)|applicants? (?:must|should) (?:secure|have) (?:their own )?funding", low):
        signals.append("maybe-self-funded")
    if re.search(r"msca|marie sk[łl]odowska|doctoral network", low):
        signals.append("msca")
    if pages.addressed_to_ai(txt) or pages.addressed_to_ai(hidden):  # the page talks to an AI reader, not to an applicant
        signals.append("suspicious-text")

    info["salary"] = _line(re.search(r"[^.\n]{0,90}(?:€\s?\d[\d.,]{2,}|\bEUR\s?\d[\d.,]{2,}|\b(?:NOK|SEK|DKK|CHF)\s?\d[\d ., ]{2,}|£\s?\d[\d,]{3,}|TV-?L\s?E?\s?13|E\s?13 TV-?L|scale P\b)[^.\n]{0,90}", txt), 200)
    if info["salary"].count("(") > info["salary"].count(")"):  # cut off inside a remark
        info["salary"] = info["salary"][:info["salary"].rindex("(")].strip()
    info["duration"] = _line(re.search(r"\b(?:(\d)|three|four|five)[- ]years?\b[^.\n]{0,40}|\b(36|48|60) (?:months|Monate|månader|måneder|maanden)\b", txt, flags=re.I), 70)
    emails = []
    for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", txt):
        e = e.rstrip(".")
        if e not in emails and not re.search(r"^(hr|info|jobs|recruit|privacy|support|noreply|dpo|personal)", e, flags=re.I):
            emails.append(e)
    info["contacts"] = emails[:3]
    degree = next((s for s in sentences if re.search(r"\b(master|msc|m\.sc|second[- ]cycle)", s, flags=re.I)
                   and re.search(r"degree|hold|completed|diploma|in \w+", s, flags=re.I) and not re.search(r"supervis|teaching|tutor", s, flags=re.I) and 30 < len(s) < 400), "")  # a duty is no requirement
    info["degree_line"] = re.sub(r"\s+", " ", degree).strip(" •·*-–")[:300]
    info["credits"] = _line(re.search(r"(?:at least |minimum (?:of )?|minst )?\b\d{2,3}\s*(?:higher education credits?|credits?|ects|hp\b|högskolepoäng|cp\b)[^.\n]{0,90}", txt, flags=re.I), 150)
    info["start"], info["places"] = _start(txt), _places(txt)
    info["deadline"], info["deadline_unclear"] = find_deadline(txt)
    info["doctoral"] = doctoral_role(txt)
    info["ad_digest"] = digest(txt)
    return signals, {k: v for k, v in info.items() if v}


def record(p, txt, hidden="", data=None, when=""):
    """Write what the advert says into its posting. A deadline from the board wins over the page's
    structured data, and that wins over one read in the text."""
    today, data = store.today().isoformat(), data or {}
    signals, info = analyse(txt, hidden)
    p["signals"], p["enriched"] = signals, when or today
    p.pop("deadline_note", None)
    p.pop("closed", None)
    if closed(txt):
        p["closed"] = closed(txt)
    for k in FIELDS:
        if info.get(k):
            p[k] = info[k]
        else:
            p.pop(k, None)
    if info.get("ad_digest"):
        p["ad_digest"] = info["ad_digest"]
    if not p.get("deadline") or p.get("deadline_from"):  # the board gave none
        stated, unclear = info.get("deadline", ""), info.get("deadline_unclear", False)
        p.pop("deadline_unclear", None)
        if data.get("deadline"):
            p["deadline"], p["deadline_from"] = data["deadline"], "page"
        elif stated >= today or (stated and p.get("closed")):
            p["deadline"], p["deadline_from"] = stated, "advert"
            if unclear:
                p["deadline_unclear"] = True
        elif stated:  # still listed, with a past date: often a typo or last year's text, so it is not called closed
            p["deadline_note"] = f"the advert says {stated}, which has passed, but it is still listed: check"
    if not p.get("posted") and data.get("posted"):
        p["posted"] = data["posted"]
    if info.get("doctoral") and p.get("doctoral") != "yes" and not matching.is_doctoral(p["title"]):
        p["doctoral"] = info["doctoral"]
    return p

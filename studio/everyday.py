"""How people really talk: Telugu, Hindi and Tamil with the English words everyone uses.

Nobody says "kurchi" or "karyalayam" to a friend, they say chair and office. English words are written in
English letters and everything else in its own script. That is what modern Indian voices read best."""
import re

SCRIPT = {"te": "\u0c00-\u0c7f", "hi": "\u0900-\u097f", "ta": "\u0b80-\u0bff"}
MIXES = {"everyday": "Everyday mix", "english": "More English words", "pure": "Pure language"}

SOUNDS_LIKE = {
    "te": """Good (everyday Telugu, the tone counts, your topic is different):
"నేను chair మీద కూర్చుంటా."  "పొద్దున్నే ఆ coffee smell గుర్తుందా?"  "Packet coffee లో అది రాదు."  "మేము daily morning fresh గా roast చేస్తాం."  "ఒక్క call చేయండి, ఇంటికే delivery."
How the mix works: English noun + Telugu ending as its own word (chair మీద, office కి, phone లో), English verb + చేయ (order చేయండి, try చేయండి, book చేసుకోండి), English quality + గా (fresh గా, easy గా).
Stays Telugu: feelings, family, food, home, weather, small words and most verbs (అమ్మ, ఇల్లు, అన్నం, నీళ్లు, కానీ, అందుకే, చూడండి, వస్తుంది).
Weak, nobody talks like this: "మా ఉత్పత్తులు అత్యుత్తమ నాణ్యతతో తయారు చేయబడతాయి."  "నేను కుర్చీ మీద కూర్చుంటాను."  "ఈరోజే సంప్రదించండి." """,
    "hi": """Good (everyday Hindi, the tone counts, your topic is different):
"सुबह की वो coffee की smell याद है?"  "Packet वाली coffee में वो बात नहीं।"  "हम daily fresh roast करते हैं।"  "Office से थककर आए, और AC भी बंद?"  "बस एक call कीजिए, delivery घर तक।"
How the mix works: English noun + में, पर, का, को (phone पर, office में), English verb + करना (order कीजिए, try करके देखिए, book कर लीजिए).
Stays Hindi: feelings, family, food, home, small words and most verbs (माँ, घर, खाना, पानी, लेकिन, इसलिए, देखिए, आता है).
Weak, nobody talks like this: "हमारे उत्पाद सर्वोत्तम गुणवत्ता से निर्मित किए जाते हैं।"  "आज ही संपर्क करें।" """,
    "ta": """Good (everyday Tamil, the tone counts, your topic is different):
"நான் chair-ல உக்காருவேன்."  "காலையில அந்த coffee smell ஞாபகம் இருக்கா?"  "Packet coffee-ல அது வராது."  "நாங்க daily fresh-ஆ roast பண்றோம்."  "ஒரு call பண்ணுங்க, வீட்டுக்கே delivery."
How the mix works: the Tamil ending is joined with a hyphen (chair-ல, office-க்கு, fresh-ஆ), English verb + பண்ணு (order பண்ணுங்க, try பண்ணி பாருங்க). Spoken forms, not written ones: இருக்கு, பண்றோம், வாங்க, அதனால.
Stays Tamil: feelings, family, food, home, small words and most verbs (அம்மா, வீடு, சாப்பாடு, தண்ணி, ஆனா, பாருங்க).
Weak, nobody talks like this: "எங்கள் தயாரிப்புகள் மிக உயர்ந்த தரத்தில் தயாரிக்கப்படுகின்றன."  "இன்றே தொடர்பு கொள்ளுங்கள்." """,
    "en": """Good (spoken Indian English, warm and simple):
"You know that smell, right? Early morning coffee."  "Packet coffee just doesn't have it."  "We roast it fresh, daily."  "One call, and it comes home."
Weak: "Our products are crafted with the utmost quality to elevate your mornings." """,
}

# Words from books, news and forms, with what people say instead. Found by the beginning of the word.
BOOKISH = {
    "te": {"కుర్చీ": "chair", "కార్యాలయ": "office", "వైద్యు": "doctor", "ఆసుపత్రి": "hospital", "పాఠశాల": "school", "విద్యార్థ": "student", "ఉపాధ్యాయ": "teacher", "నాణ్యత": "quality", "వినియోగదారు": "customer",
           "ఉత్పత్త": "product", "సంప్రదించ": "call చేయండి or message చేయండి", "చరవాణి": "phone", "దూరవాణి": "phone", "వంటగది": "kitchen", "స్నానపు": "bathroom", "ఉచిత": "free", "తగ్గింపు": "discount or offer", "అత్యుత్తమ": "a concrete detail",
           "ప్రారంభ": "start", "సమాచార": "details", "నియామక": "appointment", "వాహన": "car, bike or vehicle", "విద్యుత్": "current", "యంత్ర": "machine", "బహుమతి": "gift", "చికిత్స": "treatment", "శస్త్రచికిత్స": "operation", "రుసుము": "fees",
           "చిరునామా": "address", "సమయం": "time", "ఫలితాల": "results", "సేవల": "service", "ఎంపిక": "select or choice", "అభివృద్ధి": "a simpler word"},
    "hi": {"कार्यालय": "office", "चिकित्स": "doctor or treatment", "विद्यालय": "school", "विद्यार्थी": "student", "गुणवत्ता": "quality", "ग्राहक": "customer", "उत्पाद": "product", "निःशुल्क": "free", "नि:शुल्क": "free", "संपर्क": "call or message",
           "सम्पर्क": "call or message", "दूरभाष": "phone", "रसोईघर": "kitchen", "स्नानघर": "bathroom", "उपचार": "treatment", "सर्वोत्तम": "a concrete detail", "प्रारंभ": "start", "वाहन": "गाड़ी", "यंत्र": "machine", "विवाह": "शादी", "उपहार": "gift",
           "मूल्य": "price", "निर्मित": "बना", "परिणाम": "result", "सुविधा": "facility", "उपलब्ध": "मिलता है", "अत्यंत": "बहुत", "शीघ्र": "जल्दी"},
    "ta": {"நாற்காலி": "chair", "அலுவலக": "office", "மருத்துவர்": "doctor", "மருத்துவமனை": "hospital", "மாணவ": "student", "ஆசிரியர": "teacher", "தரமான": "quality", "வாடிக்கையாளர": "customer", "தயாரிப்பு": "product", "தொடர்பு": "call or message",
           "தொலைபேசி": "phone", "கைபேசி": "phone", "சமையலறை": "kitchen", "குளியலறை": "bathroom", "இலவச": "free", "தள்ளுபடி": "discount or offer", "சிகிச்சை": "treatment", "முகவரி": "address", "இயந்திர": "machine", "வாகன": "வண்டி", "பரிசு": "gift",
           "திருமண": "கல்யாணம்", "எங்கள்": "எங்க", "இருக்கிறது": "இருக்கு", "செய்கிறோம்": "பண்றோம்", "கொள்ளுங்கள்": "கோங்க", "ஆனால்": "ஆனா", "இன்றே": "இன்னைக்கே"},
}


def rules(language, mix):
    if language == "en":
        return "HOW THE LINES SHOULD SOUND\n" + SOUNDS_LIKE["en"]
    if mix == "pure":
        return "HOW THE LINES SHOULD SOUND\nThe person wants the pure language: no English words except names. It must still be spoken and simple, the way grandparents talk at home, never literary. Everything in the native script."
    more = " Use English for every noun and action a young city person would say in English." if mix == "english" else ""
    return (f"HOW THE LINES SHOULD SOUND\nWrite how people talk today, not how they write: the language mixed with the English words everybody uses.{more} "
            "Write English words in English letters (chair, order, quality) and all other words in the native script. Never write the native words in English letters in \"say\".\n" + SOUNDS_LIKE[language])


def bookish(text, language, mix="everyday"):
    """[(word in the text, what people say)] for words that sound like a textbook."""
    if mix == "pure" or language not in BOOKISH:
        return []
    found = []
    for word in re.findall(rf"[{SCRIPT[language]}:]+", text):
        for start, better in BOOKISH[language].items():
            if word.startswith(start):
                found.append((word, better))
                break
    return found


def wrong_script(text, language, mix="everyday"):
    """True when a line is not in the language at all, or its native words are typed in English letters."""
    if language not in SCRIPT:
        return False
    native = len(re.findall(rf"[{SCRIPT[language]}]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return native < (0.6 if mix == "pure" else 0.25) * max(native + latin, 1)


EDITOR = """You are a dialogue writer for films and reels. Your mother tongue is {language}, and you have a perfect ear for how people talk in shops, at home and on the phone today. You get the lines of a short video.
Say every line aloud in your head. Where it sounds written, translated, stiff, too long or like an advertisement, rewrite it so that a real person would say exactly that to a friend. Lines that already sound real stay as they are, letter by letter.
Check the lines as one speech: each must follow from the one before, the rhythm must change, and the first line must make a stranger stop. Take out every word that adds nothing.
Keep the number of lines, their order, the course of the story and all facts. Add no claims about the real world, no promises and no exclamation marks.

{rules}

Answer with one JSON object:
{{"leaves": [{{"n": 4, "why": "a few words"}}], "retell": "the story in one plain sentence", "lines": [{{"n": 1, "say": "the line", "roman": "{roman}", "strong": "the one word of the line that carries the meaning, copied exactly from say"}}], "title": "the headline on the first picture, 2 to 6 words, spoken style", "end": "the spoken invitation, empty if there is none"}}"""


def editor(language, name, mix):
    roman = "" if language == "en" else "the same line word for word in English letters, as people type it on WhatsApp, for example: Nenu chair meeda kurchunta"
    return EDITOR.format(language=name, rules=rules(language, mix), roman=roman)


# -------------------------------------------------- the same words in English letters

_VOWELS = dict(zip("అఆఇఈఉఊఋఎఏఐఒఓఔ", "a aa i ee u oo ru e e ai o o au".split()))
_SIGNS = dict(zip("ాిీుూృెేైొోౌ", "aa i ee u oo ru e e ai o o au".split()))
_LETTERS = dict(zip("కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ", "k kh g gh n ch ch j jh n t th d dh n th th d dh n p f b bh m y r r l l v s sh s h".split()))
_HINDI_VOWELS = dict(zip("अआइईउऊऋएऐओऔऑ", "a aa i ee u oo ri e ai o au o".split()))
_HINDI_SIGNS = dict(zip("ािीुूृेैोौॉ", "aa i ee u oo ri e ai o au o".split()))
_HINDI_LETTERS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह", "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split()))
_TAMIL_VOWELS = dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ", "a aa i ee u oo e e ai o o au".split()))
_TAMIL_SIGNS = dict(zip("ாிீுூெேைொோௌ", "aa i ee u oo e e ai o o au".split()))
_TAMIL_LETTERS = dict(zip("கஙசஞடணதநபமயரலவழளறனஜஷஸஹ", "k n s n t n th n p m y r l v zh l r n j sh s h".split()))
_TABLES = {"te": (_VOWELS, _SIGNS, _LETTERS, "్", "ంఁః"), "hi": (_HINDI_VOWELS, _HINDI_SIGNS, _HINDI_LETTERS, "्", "ंँः"), "ta": (_TAMIL_VOWELS, _TAMIL_SIGNS, _TAMIL_LETTERS, "்", "ஂ")}
_NUKTA = {"ड": "d", "ढ": "dh", "ज": "z", "फ": "f", "क": "q", "ख": "kh", "ग": "gh"}


def roman(text, language):
    """A plain, readable spelling in English letters, for captions. The director usually writes a better one."""
    if language not in _TABLES:
        return text
    return " ".join(_roman_word(word, language) for word in text.split())


def _roman_word(word, language):
    vowels, signs, letters, silent, nasal = _TABLES[language]
    out, i = [], 0  # [consonant or "", vowel or "", is the vowel only implied]
    while i < len(word):
        ch = word[i]
        after = word[i + 1] if i + 1 < len(word) else ""
        if ch in letters:
            sound = letters[ch]
            if after == "़":
                sound = _NUKTA.get(ch, sound)
                i += 1
                after = word[i + 1] if i + 1 < len(word) else ""
            if language == "ta":
                before = out[-1] if out else None
                double = after == silent and word[i + 2:i + 3] == ch or before and before[2] == "silent" and before[3] == ch
                if not double and before and ch in "கடதப":  # soft inside a word, hard at its start or doubled
                    sound = {"க": "g", "ட": "d", "த": "dh", "ப": "b"}[ch]
            if after == silent:
                out.append([sound, "", "silent", ch])
                i += 1
            elif after in signs and after:
                out.append([sound, signs[after], "", ch])
                i += 1
            else:
                out.append([sound, "a", "implied", ch])
        elif ch in vowels:
            out.append(["", vowels[ch], "", ch])
        elif ch in nasal:
            following = next((c for c in word[i + 1:] if c in letters), "")
            out.append(["m" if language == "te" and (not following or letters[following][0] in "pbm") or letters.get(following, "x")[0] in "pbm" else "h" if ch in "ఃः" else "n", "", "silent", ch])
        elif ch == "ड़":
            out.append(["d", "a", "implied", ch])
        else:
            out.append([ch, "", "other", ch])
        i += 1
    if language == "hi":  # the unwritten "a" is not spoken at the end, nor between two spoken syllables
        sounded = [n for n, part in enumerate(out) if part[2] != "other"]
        if len(sounded) > 1 and out[sounded[-1]][2] == "implied":
            out[sounded[-1]][1] = ""
        for a, b, c in reversed(list(zip(sounded, sounded[1:], sounded[2:]))):
            if out[b][2] == "implied" and out[b][1] and out[a][1] and out[c][1]:
                out[b][1] = ""
        if sum(bool(part[1]) for part in out) > 1:  # "hamare", "nahin", but "yaad"
            for part in out:
                part[1] = {"aa": "a", "ee": "i"}.get(part[1], part[1])
        out = [[p[0], "i" if p[1] == "ee" else p[1], *p[2:]] for p in out]
    result = "".join(part[0] + part[1] for part in out)
    result = re.sub(r"(?<=\w)aa(?=\W*$)", "a", result)
    return re.sub(r"(th|ch|sh)\1", lambda m: m[1][0] + m[1], result)

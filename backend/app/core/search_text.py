"""
Qidiruv uchun matnni normallashtirish va ovozli so'rovdan miqdorni ajratish.

Muammo shundaki, bitta tovar uch xil yozilishi mumkin: tovar nomi
lotincha («Ruchka»), kassir ruscha aytadi (STT «ручка» qaytaradi), yoki
o'zbekcha, lekin imlo bilan («ro'chka», «qalam»). Shuning uchun tovar
matni ham, so'rov ham BITTA ko'rinishga keltiriladi:

  * kirill → lotin (o'zbek lotin alifbosiga yaqin);
  * tutuq belgilari olib tashlanadi: «o'», «oʻ», «o’» → «o»;
  * talaffuzda chalkashadigan harflar birlashtiriladi: q→k, x→h,
    c→k (ch dan tashqari) — STT ruscha «к» yozganda ham, o'zbekcha «q»
    yozganda ham bir xil kalit chiqadi;
  * son so'zlari raqamga, o'lchov birliklari qisqa shaklga keltiriladi:
    «bir yarim litrli» → «1.5l», «Coca-Cola 1.5L» → «koka kola 1.5l».

Natija faqat ASCII: pg_trgm uni baza lokalidan qat'i nazar bir xil
so'zlarga bo'ladi.

Modul sof funksiyalardan iborat — modellar ham (`before_insert`
hodisasi), migratsiya ham, qidiruv servisi ham shu yerdan foydalanadi.
"""

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

# --- Transliteratsiya ---------------------------------------------------------
_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "",
    "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    # O'zbek kirill alifbosining qo'shimcha harflari.
    "ў": "o", "қ": "k", "ғ": "g", "ҳ": "h",
}

# Tutuq belgisining barcha uchraydigan shakllari: klaviaturadagi «'»,
# rasmiy «ʻ», Word avtomatik qo'yadigan «’» va boshqalar.
_APOSTROPHES = re.compile(r"['`´ʹʻʼʽ‘’‛]")

# --- Son so'zlari -------------------------------------------------------------
# Kalitlar NORMALLASHTIRILGAN ko'rinishda: «to'qqiz» → «tokkiz», «qirq» → «kirk».
_NUMBER_WORDS: dict[str, int] = {
    # o'zbekcha
    "bir": 1, "ikki": 2, "uch": 3, "tort": 4, "besh": 5, "olti": 6,
    "yetti": 7, "sakkiz": 8, "tokkiz": 9, "on": 10, "yigirma": 20,
    "ottiz": 30, "kirk": 40, "ellik": 50, "oltmish": 60, "yetmish": 70,
    "sakson": 80, "tokson": 90, "yuz": 100,
    # ruscha
    "odin": 1, "odna": 1, "odnu": 1, "odno": 1, "dva": 2, "dve": 2,
    "tri": 3, "chetire": 4, "pyat": 5, "shest": 6, "sem": 7, "vosem": 8,
    "devyat": 9, "desyat": 10, "odinnadtsat": 11, "dvenadtsat": 12,
    "trinadtsat": 13, "chetirnadtsat": 14, "pyatnadtsat": 15,
    "shestnadtsat": 16, "semnadtsat": 17, "vosemnadtsat": 18,
    "devyatnadtsat": 19, "dvadtsat": 20, "tridtsat": 30, "sorok": 40,
    "pyatdesyat": 50, "sto": 100,
}
_HALF = Decimal("0.5")

# --- O'lchov birliklari -------------------------------------------------------
# Hisob so'zlari: sondan keyin kelsa, son — MIQDOR («uchta», «ikki kilo»).
_COUNTER_WORDS = {
    "ta", "dona", "sht", "shtuk", "shtuka", "shtuki", "pachka", "pachki",
    "pachek", "kuti", "kg", "kilo", "kilogram", "kilogramm", "kilogramma",
    "l", "litr", "litra", "litrov",
}
# Sifat shakllari: sondan keyin kelsa, son — tovar XUSUSIYATI
# («bir yarim litrli kola» — bitta 1.5 litrli kola, 1.5 ta kola emas).
_SPEC_WORDS = {
    "litrli", "litrlik", "litrovaya", "litrovuyu", "litroviy", "litrovoy",
    "litrovka", "grammli", "gramli", "grammlik", "gramlik", "grammovaya",
    "kilolik", "kilogrammli", "kilogrammovaya", "kilogrammoviy",
}
_UNIT_CANON = {
    **{w: "l" for w in ("l", "litr", "litra", "litrov", "litrli", "litrlik",
                        "litrovaya", "litrovuyu", "litroviy", "litrovoy", "litrovka")},
    **{w: "ml" for w in ("ml", "millilitr", "millilitra", "millilitrov")},
    **{w: "g" for w in ("g", "gr", "gram", "gramm", "gramma", "grammov",
                        "grammli", "gramli", "grammlik", "gramlik", "grammovaya")},
    **{w: "kg" for w in ("kg", "kilo", "kilogram", "kilogramm", "kilogramma",
                         "kilolik", "kilogrammli", "kilogrammovaya", "kilogrammoviy")},
}

# Birlik ILDIZLARI — STT bir so'zni turlicha yozadi va qo'shimcha qo'shadi:
# «litr», «liter», «litrlik», «literlikda», «kilogramm», «kilogramdan» ...
# Ildizning o'zi (yoki `_COUNTER_WORDS` dagi shakli) — hisob so'zi, qo'shimchali
# shakli — tovar xususiyati.
_UNIT_ROOTS = (
    (re.compile(r"^millilit"), "ml"),
    (re.compile(r"^lit(e)?r"), "l"),
    (re.compile(r"^kilo"), "kg"),
    (re.compile(r"^gramm?"), "g"),
)

# Bundan katta son — miqdor emas: shovqin, shtrix-kod yoki STT xatosi.
# Real misol: «guruch lazer ikki kilogram, 30224» — oxiridagi «30224»
# savatga 30 224 kg guruch bo'lib tushgan edi.
MAX_QUANTITY = Decimal("1000")

# Ovozli so'rovdagi «to'ldiruvchi» so'zlar — tovarni tavsiflamaydi.
# Faqat SO'ROVdan olib tashlanadi, tovar matnidan emas. Miqdor
# ajratilishidan OLDIN: «menga ikkita non bering» da son boshiga chiqsin.
_FILLER_WORDS = {
    # o'zbekcha
    "menga", "bering", "beringchi", "ber", "kerak", "iltimos", "yana", "ham",
    "va", "kosh", "koshing", "koshish",
    # ruscha
    "mne", "dayte", "day", "pojaluysta", "nujno", "nujen", "nujna", "eshe",
    "eshyo", "i", "dobav", "dobavte",
}
# Miqdordan keyin ortib qolgan hisob so'zlari («ruchka ta» emas, «ruchka»).
_LEFTOVER_COUNTERS = {"ta", "dona", "sht", "shtuk", "shtuka", "shtuki"}

# Ro'yxatni aytishda tovarlarni ajratuvchi so'zlar (normallashtirilgan).
# «ikkita ruchka VA uchta daftar», «хлеб И молоко».
_CONJUNCTIONS = {
    # o'zbekcha
    "va", "hamda", "keyin", "yana", "ham", "bilan", "undan",
    # ruscha
    "i", "eshe", "eshyo", "potom", "plyus", "takje", "a",
}
_SEPARATOR = ","
# Bir so'rovdagi eng ko'p tovar — tasodifan aytilgan uzun matn serverni
# o'nlab so'rov bilan band qilmasin.
MAX_ITEMS = 15


def normalize(text: Optional[str]) -> str:
    """Matnni qidiruv kalitiga aylantiradi (son va birliklarsiz, faqat harflar)."""
    return " ".join(_tokenize(text))


def build_search_text(*parts: Optional[str]) -> str:
    """Tovar uchun qidiruv matni: nom + tasnif, normallashtirilgan."""
    return " ".join(_canonical(_tokenize(" ".join(p for p in parts if p))))


def prepare_query(transcript: str) -> tuple[Optional[Decimal], str]:
    """
    Ovozli (yoki yozma) so'rovni miqdor va qidiruv matniga ajratadi.

    «uchta qizil chiqilloq ruchka» → (3, «kizil chikillok ruchka»)
    «ручка две штуки»              → (2, «ruchka»)
    «bir yarim litrli kola»        → (None, «1.5l kola»)

    Miqdor aytilmagan bo'lsa — None: kassa uni 1 deb oladi.
    """
    tokens = [t for t in _tokenize(transcript) if t not in _FILLER_WORDS]
    quantity, tokens = _extract_quantity(tokens)
    tokens = [
        t for t in _canonical(tokens)
        if t not in _LEFTOVER_COUNTERS
        # Juda katta yolg'iz son — STT shovqini («guruch 30224»), tovar
        # nomining qismi emas; u faqat moslik bahosini tushiradi.
        and not (re.fullmatch(r"\d+", t) and Decimal(t) > MAX_QUANTITY)
    ]
    # Faqat son («ikkita») — tovar aytilmagan; «2» ni «Tvorog 250g» ga
    # o'xshatish ma'nosiz.
    if not any(ch.isalpha() for t in tokens for ch in t):
        return quantity, ""
    return quantity, " ".join(tokens)


@dataclass
class Phrase:
    """Ro'yxatdagi bitta tovar iborasi."""

    text: str
    # True — oldingi iboradan faqat PAUZA (vergul) bilan ajralgan va son
    # bilan boshlanmaydi: bu bitta tovar nomining o'rtasidagi pauza bo'lishi
    # mumkin («ikkita qizil … chiqilloq ruchka»). Qo'shish yoki ajratish —
    # qidiruv natijasiga qarab (`services.search.batch_search`).
    joinable: bool = False


def split_items(transcript: str) -> list[str]:
    """`split_phrases` — faqat matnlar."""
    return [p.text for p in split_phrases(transcript)]


def split_phrases(transcript: str) -> list[Phrase]:
    """
    Bir nafasda aytilgan ro'yxatni alohida tovar iboralariga bo'ladi.

    «ikkita qizil chiqilloq ruchka, uchta katak daftar va bitta oq
    o'chirg'ich» → [«ikkita qizil chiqilloq ruchka», «uchta katak daftar»,
    «bitta oq o'chirg'ich»]

    Chegaralar:
      * bog'lovchi: «va», «hamda», «keyin», «yana», «и», «потом» ... —
        QATTIQ chegara;
      * yangi son: tovar so'zlaridan keyin son kelsa va undan keyin yana
        so'z bo'lsa — yangi tovar («ruchka uchta daftar»), QATTIQ. Sondan
        keyin hech narsa yo'q yoki chegara kelsa — u oldingi tovarning
        miqdori («ruchka uchta, daftar»);
      * vergul (brauzer pauzani shunday yozadi) — YUMSHOQ: pauza tovar
        nomining o'rtasida ham bo'ladi. Faqat sondan iborat bo'lak
        («ikkita, … qizil ruchka») keyingisiga qo'shiladi; so'zlar
        orasidagi pauza `joinable=True` bilan belgilanadi.

    Iboralar ASL so'zlarda qaytariladi (normallashtirilmagan): kassir
    aniqlashtirish oynasida o'zi aytgan so'zlarni ko'rishi kerak.
    """
    text = re.sub(r"[,;\n]+", f" {_SEPARATOR} ", transcript or "")
    words = text.split()

    # Har bir normallashgan token qaysi asl so'zdan chiqqanini eslaymiz.
    tokens: list[str] = []
    owner: list[int] = []
    for index, word in enumerate(words):
        for token in [_SEPARATOR] if word == _SEPARATOR else _tokenize(word):
            tokens.append(token)
            owner.append(index)

    chunks: list[tuple[list[int], bool]] = []
    current: list[int] = []  # joriy iboradagi token indekslari
    has_words = False  # joriy iborada son bo'lmagan so'z bormi
    joinable = False  # joriy ibora yumshoq chegaradan keyin boshlandimi

    def flush(next_joinable: bool) -> None:
        nonlocal current, has_words, joinable
        if current and not has_words and joinable and chunks:
            # Pauzadan keyin faqat son — oldingi tovarning miqdori
            # («koka kola, … ikkita»), agar u tovarda miqdor hali
            # aytilmagan va son aql bovar qiladigan bo'lsa. Aks holda bu
            # shovqin («guruch ikki kilogram, … 30224») — tashlab yuboriladi.
            previous = [tokens[t] for t in chunks[-1][0]]
            number = _quantity_at(tokens + [""], current[0])
            if number and _extract_quantity(previous)[0] is None:
                chunks[-1][0].extend(current)
        elif current:
            chunks.append((current, joinable))
        current, has_words, joinable = [], False, next_joinable

    def is_boundary(token: str) -> bool:
        return token == _SEPARATOR or token in _CONJUNCTIONS

    j = 0
    while j < len(tokens):
        token = tokens[j]
        if token == _SEPARATOR:
            # Faqat son yoki «menga» — tovar hali aytilmagan: pauzadan
            # keyingi so'zlar shu iboraning davomi.
            if has_words:
                flush(next_joinable=True)
            j += 1
            continue
        if token in _CONJUNCTIONS:
            flush(next_joinable=False)
            j += 1
            continue

        parsed = _read_number(tokens, j)
        if parsed is not None:
            _, k, has_ta = parsed
            # Son + hisob so'zi («uch dona») yoki sifat («bir litrli»).
            spec = False
            if k < len(tokens) and not has_ta and tokens[k] in _COUNTER_WORDS:
                k += 1
            elif k < len(tokens) and _is_spec(tokens[k]):
                k += 1
                spec = True
            continues = k < len(tokens) and not is_boundary(tokens[k])
            if spec and continues and _read_number(tokens, k) is not None:
                # Sifatdan keyin son: «fanta bir litrlik uchta» — sifat
                # joriy tovarniki. Sifatdan keyin ot bo'lsa esa («... bir
                # litrli kola») — yangi tovar boshlanadi.
                continues = False
            if has_words and continues:
                flush(next_joinable=False)
            elif not has_words and not current and continues:
                # Son bilan boshlangan ibora — alohida tovar, qo'shilmaydi.
                joinable = False
            current.extend(range(j, k))
            j = k
            continue

        current.append(j)
        # «menga», «iltimos» tovarni tavsiflamaydi — keyingi son yangi
        # tovar boshlamasin («menga ikkita non» — bitta ibora).
        if token not in _FILLER_WORDS:
            has_words = True
        j += 1
    flush(next_joinable=False)

    phrases = []
    for chunk, chunk_joinable in chunks:
        indexes = sorted({owner[t] for t in chunk})
        phrase = " ".join(words[i] for i in indexes)
        phrases.append(Phrase(phrase, joinable=chunk_joinable and bool(phrases)))
    return phrases[:MAX_ITEMS]


# --- Ichki funksiyalar --------------------------------------------------------
def _tokenize(text: Optional[str]) -> list[str]:
    if not text:
        return []
    text = unicodedata.normalize("NFC", text).lower()
    text = text.replace("дж", "j")
    text = "".join(_CYR_TO_LAT.get(ch, ch) for ch in text)
    # Kirill harflari allaqachon almashtirildi — endi lotincha
    # diakritikani olib tashlash xavfsiz (й ni и ga aylantirib yubormaydi).
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = _APOSTROPHES.sub("", text)

    text = re.sub(r"c(?!h)", "k", text)
    text = text.replace("q", "k").replace("x", "h").replace("w", "v")

    # Kasr ajratgichi raqamlar orasida saqlanadi («1,5» → «1.5»),
    # qolgan tinish belgilari — so'z chegarasi.
    text = re.sub(r"(?<=\d)[.,](?=\d)", "\x00", text)
    text = re.sub(r"[^a-z0-9\x00]+", " ", text).replace("\x00", ".")
    # «3ta», «1l», «250g» → alohida so'zlar: «3 ta», «1 l», «250 g».
    text = re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)", " ", text)
    return [part for token in text.split() for part in _split_glued(token)]


# Son so'zlari — uzunidan qisqasiga: «ikki» «i» dan oldin tekshirilsin.
_NUMBER_PREFIXES = sorted(_NUMBER_WORDS, key=len, reverse=True)


def _split_glued(token: str) -> list[str]:
    """
    STT son va birlikni bitta so'z qilib yozadi: «birliterlikda» (bir
    litrlikda), «ikkikilo». Ularni ajratamiz: «bir» + «literlikda».
    """
    for prefix in _NUMBER_PREFIXES:
        if token.startswith(prefix) and len(token) > len(prefix):
            rest = token[len(prefix):]
            if _unit_of(rest):
                return [prefix, rest]
    return [token]


def _is_spec(token: str) -> bool:
    """
    Sondan keyin kelgan so'z tovar xususiyatimi: «litrli», «grammli»,
    shuningdek har qanday «-li / -lik» sifat («uch foizli sut», «ikki
    kishilik choyshab») — bu miqdor emas, tovarning o'zi.
    """
    if token in _SPEC_WORDS:
        return True
    if _unit_of(token) and token not in _COUNTER_WORDS:
        return True  # «literlikda», «kilolik», «grammli»
    return len(token) > 3 and token.endswith(("li", "lik"))


def _unit_of(token: str) -> Optional[str]:
    """O'lchov birligi (l, ml, g, kg) — har qanday yozilishi va qo'shimchasi bilan."""
    if token in _UNIT_CANON:
        return _UNIT_CANON[token]
    for pattern, unit in _UNIT_ROOTS:
        if pattern.match(token):
            return unit
    return None


def _split_ta(token: str) -> tuple[str, bool]:
    """«ikkita» → («ikki», True); «bitta» → («bir», True)."""
    if token == "bitta":
        return "bir", True
    if token.endswith("ta") and token[:-2] in _NUMBER_WORDS:
        return token[:-2], True
    return token, False


def _magnitude(value: int) -> int:
    if value >= 100:
        return 100
    return 10 if value >= 10 else 1


def _read_number(tokens: list[str], i: int) -> Optional[tuple[Decimal, int, bool]]:
    """
    `i` dan boshlab sonni o'qiydi: «3», «1.5», «uchta», «yigirma besh»,
    «bir yarim», «poltora».

    Qaytaradi: (qiymat, keyingi indeks, «-ta» qo'shimchasi bormi) yoki None.
    So'zlar faqat kamayish tartibida qo'shiladi: «yigirma besh» = 25,
    lekin «ikki bir» — bitta son emas.
    """
    if i >= len(tokens):
        return None
    token = tokens[i]

    if re.fullmatch(r"\d+(\.\d+)?", token):
        value, i, has_ta = Decimal(token), i + 1, False
    elif token == "poltora":
        return Decimal("1.5"), i + 1, False
    elif token == "yarim":
        return _HALF, i + 1, False
    else:
        total, last, has_ta, start = 0, 1000, False, i
        while i < len(tokens):
            stem, ta = _split_ta(tokens[i])
            if stem not in _NUMBER_WORDS:
                break
            number = _NUMBER_WORDS[stem]
            if number == 100 and last > 100:
                # «ikki yuz» = 200
                total = (total or 1) * 100
            elif _magnitude(number) < last:
                total += number
            else:
                break
            last = _magnitude(number)
            i += 1
            if ta:
                has_ta = True
                break
        if i == start:
            return None
        value = Decimal(total)

    if not has_ta and i < len(tokens) and tokens[i] in ("yarim", "yarimta"):
        value += _HALF
        has_ta = tokens[i] == "yarimta"
        i += 1
    return value, i, has_ta


def _quantity_at(tokens: list[str], i: int) -> Optional[tuple[Decimal, int]]:
    """`i` dagi son miqdormi? Ha bo'lsa — (miqdor, keyingi indeks)."""
    parsed = _read_number(tokens, i)
    if parsed is None:
        return None
    value, j, has_ta = parsed
    if j < len(tokens):
        if _is_spec(tokens[j]):
            return None
        if not has_ta and tokens[j] in _COUNTER_WORDS:
            j += 1
    if value <= 0 or value > MAX_QUANTITY:
        return None
    return value, j


def _extract_quantity(tokens: list[str]) -> tuple[Optional[Decimal], list[str]]:
    """
    Miqdorni so'rovning boshidan yoki oxiridan oladi.

    O'rtadagi son olinmaydi: «Coca-Cola 1 litr ikkita» da miqdor —
    oxirgi «ikkita», «1 litr» esa tovar nomining qismi.
    """
    if len(tokens) < 2:
        return None, tokens

    found = _quantity_at(tokens, 0)
    if found and found[1] < len(tokens):
        return found[0], tokens[found[1]:]

    for start in range(max(1, len(tokens) - 4), len(tokens)):
        found = _quantity_at(tokens, start)
        if found and found[1] == len(tokens):
            return found[0], tokens[:start]

    return None, tokens


def _canonical(tokens: list[str]) -> list[str]:
    """Son so'zlarini raqamga, birliklarni qisqa shaklga, «1 l» → «1l»."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        parsed = _read_number(tokens, i)
        if parsed is not None:
            value, i, _ = parsed
            out.append(_format_number(value))
            continue
        token = tokens[i]
        unit = _unit_of(token)
        if unit and out and re.fullmatch(r"\d+(\.\d+)?", out[-1]):
            out[-1] += unit
        else:
            out.append(unit or token)
        i += 1
    return out


def _format_number(value: Decimal) -> str:
    # normalize(): 3.0 → «3»; "f": 1E+2 → «100».
    return format(value.normalize(), "f")


# So'z o'xshashligi shundan past bo'lsa — bu boshqa so'z, imlo xatosi emas
# («ahlat» va «chelak» ≈ 0.7). Bunday so'z bahoga kam hissa qo'shadi:
# aks holda so'rovning yarmigagina mos tovar («Chelak plastik» — «axlat
# chelak» so'roviga) to'liq mos tovarga («Axlat chelagi») juda yaqin turib,
# keraksiz tanlash oynasini chiqarardi.
WEAK_WORD = 0.8
WEAK_WORD_FACTOR = 0.6

# O'zbekcha so'z o'zgartiruvchi qo'shimchalar — uzunidan qisqasiga.
# STT ham, tovar nomi ham so'zni qo'shimcha bilan yozadi: «chelagi»,
# «qaychisi», «paketi», «vositasi». Taqqoslashda ildiz ishlatiladi.
_SUFFIXES = ("larni", "lari", "lar", "ning", "dan", "ni", "si", "ga", "da", "i")
# Ildizdan qisqa so'zga tegilmaydi: «olti», «choy» kabi so'zlar buzilmasin.
_MIN_STEM = 4


def _stem(token: str) -> str:
    """
    So'zning ildizi: bitta qo'shimcha olinadi, oxirgi «g» → «k».

    «chelagi» → «chelak», «qaychisi» → «kaychi», «paketi» → «paket».
    O'zbek tilida «k» unli bilan boshlangan qo'shimchadan oldin «g» ga
    aylanadi (chelak → chelagi, qopqoq → qopqog'i), shuning uchun
    qo'shimcha olingach u qaytariladi.
    """
    if token.isdigit():
        return token
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= _MIN_STEM:
            token = token[: -len(suffix)]
            if token.endswith("g"):
                token = token[:-1] + "k"
            break
    return token


def _word_similarity(a: str, b: str) -> float:
    """Ikki so'z o'xshashligi: asl shaklda yoki ildiz bo'yicha — qaysi biri yuqori."""
    return max(_jaro_winkler(a, b), _jaro_winkler(_stem(a), _stem(b)))


def token_score(query: str, text: str) -> float:
    """
    So'z darajasidagi moslik (0..1): so'rovdagi har bir so'zga tovar
    matnidagi eng o'xshash so'z topiladi (Jaro–Winkler, ildiz bo'yicha
    ham), natija so'z uzunligi bo'yicha o'rtacha.

    Trigram bahosini to'ldiradi: «rochka» trigramlari «bulochka» ning
    oxiriga «ruchka» dan yaxshiroq mos tushadi, Jaro–Winkler esa so'z
    boshidagi moslikni qadrlaydi va «ruchka» ni oldinga chiqaradi.

    STT so'zlarni ko'pincha yopishtirib yozadi: «axlat chelak» →
    «axlatchilak». Shuning uchun bo'shliqsiz so'rov bo'shliqsiz tovar
    nomi bilan ham taqqoslanadi va yuqorirog'i olinadi.
    """
    q_tokens = query.split()
    t_tokens = text.split()
    if not q_tokens or not t_tokens:
        return 0.0
    t_set = set(t_tokens)

    total = 0.0
    for q in q_tokens:
        best = max(_word_similarity(q, t) for t in t_set)
        if best < WEAK_WORD:
            best *= WEAK_WORD_FACTOR
        total += len(q) * best
    per_word = total / sum(len(q) for q in q_tokens)

    # Yopishgan so'zlar: so'rov tovar nomining boshidagi bir necha
    # so'zini qamrab olgan bo'lishi mumkin — shuncha so'z bilan solishtiramiz.
    glued_query = "".join(q_tokens)
    glued = 0.0
    if len(q_tokens) < len(t_tokens) or len(q_tokens) == 1:
        for n in range(2, min(len(t_tokens), 4) + 1):
            glued = max(glued, _jaro_winkler(glued_query, "".join(t_tokens[:n])))
    return max(per_word, glued)


def covers_name(query: str, name_text: str) -> bool:
    """
    So'rov tovar NOMINING barcha so'zlarini o'z ichiga oladimi.

    «dazmol» → «Dazmol» uchun ha, «Dazmol taxtasi» uchun yo'q. Ikkala tovar
    bir xil baho olganda shu tanlash oynasisiz qaror qilishga yordam beradi:
    kassir nomni to'liq aytgan bo'lsa — aynan o'sha tovar kerak.
    """
    q_tokens = query.split()
    n_tokens = name_text.split()
    if not q_tokens or not n_tokens:
        return False
    return all(max(_word_similarity(n, q) for q in q_tokens) >= 0.92 for n in n_tokens)


def _jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    window = max(len(a), len(b)) // 2 - 1
    b_used = [False] * len(b)
    a_matched = []
    for i, ch in enumerate(a):
        for j in range(max(0, i - window), min(len(b), i + window + 1)):
            if not b_used[j] and b[j] == ch:
                b_used[j] = True
                a_matched.append(ch)
                break
    if not a_matched:
        return 0.0
    b_matched = [b[j] for j, used in enumerate(b_used) if used]
    m = len(a_matched)
    transpositions = sum(x != y for x, y in zip(a_matched, b_matched)) / 2
    jaro = (m / len(a) + m / len(b) + (m - transpositions) / m) / 3

    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)

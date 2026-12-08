"""
Aqlli qidiruv: ovozli yoki yozma so'rov → mos tovarlar.

Moslik ikki bosqichda baholanadi. Avval baza pg_trgm
`word_similarity(so'rov, search_text)` bilan nomzodlarni tanlaydi:
so'rovning trigrammalari tovar matnining qaysidir qismida qanchalik
to'liq uchraydi (0..1). Keyin nomzodlar so'z darajasidagi moslik
(`token_score`) bilan qayta tartiblanadi. Bu yondashuv:

  * imlo xatosiga chidamli — «rochka» va «ruchka» trigrammalarining
    yarmi mos (≈0.4), so'z darajasida esa ular deyarli bir xil (≈0.9);
  * so'zlar tartibiga deyarli befarq;
  * so'rov qisqa, tovar matni uzun bo'lsa ham ishlaydi (oddiy
    `similarity` uzun tasnifli tovarni jazolardi).

Kassaga qaror ham shu yerda: bitta aniq moslik bo'lsa — savatga darhol,
bir nechta yaqin natija bo'lsa — kassir tanlaydi.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.search_text import (
    build_search_text,
    covers_name,
    prepare_query,
    split_phrases,
    token_score,
)
from app.models.catalog import Product

# Bundan past moslik — tasodifiy o'xshashlik, natijaga kirmaydi.
MIN_SCORE = 0.3
# Savatga SO'RAMASDAN qo'shish uchun eng kam moslik. Past chegara noto'g'ri
# tovarni chekka tushirib yuborardi — bu tanlash oynasidan qimmatroq xato.
AUTO_SCORE = 0.55
# Ikkinchi natija birinchisiga shunchalik yaqin bo'lsa — tanlash kerak:
# «qizil ruchka» deyilganda ikki brenddagi qizil ruchka bir xil mos keladi.
AMBIGUITY_GAP = 0.15
# Bazadan nechta nomzod olinib, Python'da qayta tartiblanadi.
CANDIDATES = 30

# Ovozli so'rovlar logi: haqiqiy kassada nima eshitilgani va nima topilgani —
# chegaralarni sozlash uchun yagona manba. uvicorn logger'i ostida: alohida
# sozlamasiz `docker logs ombor_backend` da ko'rinadi.
logger = logging.getLogger("uvicorn.error").getChild("voice")


@dataclass
class SearchResult:
    transcript: str
    query: str
    quantity: Optional[Decimal]
    match: str  # single | multiple | none
    hits: list[tuple[Product, float]]

    @property
    def top_score(self) -> float:
        return self.hits[0][1] if self.hits else 0.0


async def smart_search(
    db: AsyncSession, store_id: int, transcripts: list[str], limit: int = 8
) -> SearchResult:
    """
    Har bir variantni sinaydi va eng yaxshi moslik berganini qaytaradi.

    Teng natijada — ro'yxatdagi birinchisi: brauzer variantlarni
    ishonchlilik tartibida beradi.
    """
    best: Optional[SearchResult] = None
    for transcript in transcripts:
        result = await _search_one(db, store_id, transcript.strip(), limit)
        if best is None or result.top_score > best.top_score:
            best = result
    assert best is not None  # sxema kamida bitta variantni talab qiladi
    logger.info("smart-search %s → %s", transcripts, _describe(best))
    return best


def _describe(result: SearchResult) -> str:
    top = ", ".join(f"{p.name} {score}" for p, score in result.hits[:3])
    return f"«{result.query}» ×{result.quantity or 1} {result.match} [{top}]"


async def _search_one(
    db: AsyncSession, store_id: int, transcript: str, limit: int
) -> SearchResult:
    quantity, query = prepare_query(transcript)
    if not query:
        return SearchResult(transcript, query, quantity, "none", [])
    hits = await _find(db, store_id, query, limit, MIN_SCORE)
    return SearchResult(transcript, query, quantity, _decide(query, hits), hits)


async def _find(
    db: AsyncSession, store_id: int, query: str, limit: int, min_score: float
) -> list[tuple[Product, float]]:
    """Normallashtirilgan so'rov bo'yicha tovarlar, moslik kamayish tartibida."""
    # 1-bosqich (baza): trigram bo'yicha nomzodlar — tez, indeksdan foydalanadi.
    # `word_similarity` keng to'r tashlaydi (so'z bo'lagiga ham mos keladi);
    # baholashda esa `strict_word_similarity` — faqat butun so'zlar:
    # aks holda «rochka» → «bu[lochka]» «ruchka» dan yuqori turardi.
    trgm = func.word_similarity(query, Product.search_text)
    stmt = (
        select(
            Product,
            func.strict_word_similarity(query, Product.search_text),
            func.similarity(query, Product.search_text),
        )
        .where(
            Product.store_id == store_id,
            Product.is_active.is_(True),
            trgm >= min_score,
        )
        .order_by(trgm.desc())
        .limit(CANDIDATES)
    )
    rows = (await db.execute(stmt)).all()

    # 2-bosqich (Python): trigram + so'z darajasidagi moslik. Teng
    # bahoda — matni so'rovga to'liqroq mos keladigani («Ruchka» so'roviga
    # «Ruchka», «Ruchka to'plami 10 ta» emas), keyin sevimli tovar.
    scored = [
        (
            product,
            round((float(strict) + token_score(query, product.search_text)) / 2, 3),
            float(full),
        )
        for product, strict, full in rows
    ]
    scored.sort(key=lambda r: (-r[1], -r[2], not r[0].is_favorite, r[0].name))
    return [(product, score) for product, score, _ in scored[:limit]]


# --- Ro'yxat (bir nechta tovar birdaniga) ------------------------------------
# Topilmagan tovar uchun «balki shulardir?» takliflari — oddiy chegaradan
# past, lekin butunlay tasodifiy emas. Savatga O'ZI qo'shilmaydi, faqat
# aniqlashtirish oynasida ko'rsatiladi.
SUGGEST_SCORE = 0.2
SUGGEST_LIMIT = 3
# Taklif uchun yakuniy (trigram + so'z) bahoning eng kami: trigram
# chegarasi pastligi sababli tasodifiy tovarlar kirib qolmasin
# («televizor» → «Daftar», «shokolad» → «Shampun»).
SUGGEST_FINAL = 0.55


@dataclass
class BatchResult:
    transcript: str
    items: list[SearchResult]

    @property
    def quality(self) -> tuple[int, float]:
        # Avvalo aniq topilganlar soni, keyin o'rtacha moslik.
        exact = sum(1 for item in self.items if item.match == "single")
        mean = sum(item.top_score for item in self.items) / max(1, len(self.items))
        return exact, mean


async def batch_search(
    db: AsyncSession, store_id: int, transcripts: list[str], limit: int = 6
) -> BatchResult:
    """
    Bir nafasda aytilgan ro'yxat: «ikkita ruchka, uchta daftar va o'chirg'ich».

    Har bir variant bo'laklarga ajratiladi (`split_phrases`), har bir bo'lak
    bittalik qidiruvdagi bilan AYNAN bir xil qidiriladi va baholanadi —
    shuning uchun bitta tovar ro'yxatda ham, alohida aytilganda ham bir
    xil natija beradi. Variantlardan aniq topilgani ko'prog'i tanlanadi.
    """
    best: Optional[BatchResult] = None
    for transcript in transcripts:
        items = await _search_phrases(db, store_id, transcript, limit)
        for result in items:
            if result.match == "none":
                hits = await _find(db, store_id, result.query, SUGGEST_LIMIT, SUGGEST_SCORE)
                result.hits = [(p, score) for p, score in hits if score >= SUGGEST_FINAL]
        candidate = BatchResult(transcript.strip(), items)
        if best is None or candidate.quality > best.quality:
            best = candidate
    assert best is not None  # sxema kamida bitta variantni talab qiladi
    logger.info(
        "voice-batch %s → %s",
        transcripts,
        " | ".join(f"«{r.transcript}» {_describe(r)}" for r in best.items),
    )
    return best


async def _search_phrases(
    db: AsyncSession, store_id: int, transcript: str, limit: int
) -> list[SearchResult]:
    """
    Iboralarni qidiradi; pauza bilan ajralgan qo'shni iboralarni kerak
    bo'lsa birlashtiradi.

    Pauza tovar nomining o'rtasida ham bo'ladi: «ikkita qizil … chiqilloq
    ruchka», «три тетради … в клетку». Ikki bo'lak BITTA tovar, agar ular
    bir xil tovarlarga ishora qilsa (eng mos nomzodlari kesishadi) yoki
    bo'laklardan biri o'zi hech narsa topmasa — va birlashganda moslik
    bo'laklarning kuchsizrog'idan yomonlashmasa. «non» va «sut» esa turli
    tovarlarga olib boradi — ikki xil tovar.
    """
    results: list[SearchResult] = []
    current: Optional[SearchResult] = None
    for phrase in split_phrases(transcript):
        result = await _search_one(db, store_id, phrase.text, limit)
        if current is not None and phrase.joinable:
            merged = await _search_one(
                db, store_id, f"{current.transcript} {phrase.text}", limit
            )
            if _should_merge(current, result, merged):
                current = merged
                continue
        if current is not None:
            results.append(current)
        current = result
    if current is not None:
        results.append(current)
    # Faqat «menga», «iltimos» — tovar yo'q.
    return [r for r in results if r.query]


def _close_ids(result: SearchResult) -> set[int]:
    """Eng yaxshi natijaga yaqin (tanlash oynasiga tushadigan) tovarlar."""
    return {p.id for p, score in result.hits if result.top_score - score < AMBIGUITY_GAP}


# Bo'laklardan biri hech narsa topmasa: birlashganda moslik topilgan
# bo'lakdan shunchalik pasaysa ham — baribir bitta tovar.
MERGE_TOLERANCE = 0.05


def _should_merge(left: SearchResult, right: SearchResult, merged: SearchResult) -> bool:
    if left.hits and right.hits:
        # Ikkalasi ham nimadir topdi: bir xil tovarlarga ishora qilsa va
        # birlashgani kuchsizrog'idan yomon bo'lmasa — bitta tovar.
        same = bool(_close_ids(left) & _close_ids(right))
        return same and merged.top_score >= min(left.top_score, right.top_score)
    # Biri topilmadi («в клетку» tasnifda bo'lmasa, yoki «televizor»):
    # birlashgani topilganini buzmasagina qo'shamiz — aks holda «uchta sut,
    # televizor» da sut ham yo'qolardi.
    best = max(left.top_score, right.top_score)
    return bool(merged.hits) and merged.top_score >= best - MERGE_TOLERANCE


def _decide(query: str, hits: list[tuple[Product, float]]) -> str:
    if not hits:
        return "none"
    top = hits[0][1]
    if top < AUTO_SCORE:
        return "multiple"
    close = [p for p, s in hits if top - s < AMBIGUITY_GAP]
    if len(close) == 1:
        return "single"
    # Bir nechta yaqin natija, lekin so'rov ulardan FAQAT birining nomini
    # to'liq aytgan: «dazmol» → «Dazmol», «Dazmol taxtasi» emas. U
    # ro'yxatda birinchi turgan bo'lsa (teng bahoda nomi qisqasi oldinda) —
    # tanlash oynasisiz qo'shiladi.
    full = [p for p in close if covers_name(query, build_search_text(p.name))]
    if len(full) == 1 and full[0] is hits[0][0]:
        return "single"
    return "multiple"

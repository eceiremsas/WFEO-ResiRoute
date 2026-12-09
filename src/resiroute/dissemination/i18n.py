"""Multilingual public-alert texts (Turkish, English, Arabic, Persian).

One CAP ``info`` block is produced per language (proposal, section 7). Texts are deliberately
short, action-oriented and never describe any road as "safe".
"""

from __future__ import annotations

LANGUAGES: dict[str, str] = {"tr": "tr-TR", "en": "en-US", "ar": "ar", "fa": "fa-IR"}

TEXTS: dict[str, dict[str, str]] = {
    "tr": {
        "event": "Sel kaynaklı yol kapanması",
        "headline": "Sel nedeniyle yol kapanmaları: {districts}",
        "description": (
            "{n} yol bölümü sel riski nedeniyle sivil trafiğe kapatıldı. "
            "Alt geçitlere ve su birikintilerine girmeyin."
        ),
        "instruction": (
            "Zorunlu değilse yolculuğunuzu erteleyin. Raylı sistem (metro) kullanın. "
            "Acil koridorları boş bırakın. Acil durumda 112'yi arayın."
        ),
        "sender": "İl Afet ve Acil Durum Müdürlüğü (tatbikat, örnek)",
    },
    "en": {
        "event": "Flood-related road closure",
        "headline": "Flood-related road closures: {districts}",
        "description": (
            "{n} road sections are closed to civil traffic because of flood risk. "
            "Do not enter underpasses or standing water."
        ),
        "instruction": (
            "Postpone non-essential travel. Use rail (metro) services. "
            "Keep emergency corridors clear. In an emergency call 112."
        ),
        "sender": "Provincial Disaster and Emergency Directorate (exercise, example)",
    },
    "ar": {
        "event": "إغلاق طرق بسبب الفيضانات",
        "headline": "إغلاق طرق بسبب الفيضانات: {districts}",
        "description": (
            "تم إغلاق {n} من مقاطع الطرق أمام حركة المرور المدنية بسبب خطر الفيضانات. "
            "لا تدخلوا الأنفاق السفلية أو المياه المتجمعة."
        ),
        "instruction": (
            "أجّلوا السفر غير الضروري. استخدموا خطوط المترو. "
            "اتركوا ممرات الطوارئ خالية. في حالات الطوارئ اتصلوا بالرقم 112."
        ),
        "sender": "مديرية الكوارث والطوارئ في الولاية (تمرين، مثال)",
    },
    "fa": {
        "event": "بسته شدن راه به دلیل سیل",
        "headline": "بسته شدن راه‌ها به دلیل سیل: {districts}",
        "description": (
            "{n} بخش از راه‌ها به دلیل خطر سیل به روی ترافیک عمومی بسته شده است. "
            "وارد زیرگذرها و آب‌های جمع‌شده نشوید."
        ),
        "instruction": (
            "سفرهای غیرضروری را به تعویق بیندازید. از مترو استفاده کنید. "
            "مسیرهای اضطراری را خالی نگه دارید. در مواقع اضطراری با ۱۱۲ تماس بگیرید."
        ),
        "sender": "اداره مدیریت بحران و شرایط اضطراری استان (مانور، نمونه)",
    },
}


def render(lang: str, key: str, **values: object) -> str:
    try:
        template = TEXTS[lang][key]
    except KeyError as exc:
        raise KeyError(f"no text '{key}' for language '{lang}'") from exc
    return template.format(**values)

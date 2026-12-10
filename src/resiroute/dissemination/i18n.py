"""Multilingual public-alert texts (Turkish, English, Arabic, Persian).

One CAP ``info`` block is produced per language (proposal, section 7). Texts are deliberately
short, action-oriented and never describe any road as "safe". They name the closed roads,
avoid plural agreement with a number that is only known at issue time ("Roads closed (3): …"),
and give no transit advice: whether a metro line runs in a district at a given hour is not
known to ResiRoute. The safety advice follows the US National Weather Service ("It is NEVER safe
to drive or walk into flood waters"; "Never drive around the barriers blocking a flooded road",
https://www.weather.gov/safety/flood-turn-around-dont-drown).

Three message kinds share the keys with a suffix: none for an alert or update, ``_clear`` for
an all-clear (CAP ``Update`` with ``responseType`` ``AllClear``) and ``_cancel`` for a
withdrawn message (CAP ``Cancel``).

With CAP ``status`` ``Exercise`` (the default) the headline and description start with the
``exercise`` word, because many CAP receivers show only those two fields; the sender name is
ResiRoute, never the name of a real agency.
"""

from __future__ import annotations

LANGUAGES: dict[str, str] = {"tr": "tr-TR", "en": "en-US", "ar": "ar", "fa": "fa-IR"}

TEXTS: dict[str, dict[str, str]] = {
    "tr": {
        "event": "Sel kaynaklı yol kapanması",
        "headline": "Sel nedeniyle yol kapanmaları: {districts}",
        "description": (
            "Sel riski nedeniyle araç trafiğine kapatılan yollar ({n}): {roads}. "
            "Alt geçitlere ve su birikintilerine girmeyin."
        ),
        "instruction": (
            "Suya araçla veya yaya girmeyin. Kapatma bariyerlerini aşmayın. Zorunlu değilse "
            "yolculuğunuzu erteleyin. Acil koridorları boş bırakın. Acil durumda 112'yi arayın."
        ),
        "headline_clear": "Sel kaynaklı yol kapanmaları kaldırıldı: {districts}",
        "description_clear": "Önceki uyarıdaki yollar yeniden araç trafiğine açıldı: {roads}.",
        "instruction_clear": (
            "Yollarda kalan çamur ve hasara dikkat edin. Ekiplerin talimatlarına uyun."
        ),
        "headline_cancel": "Uyarı iptal edildi: {districts}",
        "description_cancel": "Bu uyarı geri çekildi; önceki ileti geçersizdir.",
        "instruction_cancel": "Ekiplerin talimatlarına uyun. Acil durumda 112'yi arayın.",
        "sender": "ResiRoute tatbikat iletisi (resmî kurum değil)",
        "exercise": "TATBİKAT",
        "contact": "Acil çağrı: 112",
    },
    "en": {
        "event": "Flood-related road closure",
        "headline": "Flood-related road closures: {districts}",
        "description": (
            "Roads closed to vehicle traffic because of flood risk ({n}): {roads}. "
            "Do not enter underpasses or standing water."
        ),
        "instruction": (
            "Do not drive or walk into flood water. Do not pass the barriers. Postpone "
            "non-essential travel. Keep emergency corridors clear. In an emergency call 112."
        ),
        "headline_clear": "Flood-related road closures lifted: {districts}",
        "description_clear": "The roads in the earlier alert are open to traffic again: {roads}.",
        "instruction_clear": "Watch for mud and damage on the roads. Follow the crews' directions.",
        "headline_cancel": "Alert cancelled: {districts}",
        "description_cancel": "This alert has been withdrawn; the earlier message is void.",
        "instruction_cancel": "Follow the crews' directions. In an emergency call 112.",
        "sender": "ResiRoute exercise message (not an official agency)",
        "exercise": "EXERCISE",
        "contact": "Emergency calls: 112",
    },
    "ar": {
        "event": "إغلاق طرق بسبب الفيضانات",
        "headline": "إغلاق طرق بسبب الفيضانات: {districts}",
        "description": (
            "الطرق المغلقة أمام حركة المركبات بسبب خطر الفيضانات ({n}): {roads}. "
            "لا تدخلوا الأنفاق السفلية أو المياه المتجمعة."
        ),
        "instruction": (
            "لا تدخلوا المياه بالسيارة أو سيراً على الأقدام. لا تتجاوزوا الحواجز. "
            "أجّلوا السفر غير الضروري. اتركوا ممرات الطوارئ خالية. "
            "في حالات الطوارئ اتصلوا بالرقم 112."
        ),
        "headline_clear": "رفع إغلاق الطرق بسبب الفيضانات: {districts}",
        "description_clear": "أعيد فتح الطرق الواردة في التنبيه السابق أمام حركة المرور: {roads}.",
        "instruction_clear": "انتبهوا للطين والأضرار على الطرق. اتبعوا تعليمات الفرق.",
        "headline_cancel": "إلغاء التنبيه: {districts}",
        "description_cancel": "تم سحب هذا التنبيه؛ الرسالة السابقة لاغية.",
        "instruction_cancel": "اتبعوا تعليمات الفرق. في حالات الطوارئ اتصلوا بالرقم 112.",
        "sender": "رسالة تمرين من ResiRoute (ليست جهة رسمية)",
        "exercise": "تمرين",
        "contact": "الطوارئ: 112",
    },
    "fa": {
        "event": "بسته شدن راه به دلیل سیل",
        "headline": "بسته شدن راه‌ها به دلیل سیل: {districts}",
        "description": (
            "راه‌هایی که به دلیل خطر سیل به روی ترافیک خودرو بسته شده‌اند ({n}): {roads}. "
            "وارد زیرگذرها و آب‌های جمع‌شده نشوید."
        ),
        "instruction": (
            "با خودرو یا پیاده وارد آب نشوید. از موانع عبور نکنید. "
            "سفرهای غیرضروری را به تعویق بیندازید. مسیرهای اضطراری را خالی نگه دارید. "
            "در مواقع اضطراری با ۱۱۲ تماس بگیرید."
        ),
        "headline_clear": "رفع بسته بودن راه‌ها به دلیل سیل: {districts}",
        "description_clear": "راه‌های هشدار قبلی دوباره به روی ترافیک باز شده‌اند: {roads}.",
        "instruction_clear": "مراقب گل و خرابی در راه‌ها باشید. از دستورهای گروه‌ها پیروی کنید.",
        "headline_cancel": "هشدار لغو شد: {districts}",
        "description_cancel": "این هشدار پس گرفته شد؛ پیام قبلی باطل است.",
        "instruction_cancel": "از دستورهای گروه‌ها پیروی کنید. در مواقع اضطراری با ۱۱۲ تماس بگیرید.",
        "sender": "پیام مانور ResiRoute (نهاد رسمی نیست)",
        "exercise": "مانور",
        "contact": "اضطراری: ۱۱۲",
    },
}


def render(lang: str, key: str, **values: object) -> str:
    try:
        template = TEXTS[lang][key]
    except KeyError as exc:
        raise KeyError(f"no text '{key}' for language '{lang}'") from exc
    return template.format(**values)

"""توحيد الدول والمدن والقطاعات والمهن والمستويات من نصوص المواقع المختلفة."""
import re

COUNTRY_ALIASES = {
    "السعودية": ["saudi", "ksa", "السعودية", "riyadh", "jeddah", "dammam"],
    "الإمارات": ["uae", "emirates", "الإمارات", "dubai", "abu dhabi", "sharjah"],
    "الكويت": ["kuwait", "الكويت"],
    "قطر": ["qatar", "قطر", "doha"],
    "عمان": ["oman", "عمان", "muscat"],
    "البحرين": ["bahrain", "البحرين", "manama"],
}
CITY_ALIASES = {
    "الرياض": ["riyadh"], "جدة": ["jeddah", "jiddah"], "الدمام": ["dammam"], "الخبر": ["khobar"],
    "دبي": ["dubai"], "أبوظبي": ["abu dhabi"], "الشارقة": ["sharjah"], "الدوحة": ["doha"],
    "مسقط": ["muscat"], "المنامة": ["manama"], "مدينة الكويت": ["kuwait city"],
}
SECTOR_KEYWORDS = {
    "مقاولات وبناء": ["construction", "contracting", "civil", "مقاولات", "بناء", "إنشاءات"],
    "تشغيل وصيانة": ["maintenance", "facility", "o&m", "hvac", "صيانة", "مرافق", "تكييف"],
    "صحة": ["hospital", "nurse", "medical", "clinic", "pharmac", "مستشفى", "تمريض", "طبيب", "صيدل"],
    "ضيافة وسياحة": ["hotel", "restaurant", "chef", "waiter", "hospitality", "فندق", "مطعم", "طاه", "شيف"],
    "تعليم": ["teacher", "school", "university", "معلم", "مدرسة"],
    "صناعة": ["factory", "manufactur", "production", "welder", "مصنع", "إنتاج", "لحام"],
    "لوجستيات ونقل": ["driver", "logistics", "warehouse", "سائق", "مستودع", "نقل"],
    "زراعة وأغذية": ["farm", "agricultur", "food", "poultry", "زراع", "مزرعة", "دواجن", "أغذية"],
    "تجزئة": ["retail", "sales", "cashier", "تجزئة", "مبيعات", "كاشير"],
    "نفط وغاز": ["oil", "gas", "petro", "rig", "نفط", "غاز", "بترول"],
}
PROFESSION_KEYWORDS = {
    "كهربائي": ["electrician", "electrical", "كهربائي", "كهرباء"],
    "سباك": ["plumber", "plumbing", "سباك", "سباكة"],
    "فني تكييف": ["hvac", "ac technician", "تكييف", "تبريد"],
    "لحام": ["welder", "welding", "لحام"],
    "نجار": ["carpenter", "نجار"],
    "حداد مسلح": ["steel fixer", "rebar", "حداد"],
    "مشرف موقع": ["foreman", "site supervisor", "مشرف موقع", "فورمان"],
    "مهندس مدني": ["civil engineer", "مهندس مدني"],
    "مهندس كهرباء": ["electrical engineer", "مهندس كهرباء"],
    "حاسب كميات": ["quantity surveyor", "حاسب كميات"],
    "ممرض": ["nurse", "ممرض", "تمريض"],
    "طبيب": ["doctor", "physician", "طبيب"],
    "صيدلي": ["pharmacist", "صيدلي"],
    "طاهي": ["chef", "cook", "طاه", "شيف"],
    "مضيف / نادل": ["waiter", "steward", "نادل", "مضيف"],
    "مشرف مستودع": ["warehouse supervisor", "مشرف مستودع"],
    "مشرف متجر": ["store supervisor"],
    "مشرف مزرعة": ["farm supervisor"],
    "مشرف إشراف داخلي": ["housekeeping"],
    "مشغل آلات": ["machine operator", "مشغل"],
    "مسؤول سلامة": ["safety officer", "سلامة"],
    "فني مختبر": ["lab technician", "مختبر"],
    "فني ميكانيكا": ["mechanical technician", "ميكانيك"],
    "فني إنتاج": ["production technician", "production worker", "food production"],
    "عامل مزرعة": ["farm worker", "poultry"],
    "كاشير": ["cashier", "كاشير"],
    "مندوب مبيعات": ["sales associate", "salesman", "مبيعات"],
    "سائق": ["driver", "سائق"],
    "معلم": ["teacher", "معلم"],
    "محاسب": ["accountant", "محاسب"],
    "عامل": ["labor", "labour", "helper", "عامل"],
}
LEVEL_RULES = [
    ("إدارة", ["manager", "director", "head of", "مدير"]),
    ("مهندس / أخصائي", ["engineer", "doctor", "pharmacist", "specialist", "accountant", "teacher",
                         "مهندس", "طبيب", "صيدلي", "أخصائي", "محاسب", "معلم"]),
    ("مشرف", ["supervisor", "foreman", "lead", "مشرف", "فورمان"]),
    ("فني", ["technician", "electrician", "plumber", "welder", "carpenter", "chef", "nurse", "driver",
             "فني", "كهربائي", "سباك", "لحام", "نجار", "طاه", "ممرض", "سائق"]),
]


def _match(text: str, table: dict[str, list[str]]) -> str:
    t = (text or "").lower()
    for key, words in table.items():
        if any(w in t for w in words):
            return key
    return ""


def country(text: str) -> str:
    return _match(text, COUNTRY_ALIASES) or (text or "").strip()


def city(text: str) -> str:
    return _match(text, CITY_ALIASES) or (text or "").strip()


def sector(*texts: str) -> str:
    return _match(" ".join(texts), SECTOR_KEYWORDS) or "أخرى"


def profession(title: str) -> str:
    return _match(title, PROFESSION_KEYWORDS) or re.sub(r"\s+", " ", title).strip()[:120]


def level(title: str) -> str:
    t = (title or "").lower()
    for lvl, words in LEVEL_RULES:
        if any(w in t for w in words):
            return lvl
    return "عامل"

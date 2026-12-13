"""إثراء الشركات ببيانات اتصال العمل.

المصادر المسموح بها:
1. صفحات "اتصل بنا" و"الوظائف" على الموقع الرسمي للشركة (بيانات عمل منشورة علنا).
2. مزود بيانات B2B مرخص (Apollo / Lusha / ZoomInfo...) عبر API بمفتاح في متغير بيئة.
3. الإدخال اليدوي من فريق المبيعات.

لا يتم جمع بيانات من LinkedIn أو أي منصة تمنع الجمع الآلي في شروطها.
"""
import os
import random
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scraper.base import PoliteSession

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+|00)(?:966|971|965|974|968|973)[\s-]?\d[\d\s-]{6,12}\d")
CONTACT_PATHS = ["", "/contact", "/contact-us", "/careers", "/ar/contact"]
ROLE_HINTS = {"hr": "موارد بشرية", "career": "توظيف", "jobs": "توظيف", "recruit": "توظيف",
              "procure": "مشتريات", "info": "عام", "sales": "مبيعات"}

DM_TITLES = ["مدير الموارد البشرية", "مدير التوظيف", "مدير المشتريات", "مدير العمليات",
             "المدير العام", "مدير المشاريع"]
FIRST = ["أحمد", "خالد", "فهد", "محمد", "عبدالله", "سارة", "نورة", "سلطان", "ماجد", "ريم"]
LAST = ["الحربي", "العتيبي", "الشمري", "المري", "الكعبي", "الهاجري", "البلوشي", "الدوسري"]


def _department(email: str) -> str:
    local = email.split("@")[0].lower()
    return next((v for k, v in ROLE_HINTS.items() if k in local), "عام")


def from_website(website: str, http: PoliteSession | None = None) -> list[dict]:
    """يستخرج إيميلات وأرقام العمل المنشورة على موقع الشركة."""
    if not website or "example.com" in website:
        return []
    http = http or PoliteSession()
    domain = urlparse(website).netloc.replace("www.", "")
    found: dict[str, dict] = {}
    for path in CONTACT_PATHS:
        url = urljoin(website, path)
        r = http.get(url)
        if not r:
            continue
        text = BeautifulSoup(r.text, "html.parser").get_text(" ")
        for e in set(EMAIL_RE.findall(text)):
            if domain in e.lower() and e.lower() not in found:
                found[e.lower()] = {"email": e.lower(), "department": _department(e),
                                    "source": "company_website", "source_url": url}
        phones = PHONE_RE.findall(text)
        if phones and "_phone" not in found:
            found["_phone"] = {"phone": phones[0].strip(), "department": "عام",
                               "source": "company_website", "source_url": url}
    return list(found.values())


def from_provider(company_name: str, domain: str) -> list[dict]:
    """نقطة ربط مع مزود بيانات مرخص لمتخذي القرار. يرجع [] لو مفيش مفتاح."""
    if not os.getenv("B2B_PROVIDER_API_KEY"):
        return []
    # TODO: استدعاء API المزود المختار هنا (حسب العقد والشروط)، وإرجاع:
    # [{"full_name", "title", "email", "phone", "is_decision_maker": True, "source": "provider"}]
    return []


def mock_contacts(company_name: str, seed: int) -> list[dict]:
    """بيانات اتصال وهمية للتجربة فقط (نطاق example.com)."""
    rnd = random.Random(seed)
    slug = f"c{seed}"
    out = [{"email": f"hr@{slug}.example.com", "department": "موارد بشرية",
            "phone": f"+966 5{rnd.randint(10000000, 99999999)}", "source": "mock"}]
    for title in rnd.sample(DM_TITLES, 2):
        name = f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
        out.append({"full_name": name, "title": title, "is_decision_maker": True,
                    "department": "إدارة", "email": f"manager{rnd.randint(1, 99)}@{slug}.example.com",
                    "phone": f"+966 5{rnd.randint(10000000, 99999999)}", "source": "mock"})
    return out

"""مصدر تجريبي يولد وظائف وشركات افتراضية (أسماء وهمية) لتجربة النظام."""
import random
from datetime import datetime, timedelta

from app.models import CITIES
from scraper.base import RawJob, Source

COMPANIES = [
    ("شركة النخبة للمقاولات", "مقاولات وبناء"), ("مجموعة الأفق للإنشاءات", "مقاولات وبناء"),
    ("الرواد لإدارة المرافق", "تشغيل وصيانة"), ("صيانة بلس للخدمات الفنية", "تشغيل وصيانة"),
    ("مستشفيات الشفاء التخصصية", "صحة"), ("مجمع الرعاية الطبي", "صحة"),
    ("فنادق الواحة", "ضيافة وسياحة"), ("مطاعم السفرة الذهبية", "ضيافة وسياحة"),
    ("مدارس المستقبل الأهلية", "تعليم"), ("مصانع الخليج للحديد", "صناعة"),
    ("الشحن السريع للوجستيات", "لوجستيات ونقل"), ("مزارع الوادي الأخضر", "زراعة وأغذية"),
    ("أسواق البركة", "تجزئة"), ("خدمات الحقول البترولية", "نفط وغاز"),
    ("البنيان الحديث للمقاولات", "مقاولات وبناء"), ("طاقة للتشغيل والصيانة", "تشغيل وصيانة"),
]
TITLES = {
    "مقاولات وبناء": ["Electrician", "Plumber", "Steel Fixer", "Carpenter", "Site Supervisor",
                      "Civil Engineer", "Quantity Surveyor", "General Labor"],
    "تشغيل وصيانة": ["HVAC Technician", "Maintenance Electrician", "Plumber", "MEP Foreman"],
    "صحة": ["Staff Nurse", "Pharmacist", "General Physician", "Lab Technician"],
    "ضيافة وسياحة": ["Chef de Partie", "Waiter", "Housekeeping Supervisor", "Cook"],
    "تعليم": ["Arabic Teacher", "Math Teacher", "Science Teacher"],
    "صناعة": ["Welder", "Production Technician", "Machine Operator"],
    "لوجستيات ونقل": ["Heavy Driver", "Warehouse Supervisor", "Light Driver"],
    "زراعة وأغذية": ["Poultry Farm Worker", "Farm Supervisor", "Food Production Worker"],
    "تجزئة": ["Cashier", "Store Supervisor", "Sales Associate"],
    "نفط وغاز": ["Rig Welder", "Mechanical Technician", "Safety Officer"],
}
SALARY = {"عامل": (1200, 2000), "فني": (2500, 5000), "مشرف": (5000, 9000),
          "مهندس / أخصائي": (7000, 15000), "إدارة": (15000, 30000)}
CURRENCY = {"السعودية": "SAR", "الإمارات": "AED", "الكويت": "KWD", "قطر": "QAR",
            "عمان": "OMR", "البحرين": "BHD"}


class MockSource(Source):
    name = "mock"

    def fetch(self) -> list[RawJob]:
        from scraper import normalize
        rnd = random.Random(self.config.get("seed"))
        n = self.config.get("jobs_per_run", 40)
        out = []
        for _ in range(n):
            comp, sec = rnd.choice(COMPANIES)
            country = rnd.choice(list(CITIES))
            title = rnd.choice(TITLES[sec])
            lvl = normalize.level(title)
            lo, hi = SALARY[lvl]
            if CURRENCY[country] in ("KWD", "OMR", "BHD"):
                lo, hi = lo // 10, hi // 10
            ext = f"{comp}-{country}-{title}-{rnd.randint(1, 60)}"
            out.append(RawJob(
                source=self.name, external_id=ext, title=title, company_name=comp,
                country=country, city=rnd.choice(CITIES[country]), sector=sec,
                url=f"https://jobs.example.com/{abs(hash(ext)) % 10**8}",
                description=f"مطلوب {title} لدى {comp}. خبرة لا تقل عن {rnd.randint(1, 8)} سنوات.",
                vacancies=rnd.choice([1, 2, 5, 10, 20, 50]),
                salary_min=lo, salary_max=hi, currency=CURRENCY[country],
                posted_at=datetime.utcnow() - timedelta(days=rnd.randint(0, 20)),
                company_website="https://example.com",
            ))
        return out

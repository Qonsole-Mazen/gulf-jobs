"""نماذج قاعدة البيانات."""
import secrets
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

COUNTRIES = ["السعودية", "الإمارات", "الكويت", "قطر", "عمان", "البحرين"]
CITIES = {
    "السعودية": ["الرياض", "جدة", "الدمام", "الخبر", "مكة", "المدينة", "تبوك", "نيوم"],
    "الإمارات": ["دبي", "أبوظبي", "الشارقة", "عجمان"],
    "الكويت": ["مدينة الكويت", "الأحمدي", "الجهراء"],
    "قطر": ["الدوحة", "الوكرة", "لوسيل"],
    "عمان": ["مسقط", "صلالة", "صحار"],
    "البحرين": ["المنامة", "المحرق"],
}
SECTORS = ["مقاولات وبناء", "تشغيل وصيانة", "صحة", "ضيافة وسياحة", "تعليم",
           "صناعة", "لوجستيات ونقل", "زراعة وأغذية", "تجزئة", "نفط وغاز"]
LEVELS = ["عامل", "فني", "مشرف", "مهندس / أخصائي", "إدارة"]
WORKER_STATUSES = ["مسجل", "مرشح", "مقابلة", "مقبول", "إجراءات التأشيرة",
                   "سافر", "على رأس العمل", "انتهى العقد", "مستبعد"]
CONTACT_STATUSES = ["لم يتم التواصل", "تم الإرسال", "رد مبدئي", "اجتماع", "تعاقد"]


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Company(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    country = db.Column(db.String(50), index=True)
    city = db.Column(db.String(80), index=True)
    sector = db.Column(db.String(80), index=True)
    website = db.Column(db.String(300))
    general_email = db.Column(db.String(200))
    general_phone = db.Column(db.String(50))
    size = db.Column(db.String(50))
    outreach_status = db.Column(db.String(50), default=CONTACT_STATUSES[0])
    notes = db.Column(db.Text)
    last_enriched_at = db.Column(db.DateTime)
    jobs = db.relationship("Job", backref="company", lazy="dynamic")
    contacts = db.relationship("Contact", backref="company", lazy="dynamic",
                               cascade="all, delete-orphan")

    __table_args__ = (db.UniqueConstraint("name", "country", name="uq_company_country"),)


class Contact(TimestampMixin, db.Model):
    """جهة اتصال عمل منشورة علنا (موارد بشرية، توظيف، مشتريات، إدارة)."""
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), index=True)
    full_name = db.Column(db.String(150))
    title = db.Column(db.String(150))
    department = db.Column(db.String(80))
    email = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    linkedin_url = db.Column(db.String(300))
    is_decision_maker = db.Column(db.Boolean, default=False)
    source = db.Column(db.String(80))       # من أين جاءت البيانات
    source_url = db.Column(db.String(400))
    verified = db.Column(db.Boolean, default=False)
    opted_out = db.Column(db.Boolean, default=False)  # طلب عدم التواصل

    __table_args__ = (db.UniqueConstraint("company_id", "email", name="uq_contact_email"),)


class Job(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(80), index=True)
    external_id = db.Column(db.String(200))
    url = db.Column(db.String(500))
    title = db.Column(db.String(250), nullable=False)
    profession = db.Column(db.String(120), index=True)
    level = db.Column(db.String(50), index=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), index=True)
    country = db.Column(db.String(50), index=True)
    city = db.Column(db.String(80), index=True)
    sector = db.Column(db.String(80), index=True)
    vacancies = db.Column(db.Integer, default=1)
    salary_min = db.Column(db.Integer)
    salary_max = db.Column(db.Integer)
    currency = db.Column(db.String(10))
    description = db.Column(db.Text)
    posted_at = db.Column(db.DateTime)
    first_seen_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_seen_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True, index=True)

    __table_args__ = (db.UniqueConstraint("source", "external_id", name="uq_job_source"),)


class Worker(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(50), nullable=False)
    whatsapp = db.Column(db.String(50))
    email = db.Column(db.String(200))
    birth_year = db.Column(db.Integer)
    governorate = db.Column(db.String(60), index=True)
    profession = db.Column(db.String(120), index=True)
    level = db.Column(db.String(50), index=True)
    years_experience = db.Column(db.Integer, default=0)
    gulf_experience = db.Column(db.Boolean, default=False)
    preferred_countries = db.Column(db.String(200))
    has_valid_passport = db.Column(db.Boolean, default=False)
    accreditation_status = db.Column(db.String(50), default="لم يبدأ")  # الفحص المهني
    languages = db.Column(db.String(150))
    expected_salary = db.Column(db.Integer)
    status = db.Column(db.String(50), default=WORKER_STATUSES[0], index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"))
    job = db.relationship("Job")
    employer_company_id = db.Column(db.Integer, db.ForeignKey("company.id"))
    employer = db.relationship("Company")
    deployment_country = db.Column(db.String(50))
    deployment_date = db.Column(db.Date)
    cv_filename = db.Column(db.String(300))
    consent = db.Column(db.Boolean, default=False)
    update_token = db.Column(db.String(64), unique=True,
                             default=lambda: secrets.token_urlsafe(24))
    notes = db.Column(db.Text)
    updates = db.relationship("WorkerUpdate", backref="worker", lazy="dynamic",
                              order_by="WorkerUpdate.created_at.desc()",
                              cascade="all, delete-orphan")


class WorkerUpdate(db.Model):
    """سجل كل تحديث (من العامل أو من فريق المتابعة)."""
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker.id"), index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    by = db.Column(db.String(30))  # worker / staff / system
    status = db.Column(db.String(50))
    note = db.Column(db.Text)
    wellbeing = db.Column(db.String(30))   # للعاملين بعد السفر: ممتاز/جيد/يحتاج متابعة
    salary_received = db.Column(db.Boolean)


class ScrapeRun(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    finished_at = db.Column(db.DateTime)
    trigger = db.Column(db.String(20))
    status = db.Column(db.String(20), default="running")
    jobs_new = db.Column(db.Integer, default=0)
    jobs_updated = db.Column(db.Integer, default=0)
    jobs_closed = db.Column(db.Integer, default=0)
    companies_new = db.Column(db.Integer, default=0)
    contacts_new = db.Column(db.Integer, default=0)
    log = db.Column(db.Text)

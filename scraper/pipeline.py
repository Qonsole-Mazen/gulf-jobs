"""التشغيل اليومي: جمع الوظائف ← توحيدها ← حفظ/تحديث ← إغلاق القديم ← إثراء جهات الاتصال."""
import json
import logging
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from app.models import Company, Contact, Job, ScrapeRun, db
from scraper import contacts, normalize
from scraper.sources.html_source import HtmlSource
from scraper.sources.mock import MockSource

log = logging.getLogger("scraper")
SOURCES_FILE = Path(__file__).with_name("sources.json")
SOURCE_TYPES = {"mock": MockSource, "html": HtmlSource}
CLOSE_AFTER_DAYS = 21
ENRICH_EVERY_DAYS = 7


def load_sources() -> list:
    cfg = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    return [SOURCE_TYPES[c["type"]](c) for c in cfg if c.get("enabled")]


def _company(raw, run) -> Company:
    country = normalize.country(raw.country)
    c = Company.query.filter_by(name=raw.company_name.strip(), country=country).first()
    if not c:
        c = Company(name=raw.company_name.strip(), country=country, city=normalize.city(raw.city),
                    sector=raw.sector or normalize.sector(raw.title, raw.company_name),
                    website=raw.company_website or None)
        db.session.add(c)
        db.session.flush()
        run.companies_new += 1
    return c


def _upsert_job(raw, run, now):
    job = Job.query.filter_by(source=raw.source, external_id=raw.external_id).first()
    if job:
        job.last_seen_at, job.is_active = now, True
        job.vacancies = raw.vacancies or job.vacancies
        run.jobs_updated += 1
        return
    comp = _company(raw, run)
    db.session.add(Job(
        source=raw.source, external_id=raw.external_id, url=raw.url, title=raw.title,
        profession=normalize.profession(raw.title), level=normalize.level(raw.title),
        company_id=comp.id, country=comp.country, city=normalize.city(raw.city) or comp.city,
        sector=raw.sector or comp.sector, vacancies=raw.vacancies,
        salary_min=raw.salary_min, salary_max=raw.salary_max, currency=raw.currency,
        description=raw.description, posted_at=raw.posted_at, first_seen_at=now, last_seen_at=now))
    run.jobs_new += 1


def enrich_contacts(run, limit: int = 50):
    cutoff = datetime.utcnow() - timedelta(days=ENRICH_EVERY_DAYS)
    todo = (Company.query.filter((Company.last_enriched_at.is_(None)) | (Company.last_enriched_at < cutoff))
            .limit(limit).all())
    for c in todo:
        found = contacts.from_website(c.website) + contacts.from_provider(c.name, c.website or "")
        if not found and (not c.website or "example.com" in c.website):
            found = contacts.mock_contacts(c.name, c.id)
        for d in found:
            if d.get("email") and not c.general_email and d.get("department") in ("عام", "موارد بشرية"):
                c.general_email = d["email"]
            if d.get("phone") and not c.general_phone:
                c.general_phone = d["phone"]
            key = d.get("email") or d.get("phone")
            exists = Contact.query.filter(Contact.company_id == c.id,
                                          (Contact.email == key) | (Contact.phone == key)).first()
            if exists:
                continue
            db.session.add(Contact(company_id=c.id, full_name=d.get("full_name"), title=d.get("title"),
                                   department=d.get("department"), email=d.get("email"),
                                   phone=d.get("phone"), is_decision_maker=d.get("is_decision_maker", False),
                                   source=d.get("source"), source_url=d.get("source_url")))
            run.contacts_new += 1
        c.last_enriched_at = datetime.utcnow()


def run_all(trigger: str = "manual") -> ScrapeRun:
    run = ScrapeRun(trigger=trigger)
    db.session.add(run)
    db.session.commit()
    lines, now = [], datetime.utcnow()
    try:
        for src in load_sources():
            try:
                raws = src.fetch()
                for raw in raws:
                    _upsert_job(raw, run, now)
                db.session.commit()
                lines.append(f"{src.name}: {len(raws)} وظيفة")
            except Exception as e:  # مصدر واحد فاشل لا يوقف الباقي
                db.session.rollback()
                lines.append(f"{src.name}: خطأ {e}")
                log.exception("source failed")
        stale = now - timedelta(days=CLOSE_AFTER_DAYS)
        run.jobs_closed = Job.query.filter(Job.is_active, Job.last_seen_at < stale).update(
            {"is_active": False})
        enrich_contacts(run)
        run.status = "success"
    except Exception:
        db.session.rollback()
        run.status = "failed"
        lines.append(traceback.format_exc())
    run.finished_at = datetime.utcnow()
    run.log = "\n".join(lines)
    db.session.add(run)
    db.session.commit()
    return run

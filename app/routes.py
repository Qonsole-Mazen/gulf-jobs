import csv
import io
import os
import uuid
from datetime import datetime
from functools import wraps

from flask import (Blueprint, Response, abort, current_app, flash, redirect, render_template,
                   request, send_from_directory, session, url_for)
from sqlalchemy import func, or_

from app.models import (CITIES, CONTACT_STATUSES, COUNTRIES, LEVELS, SECTORS, WORKER_STATUSES,
                        Company, Contact, Job, ScrapeRun, Worker, WorkerUpdate, db)

bp = Blueprint("main", __name__)
GOVERNORATES = ["القاهرة", "الجيزة", "الإسكندرية", "الشرقية", "الدقهلية", "الغربية", "المنوفية",
                "القليوبية", "البحيرة", "كفر الشيخ", "دمياط", "الفيوم", "بني سويف", "المنيا",
                "أسيوط", "سوهاج", "قنا", "الأقصر", "أسوان", "بورسعيد", "الإسماعيلية", "السويس"]
ALLOWED_CV = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"}


@bp.app_context_processor
def inject():
    return dict(COUNTRIES=COUNTRIES, CITIES=CITIES, SECTORS=SECTORS, LEVELS=LEVELS,
                WORKER_STATUSES=WORKER_STATUSES, CONTACT_STATUSES=CONTACT_STATUSES,
                GOVERNORATES=GOVERNORATES, logged_in=session.get("admin"))


def login_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("main.login", next=request.path))
        return f(*a, **kw)
    return wrap


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if (request.form.get("user") == current_app.config["ADMIN_USER"]
                and request.form.get("password") == current_app.config["ADMIN_PASSWORD"]):
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("main.dashboard"))
        flash("بيانات الدخول غير صحيحة", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


def _paginate(q, per=25):
    page = max(int(request.args.get("page", 1) or 1), 1)
    return q.paginate(page=page, per_page=per, error_out=False)


def _args():
    return {k: v for k, v in request.args.items() if v and k != "page"}


# ---------------- لوحة التحكم ----------------
@bp.route("/")
@login_required
def dashboard():
    active = Job.query.filter_by(is_active=True)
    stats = dict(
        jobs=active.count(),
        vacancies=db.session.query(func.coalesce(func.sum(Job.vacancies), 0)).filter(Job.is_active).scalar(),
        companies=Company.query.count(),
        contacts=Contact.query.count(),
        decision_makers=Contact.query.filter_by(is_decision_maker=True).count(),
        workers=Worker.query.count(),
        deployed=Worker.query.filter(Worker.status.in_(["سافر", "على رأس العمل"])).count(),
    )

    def group(col):
        return (db.session.query(col, func.sum(Job.vacancies)).filter(Job.is_active)
                .group_by(col).order_by(func.sum(Job.vacancies).desc()).all())

    counts = dict(db.session.query(Worker.status, func.count()).group_by(Worker.status).all())
    by_status = [(s, counts[s]) for s in WORKER_STATUSES if counts.get(s)]
    top_prof = (db.session.query(Job.profession, func.sum(Job.vacancies)).filter(Job.is_active)
                .group_by(Job.profession).order_by(func.sum(Job.vacancies).desc()).limit(10).all())
    last_run = ScrapeRun.query.order_by(ScrapeRun.id.desc()).first()
    return render_template("dashboard.html", stats=stats, by_country=group(Job.country),
                           by_sector=group(Job.sector), top_prof=top_prof, by_status=by_status,
                           last_run=last_run)


# ---------------- الوظائف ----------------
def _job_query():
    q = Job.query.join(Company)
    a = request.args
    if a.get("active", "1") == "1":
        q = q.filter(Job.is_active)
    for field in ("country", "city", "sector", "level", "profession"):
        if a.get(field):
            q = q.filter(getattr(Job, field) == a[field])
    if a.get("q"):
        like = f"%{a['q']}%"
        q = q.filter(or_(Job.title.ilike(like), Company.name.ilike(like), Job.description.ilike(like)))
    return q.order_by(Job.posted_at.desc().nullslast(), Job.id.desc())


@bp.route("/jobs")
@login_required
def jobs():
    professions = [p for (p,) in db.session.query(Job.profession).distinct().order_by(Job.profession)]
    return render_template("jobs.html", page=_paginate(_job_query()), args=_args(),
                           professions=professions)


@bp.route("/jobs/<int:job_id>")
@login_required
def job_detail(job_id):
    job = db.get_or_404(Job, job_id)
    matches = (Worker.query.filter(Worker.profession == job.profession,
                                   Worker.status.in_(["مسجل", "مرشح"]))
               .order_by(Worker.years_experience.desc()).limit(20).all())
    return render_template("job_detail.html", job=job, matches=matches)


@bp.route("/jobs/<int:job_id>/assign/<int:worker_id>", methods=["POST"])
@login_required
def assign(job_id, worker_id):
    job, w = db.get_or_404(Job, job_id), db.get_or_404(Worker, worker_id)
    w.job, w.employer, w.status = job, job.company, "مرشح"
    db.session.add(WorkerUpdate(worker=w, by="staff", status="مرشح",
                                note=f"ترشيح لوظيفة {job.title} - {job.company.name}"))
    db.session.commit()
    flash(f"تم ترشيح {w.full_name}", "ok")
    return redirect(url_for("main.job_detail", job_id=job_id))


# ---------------- الشركات وجهات الاتصال ----------------
@bp.route("/companies")
@login_required
def companies():
    a = request.args
    q = Company.query
    for field in ("country", "sector", "city", "outreach_status"):
        if a.get(field):
            q = q.filter(getattr(Company, field) == a[field])
    if a.get("q"):
        q = q.filter(Company.name.ilike(f"%{a['q']}%"))
    counts = dict(db.session.query(Job.company_id, func.sum(Job.vacancies)).filter(Job.is_active)
                  .group_by(Job.company_id).all())
    return render_template("companies.html", page=_paginate(q.order_by(Company.name)), args=_args(),
                           counts=counts)


@bp.route("/companies/<int:cid>", methods=["GET", "POST"])
@login_required
def company_detail(cid):
    c = db.get_or_404(Company, cid)
    if request.method == "POST":
        if "outreach_status" in request.form:
            c.outreach_status = request.form["outreach_status"]
            c.notes = request.form.get("notes", c.notes)
        else:  # إضافة جهة اتصال يدويا
            db.session.add(Contact(company=c, full_name=request.form.get("full_name"),
                                   title=request.form.get("title"), email=request.form.get("email"),
                                   phone=request.form.get("phone"),
                                   is_decision_maker=bool(request.form.get("is_decision_maker")),
                                   source="manual", verified=True))
        db.session.commit()
        flash("تم الحفظ", "ok")
        return redirect(url_for("main.company_detail", cid=cid))
    return render_template("company_detail.html", c=c,
                           contacts=c.contacts.order_by(Contact.is_decision_maker.desc()).all(),
                           jobs=c.jobs.filter_by(is_active=True).all())


@bp.route("/export/contacts.csv")
@login_required
def export_contacts():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["الشركة", "الدولة", "القطاع", "الاسم", "المنصب", "صاحب قرار", "الإيميل", "الهاتف", "المصدر"])
    for ct in Contact.query.join(Company).filter(Contact.opted_out.is_(False)).all():
        c = ct.company
        w.writerow([c.name, c.country, c.sector, ct.full_name or "", ct.title or "",
                    "نعم" if ct.is_decision_maker else "", ct.email or "", ct.phone or "", ct.source or ""])
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=contacts.csv"})


# ---------------- العمال ----------------
def _save_cv(file):
    if not file or not file.filename:
        return None
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_CV:
        raise ValueError("نوع الملف غير مسموح (PDF / Word / صورة فقط)")
    name = f"{uuid.uuid4().hex}{ext}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name))
    return name


def _fill_worker(w, f):
    for field in ("full_name", "phone", "whatsapp", "email", "governorate", "profession", "level",
                  "languages", "accreditation_status"):
        if f.get(field) is not None:
            setattr(w, field, f.get(field).strip())
    for field in ("birth_year", "years_experience", "expected_salary"):
        if f.get(field):
            setattr(w, field, int(f.get(field)))
    w.preferred_countries = "، ".join(f.getlist("preferred_countries")) or w.preferred_countries
    w.gulf_experience = bool(f.get("gulf_experience"))
    w.has_valid_passport = bool(f.get("has_valid_passport"))


@bp.route("/apply", methods=["GET", "POST"])
def apply():
    """تسجيل عامل جديد (صفحة عامة)."""
    if request.method == "POST":
        f = request.form
        if not f.get("consent"):
            flash("لازم توافق على استخدام بياناتك لأغراض التوظيف", "error")
            return render_template("worker_form.html", w=None, public=True)
        w = Worker(consent=True)
        _fill_worker(w, f)
        try:
            w.cv_filename = _save_cv(request.files.get("cv"))
        except ValueError as e:
            flash(str(e), "error")
            return render_template("worker_form.html", w=None, public=True)
        db.session.add(w)
        db.session.add(WorkerUpdate(worker=w, by="worker", status="مسجل", note="تسجيل جديد"))
        db.session.commit()
        return render_template("apply_done.html", w=w)
    return render_template("worker_form.html", w=None, public=True)


@bp.route("/w/<token>", methods=["GET", "POST"])
def worker_self_update(token):
    """استمارة تحديث البيانات للعامل برابط خاص (قبل وبعد السفر)."""
    w = Worker.query.filter_by(update_token=token).first_or_404()
    if request.method == "POST":
        _fill_worker(w, request.form)
        try:
            w.cv_filename = _save_cv(request.files.get("cv")) or w.cv_filename
        except ValueError as e:
            flash(str(e), "error")
            return render_template("worker_form.html", w=w, public=True, self_update=True)
        sr = request.form.get("salary_received")
        db.session.add(WorkerUpdate(worker=w, by="worker", note=request.form.get("update_note"),
                                    wellbeing=request.form.get("wellbeing"),
                                    salary_received=None if not sr else sr == "yes"))
        db.session.commit()
        flash("تم تحديث بياناتك، شكرا لك", "ok")
        return redirect(url_for("main.worker_self_update", token=token))
    return render_template("worker_form.html", w=w, public=True, self_update=True)


@bp.route("/workers")
@login_required
def workers():
    a = request.args
    q = Worker.query
    for field in ("status", "governorate", "level", "profession", "accreditation_status"):
        if a.get(field):
            q = q.filter(getattr(Worker, field) == a[field])
    if a.get("country"):
        q = q.filter(or_(Worker.deployment_country == a["country"],
                         Worker.preferred_countries.contains(a["country"])))
    if a.get("q"):
        like = f"%{a['q']}%"
        q = q.filter(or_(Worker.full_name.ilike(like), Worker.phone.ilike(like), Worker.profession.ilike(like)))
    professions = [p for (p,) in db.session.query(Worker.profession).distinct().order_by(Worker.profession)]
    return render_template("workers.html", page=_paginate(q.order_by(Worker.updated_at.desc())),
                           args=_args(), professions=professions)


@bp.route("/workers/new", methods=["GET", "POST"])
@login_required
def worker_new():
    if request.method == "POST":
        w = Worker(consent=bool(request.form.get("consent")))
        _fill_worker(w, request.form)
        try:
            w.cv_filename = _save_cv(request.files.get("cv"))
        except ValueError as e:
            flash(str(e), "error")
            return render_template("worker_form.html", w=None)
        db.session.add(w)
        db.session.add(WorkerUpdate(worker=w, by="staff", status="مسجل", note="أضيف بواسطة الفريق"))
        db.session.commit()
        return redirect(url_for("main.worker_detail", wid=w.id))
    return render_template("worker_form.html", w=None)


@bp.route("/workers/<int:wid>", methods=["GET", "POST"])
@login_required
def worker_detail(wid):
    w = db.get_or_404(Worker, wid)
    if request.method == "POST":
        f = request.form
        w.status = f.get("status", w.status)
        w.deployment_country = f.get("deployment_country") or w.deployment_country
        if f.get("deployment_date"):
            w.deployment_date = datetime.strptime(f["deployment_date"], "%Y-%m-%d").date()
        db.session.add(WorkerUpdate(worker=w, by="staff", status=w.status, note=f.get("note")))
        db.session.commit()
        flash("تم تحديث الحالة", "ok")
        return redirect(url_for("main.worker_detail", wid=wid))
    return render_template("worker_detail.html", w=w, updates=w.updates.all())


@bp.route("/workers/<int:wid>/cv")
@login_required
def worker_cv(wid):
    w = db.get_or_404(Worker, wid)
    if not w.cv_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], w.cv_filename, as_attachment=True)


# ---------------- الجمع الآلي ----------------
@bp.route("/scrape", methods=["GET", "POST"])
@login_required
def scrape():
    if request.method == "POST":
        from scraper.pipeline import run_all
        r = run_all("manual")
        flash(f"انتهى التشغيل: {r.jobs_new} وظيفة جديدة، {r.contacts_new} جهة اتصال جديدة", "ok")
        return redirect(url_for("main.scrape"))
    sched = current_app.extensions.get("scheduler")
    nxt = sched.get_job("daily_scrape").next_run_time if sched else None
    return render_template("scrape.html", runs=ScrapeRun.query.order_by(ScrapeRun.id.desc()).limit(30).all(),
                           next_run=nxt)

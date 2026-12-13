"""بيانات افتراضية للتجربة: يشغل الجمع التجريبي 3 مرات ويضيف 60 عامل وهمي."""
import random
from datetime import date, timedelta

from app import create_app
from app.models import COUNTRIES, LEVELS, WORKER_STATUSES, Job, Worker, WorkerUpdate, db
from app.routes import GOVERNORATES
from scraper.pipeline import run_all

FIRST = ["محمد", "أحمد", "محمود", "مصطفى", "علي", "حسن", "إبراهيم", "عمرو", "كريم", "ياسر", "سامح", "وليد", "منى", "هبة", "ولاء"]
LAST = ["عبدالعزيز", "السيد", "حسين", "عبدالله", "فتحي", "شحاتة", "النجار", "الشافعي", "رمضان", "سليمان"]
PROFS = [("كهربائي", "فني"), ("سباك", "فني"), ("فني تكييف", "فني"), ("لحام", "فني"), ("نجار", "فني"),
         ("مشرف موقع", "مشرف"), ("مهندس مدني", "مهندس / أخصائي"), ("ممرض", "فني"), ("صيدلي", "مهندس / أخصائي"),
         ("طاهي", "فني"), ("سائق", "فني"), ("معلم", "مهندس / أخصائي"), ("عامل", "عامل")]

app = create_app(start_scheduler=False)
with app.app_context():
    db.drop_all()
    db.create_all()
    for i in range(3):
        run_all("seed")
    rnd = random.Random(7)
    jobs = Job.query.all()
    for i in range(60):
        prof, lvl = rnd.choice(PROFS)
        status = rnd.choices(WORKER_STATUSES, weights=[30, 15, 10, 8, 8, 6, 15, 4, 4])[0]
        w = Worker(full_name=f"{rnd.choice(FIRST)} {rnd.choice(LAST)} {rnd.choice(LAST)}",
                   phone=f"+20 10{rnd.randint(10000000, 99999999)}", governorate=rnd.choice(GOVERNORATES),
                   profession=prof, level=lvl, years_experience=rnd.randint(0, 15),
                   gulf_experience=rnd.random() < .4, has_valid_passport=rnd.random() < .7,
                   preferred_countries="، ".join(rnd.sample(COUNTRIES, rnd.randint(1, 3))),
                   accreditation_status=rnd.choice(["لم يبدأ", "محجوز", "ناجح", "ناجح", "راسب"]),
                   birth_year=rnd.randint(1975, 2003), languages="العربية", consent=True, status=status)
        if WORKER_STATUSES.index(status) >= 1 and status != "مستبعد":
            match = [j for j in jobs if j.profession == prof] or jobs
            j = rnd.choice(match)
            w.job, w.employer = j, j.company
            if WORKER_STATUSES.index(status) >= 5:
                w.deployment_country = j.country
                w.deployment_date = date.today() - timedelta(days=rnd.randint(10, 300))
        db.session.add(w)
        db.session.add(WorkerUpdate(worker=w, by="system", status=status, note="بيانات تجريبية"))
        if status == "على رأس العمل":
            db.session.add(WorkerUpdate(worker=w, by="worker", wellbeing=rnd.choice(["ممتاز", "جيد", "يحتاج متابعة"]),
                                        salary_received=rnd.random() < .85, note="تحديث شهري"))
    db.session.commit()
    print("jobs:", Job.query.count(), "workers:", Worker.query.count())

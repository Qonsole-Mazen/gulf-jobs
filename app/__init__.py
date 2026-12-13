import logging
import os
from pathlib import Path

from flask import Flask

from app.models import db

BASE = Path(__file__).resolve().parent.parent


def create_app(start_scheduler: bool = True) -> Flask:
    app = Flask(__name__, instance_path=str(BASE / "instance"))
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-change-me"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", f"sqlite:///{BASE / 'instance' / 'gulfjobs.db'}"),
        UPLOAD_FOLDER=str(BASE / "instance" / "uploads"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5MB للـ CV
        ADMIN_USER=os.getenv("ADMIN_USER", "admin"),
        ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", "admin123"),
        SCRAPE_HOUR=int(os.getenv("SCRAPE_HOUR", "3")),
    )
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO)
    db.init_app(app)
    with app.app_context():
        db.create_all()

    from app.routes import bp
    app.register_blueprint(bp)

    @app.cli.command("scrape")
    def scrape_cmd():
        """تشغيل الجمع يدويا: flask --app run scrape"""
        from scraper.pipeline import run_all
        r = run_all("cli")
        print(r.status, r.jobs_new, "new jobs,", r.contacts_new, "new contacts")

    if start_scheduler and os.getenv("DISABLE_SCHEDULER") != "1":
        _start_scheduler(app)
    return app


def _start_scheduler(app: Flask):
    """تشغيل الجمع يوميا تلقائيا (بتوقيت الرياض)."""
    from apscheduler.schedulers.background import BackgroundScheduler

    def job():
        with app.app_context():
            from scraper.pipeline import run_all
            run_all("daily")

    sched = BackgroundScheduler(timezone="Asia/Riyadh")
    sched.add_job(job, "cron", hour=app.config["SCRAPE_HOUR"], minute=0, id="daily_scrape",
                  replace_existing=True, misfire_grace_time=3600)
    sched.start()
    app.extensions["scheduler"] = sched

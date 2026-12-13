"""أساس المصادر: كل موقع توظيف = Source يرجع قائمة RawJob موحدة."""
import logging
import time
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

import requests

log = logging.getLogger("scraper")
USER_AGENT = "GulfJobsBot/0.1 (+contact: admin@your-domain.example)"


@dataclass
class RawJob:
    source: str
    external_id: str
    title: str
    company_name: str
    country: str = ""
    city: str = ""
    sector: str = ""
    url: str = ""
    description: str = ""
    vacancies: int = 1
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str = ""
    posted_at: datetime | None = None
    company_website: str = ""
    extra: dict = field(default_factory=dict)


class PoliteSession:
    """جلسة HTTP تحترم robots.txt وتنتظر بين الطلبات."""

    def __init__(self, delay: float = 2.0, timeout: int = 20):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.delay, self.timeout = delay, timeout
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last = 0.0

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.s.get(base + "/robots.txt", timeout=self.timeout)
                rp.parse(r.text.splitlines() if r.ok else [])
            except requests.RequestException:
                rp.parse([])
            self._robots[base] = rp
        return self._robots[base].can_fetch(USER_AGENT, url)

    def get(self, url: str) -> requests.Response | None:
        if not self.allowed(url):
            log.warning("robots.txt يمنع: %s", url)
            return None
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.s.get(url, timeout=self.timeout)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            log.warning("فشل الطلب %s: %s", url, e)
            return None


class Source:
    name = "base"

    def __init__(self, config: dict):
        self.config = config

    def fetch(self) -> list[RawJob]:
        raise NotImplementedError

"""مصدر عام قابل للضبط من sources.json بمحددات CSS، لأي موقع توظيف يسمح بالجمع.

مثال إعداد:
{
  "type": "html", "name": "example_board", "enabled": false,
  "start_urls": ["https://board.example/jobs?country=sa&page={page}"], "pages": 3,
  "item": "div.job-card", "fields": {
     "title": "h2 a", "company": ".company", "location": ".location",
     "url": "h2 a@href", "posted": ".date"},
  "default_country": "السعودية"
}
"""
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper import normalize
from scraper.base import PoliteSession, RawJob, Source


def _pick(node, selector: str) -> str:
    attr = None
    if "@" in selector:
        selector, attr = selector.split("@", 1)
    el = node.select_one(selector) if selector else node
    if not el:
        return ""
    return (el.get(attr) or "") if attr else el.get_text(" ", strip=True)


class HtmlSource(Source):
    def __init__(self, config: dict):
        super().__init__(config)
        self.name = config["name"]
        self.http = PoliteSession(delay=config.get("delay", 3))

    def fetch(self) -> list[RawJob]:
        f = self.config["fields"]
        out = []
        for tmpl in self.config["start_urls"]:
            for page in range(1, self.config.get("pages", 1) + 1):
                url = tmpl.format(page=page)
                r = self.http.get(url)
                if not r:
                    break
                cards = BeautifulSoup(r.text, "html.parser").select(self.config["item"])
                if not cards:
                    break
                for c in cards:
                    title = _pick(c, f["title"])
                    if not title:
                        continue
                    link = urljoin(url, _pick(c, f.get("url", "")))
                    loc = _pick(c, f.get("location", ""))
                    company = _pick(c, f.get("company", "")) or "غير معروف"
                    out.append(RawJob(
                        source=self.name, external_id=link or f"{company}-{title}",
                        title=title, company_name=company, url=link,
                        country=normalize.country(loc) or self.config.get("default_country", ""),
                        city=normalize.city(loc.split(",")[0]),
                        sector=normalize.sector(title, company),
                        description=_pick(c, f.get("description", "")),
                    ))
        return out

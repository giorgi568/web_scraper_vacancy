"""Run every vacancy spider, save the results together in all_vacancies.json
and print the vacancies that were not there the last time.

    python run_all.py
"""
import json
import os
import re
from datetime import date
from pathlib import Path

from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT = PROJECT_DIR / "all_vacancies.json"
# spider name -> website
SITES = {"vacancy": "hr.ge", "ss_vacancy": "jobs.ss.ge"}
# if any of these is counted, the site was not read completely
FAILURE_STATS = ("log_count/ERROR", "httperror/response_ignored_count", "retry/max_reached")


def words(text):
    # only letters and digits count, so "A / B #13" and "A (B) 13" are the same
    return set(re.findall(r"\w+", (text or "").lower()))


def find_duplicate(job, jobs):
    """Return the vacancy from jobs that is the same as job, or None."""
    for other in jobs:
        if job["url"] == other["url"]:
            return other
        # one site can have several similar openings, those are not duplicates
        if job["source"] == other["source"]:
            continue

        company, other_company = words(job["company"]), words(other["company"])
        # one name may be longer: "თიბისი" and "თიბისი ბანკი"
        same_company = bool(company and other_company) and (
            company <= other_company or other_company <= company
        )
        city, other_city = words(job["city"]), words(other["city"])
        # the city is not always filled in
        same_city = not city or not other_city or bool(city & other_city)

        if words(job["title"]) == words(other["title"]) and same_company and same_city:
            return other
    return None


def scrape():
    # so scrapy finds its settings when started from another folder, e.g. by cron
    os.chdir(PROJECT_DIR)
    settings = get_project_settings()
    settings.set("LOG_LEVEL", "WARNING")
    process = CrawlerProcess(settings)

    found = {site: [] for site in SITES.values()}
    crawlers = {}

    def save_item(item, spider):
        found[SITES[spider.name]].append(dict(item))

    for name, site in SITES.items():
        crawlers[site] = process.create_crawler(name)
        crawlers[site].signals.connect(save_item, signal=signals.item_scraped, weak=False)
        process.crawl(crawlers[site])
    process.start()

    failed = set()
    for site, crawler in crawlers.items():
        stats = crawler.stats.get_stats()
        if stats.get("finish_reason") != "finished" or any(stats.get(key) for key in FAILURE_STATS):
            failed.add(site)
    return found, failed


def main():
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else []
    found, failed = scrape()

    # keep the earlier results of a site that could not be read this time
    jobs = [job for job in old if job["source"] in failed]
    new = []
    for site, items in found.items():
        for item in items:
            job = {"source": site, "first_seen": date.today().isoformat(), **item}
            if find_duplicate(job, jobs):
                continue
            jobs.append(job)
            earlier = find_duplicate(job, old)
            if earlier:
                job["first_seen"] = earlier["first_seen"]
            else:
                new.append(job)

    # write to a temporary file first, so a crash cannot leave a half-written result
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(OUTPUT)

    print(f"{date.today()}: {len(jobs)} vacancies, {len(new)} new")
    for job in new:
        print(f"  [{job['source']}] {job['title']} - {job['company'] or 'anonymous'} - {job['url']}")
    for site in sorted(failed):
        print(f"  WARNING: {site} could not be read completely, kept its earlier results")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

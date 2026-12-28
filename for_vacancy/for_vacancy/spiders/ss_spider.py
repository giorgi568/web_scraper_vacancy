import json
from urllib.parse import urlencode

import scrapy


class SsVacancySpider(scrapy.Spider):
    name = "ss_vacancy"
    list_url = "https://jobs.ss.ge/ka/l/vacancies"
    # can be changed from the command line: -a searchWord=...
    # an empty searchWord returns every vacancy on the site
    searchWord = "იურისტი"
    # the site always returns 13 vacancies per page
    page_size = 13

    custom_settings = {
        "DOWNLOAD_DELAY": 1,
    }

    # the site stores these as numbers
    work_schedules = {
        0: "სრული განაკვეთი",
        1: "ნახევარი განაკვეთი",
        2: "თავისუფალი",
        3: "სამუშაო ცვლაში",
        4: "ერთჯერადი პროექტი",
        5: "ერთ დღიანი სამუშაო",
    }
    salary_periods = {0: "month", 1: "day"}

    async def start(self):
        yield self.search_request(1)

    def search_request(self, page):
        params = {"page": page}
        if self.searchWord:
            params["searchString"] = self.searchWord
        return scrapy.Request(
            f"{self.list_url}?{urlencode(params)}",
            callback=self.parse,
            cb_kwargs={"page": page},
        )

    def parse(self, response, page):
        # the page carries its data as json inside a <script> tag
        data = json.loads(response.css("script#__NEXT_DATA__::text").get())
        results = data["props"]["pageProps"]["searchInitData"]["result"]

        for job in results["items"]:
            yield self.parse_job(job)

        if results["items"] and page * self.page_size < results["totalCount"]:
            yield self.search_request(page + 1)

    def parse_job(self, job):
        city = (job.get("address") or {}).get("city") or {}
        has_salary = bool(job.get("salaryFrom") or job.get("salaryTo"))

        return {
            "id": job["id"],
            "title": job["title"]["text"].strip(),
            "company": (job.get("publisherName") or "").strip() or None,
            "city": city.get("text") or "",
            "work_schedule": self.work_schedules.get(job.get("workingSchedule")),
            # salary is None if the employer did not list it
            "salary_from": job.get("salaryFrom"),
            "salary_to": job.get("salaryTo"),
            # unlike hr.ge, salaries here can be in dollars or per day
            "salary_currency": ("GEL" if job.get("currencyId") == 1 else "USD") if has_salary else None,
            "salary_period": self.salary_periods.get(job.get("monthOrDayType")) if has_salary else None,
            "deadline": job["endDate"],
            "url": f"https://jobs.ss.ge/ka/details/{job['seoTitle']}-{job['id']}",
        }

import scrapy
from scrapy.http import JsonRequest


class VacancySpider(scrapy.Spider):
    name = "vacancy"
    # same api the hr.ge website uses, it is undocumented so it can change
    api_url = "https://api.p.hr.ge/public-portal/tenant/1/api/v3"
    # both can be changed from the command line: -a searchWord=... -a page_size=...
    # an empty searchWord returns every vacancy on the site
    searchWord = "იურისტი"
    page_size = 100

    custom_settings = {
        "DOWNLOAD_DELAY": 0.5,
    }

    async def start(self):
        yield self.search_request(0)

    def search_request(self, start):
        data = {"Start": start, "Limit": int(self.page_size)}
        if self.searchWord:
            data["Query"] = self.searchWord
        return JsonRequest(
            f"{self.api_url}/announcement-search",
            data=data,
            callback=self.parse,
            cb_kwargs={"start": start},
        )

    def parse(self, response, start):
        results = response.json()["data"]["announcements"]
        for job in results["items"]:
            yield scrapy.Request(
                f"{self.api_url}/announcement/{job['announcementId']}",
                callback=self.parse_job,
                cb_kwargs={"locations": job["locations"]},
            )

        next_start = start + int(self.page_size)
        if results["items"] and next_start < results["totalCount"]:
            yield self.search_request(next_start)

    def parse_job(self, response, locations):
        job = response.json()["data"]["announcement"]
        requirements = job.get("announcementRequirements") or {}

        yield {
            "id": job["announcementId"],
            "title": job["title"].strip(),
            # anonymous employers only have a placeholder name
            "company": None if job["isAnonymous"] else job["customerName"].strip(),
            "city": ", ".join(locations or []),
            "work_schedule": requirements.get("workScheduleName"),
            # salary is None if the employer did not list it
            "salary_from": job.get("salaryFrom"),
            "salary_to": job.get("salaryTo"),
            "salary_bonus": job.get("isWithBonus"),
            "deadline": job["deadlineDate"],
            "url": f"https://www.hr.ge/announcement/{job['announcementId']}",
        }

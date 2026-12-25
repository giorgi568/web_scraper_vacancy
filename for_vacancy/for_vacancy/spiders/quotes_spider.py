import scrapy


class VacancySpider(scrapy.Spider):
    name = "vacancy"
    searchWord = "იურისტი"
    start_urls = [
    f'https://www.hr.ge/search-posting?q={searchWord}'
    ]

    def parse(self, response):
        for link in response.css("a.tile__title::attr(href)").getall():
            job_link = response.urljoin(link)
            yield scrapy.Request(url=job_link, callback=self.parse_job)
    

    def get_fact(self, response, label):
        # job details are label/value rows, a row is missing if the employer left it empty
        return response.xpath(
            '//dt[normalize-space()=$label]/following-sibling::dd[1]', label=label
        ).xpath("normalize-space()").get()

    def parse_job(self, response):
        job_data = {
            "title" : response.css("h1.summary__title").xpath("normalize-space()").get(),
            "company" : response.css("div.summary__company").xpath("normalize-space()").get(),
            "ganakveti" : self.get_fact(response, "განაკვეთი:"),
            "salary" : self.get_fact(response, "ანაზღაურება:"),
        }

        yield job_data


        # for title in response.css("div.title--bold-desktop::text").getall():
        #     yield {
        #         "title" : title
        #     }

        # body_page = response.css("a.title") 
        # a.title ::attr(href)
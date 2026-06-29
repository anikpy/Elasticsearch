import requests
import json
import time
from concurrent.futures import ThreadPoolExecutor

json_urls = [
    "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3Ajobup.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3Ajobs.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=80000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20repower.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20universitypositions.eu&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20academics.de&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20adesso.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20aerztekasse.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20aldi-suisse.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20amag-group.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20at.jobsora.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20baloise.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20babilou-family.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20bgbern.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20ch.jobsora.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20consultandpepper.com&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20coopjobs.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20de.jobsora.com &q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
    # "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20jobscout24.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000",
]

all_docs = []
for url in json_urls:
    try:
        response = requests.get(url)
        data = response.json()
        docs = data.get("response", {}).get("docs", [])
        all_docs.extend(docs)
    except Exception as e:
        print(f"Error fetching data from {url}: {e}")

# ingest_url = "http://jdesearchapi.jobdesk.com/ingest/jobs"
ingest_url = "http://127.0.0.1:8000/ingest/jobs"

def send_request(single, index):
    try:
        response = requests.post(ingest_url, json=single)
        if response.status_code == 200:
            print(f"Request {index} sent successfully")
        else:
            print(f"Request {index} failed with status code: {response.status_code} - {response.text}")
    except requests.exceptions.RequestException as e:
        print(f"Request {index} error: {e}")

max_requests_per_second = 10
interval = 1 / max_requests_per_second
with ThreadPoolExecutor(max_workers=max_requests_per_second) as executor:
    futures = []
    for i, single in enumerate(all_docs):
        futures.append(executor.submit(send_request, single, i + 1))
        time.sleep(interval)
    for future in futures:
        future.result()

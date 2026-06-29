import requests
import json

API_URL = "http://jdesearchapi.jobdesk.com/ingest/bulkjobs"
SOLR_URL = "http://solr.eur.jobdesk.com:8983/solr/jobs/select?fq=SourceKey%3A%20jobs.ch&q=*%3A*&sort=CrawlTimestamp%20desc&rows=5000"

# Fetch jobs from Solr
req = requests.get(SOLR_URL)
data = req.json()
docs = data.get("response", {}).get("docs", [])[:70]  # Limit to 50 for testing

# Step 2: Post to FastAPI endpoint
headers = {"Content-Type": "application/json"}

response = requests.post(API_URL, headers=headers, data=json.dumps(docs))

# Step 3: Handle response safely
print("Status Code:", response.status_code)

try:
    response_data = response.json()
    print("✅ Response JSON:", response_data)
except json.JSONDecodeError:
    print("❌ Response is not valid JSON:")
    print(response.text)
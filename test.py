import json
import time
import requests
import random
from datetime import datetime, timedelta

def generate_experiences(n=3):
    experiences = []
    today = datetime.today()
    for _ in range(n):
        start = datetime(random.randint(2005, today.year), random.randint(1, 12), 1)
        end_year = random.randint(start.year, today.year)
        end_month = random.randint(1, 12)
        end = datetime(end_year, end_month, 1)
        if end <= start:
            end = start + timedelta(days=random.randint(30, 1000))
            if end > today:
                end = today

        years = end.year - start.year
        months = end.month - start.month
        if months < 0:
            years -= 1
            months += 12
        # total = f"{years} years, {months} months"
        total = f"{years}.{months}"
        # total = sum([int(x) for x in total.split('.')])
        experiences.append({
            "FromDate": start.strftime("%Y-%m-%d"),
            "ToDate": end.strftime("%Y-%m-%d"),
            "TotalEx": total
        })

    return experiences

with open('Data/cleaned_cvs.json', 'r') as f:
    data = json.load(f)
    for single in data:
        appid = single['AppClientID']
        cid = single['CID']
        cv_text = single['CVText']
        cv = {
            "TotalExperience": generate_experiences(3),
            "AppClientID": appid,
            "CID": cid,
            "CVText": cv_text
        }
        print(cv)
        # response = requests.post("http://127.0.0.1:8000/ingest/cv", json=cv)
        # response = requests.post("http://jdesearchapi.jobdesk.com/ingest/cv", json=cv)
        # if response.status_code == 200:
        #     print(f"Request sent successfully for AppClientID: {appid}")
        # else:
        #     print(f"Request failed with status code: {response.status_code} - {response.text}")

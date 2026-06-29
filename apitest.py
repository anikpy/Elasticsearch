import os
import requests

from configs.config import API_KEY

GROQ_API_KEY = API_KEY

# Endpoint and headers
url = "https://api.groq.com/openai/v1/chat/completions"
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {GROQ_API_KEY}"
}

# Payload for the API request
data = {
    "model": "llama-3.3-70b-versatile",
    "messages": [
        {
            "role": "user",
            "content": "Explain the importance of fast language models"
        }
    ]
}

# Send the POST request
response = requests.post(url, headers=headers, json=data)

# Print the response
if response.status_code == 200:
    result = response.json()
    print(result["choices"][0]["message"]["content"])
else:
    print(f"Request failed with status code {response.status_code}")
    print(response.text)


import os
from openai import OpenAI

client = OpenAI(
    base_url="https://models.github.ai/inference",
    api_key=os.environ["GITHUB_TOKEN"],
)
prompt = ["Here's the report xml file:"]
with open('report.xml', 'r') as f:
	prompt.append(f.read())

prompt.append("\n\nHere's the git diff:\n")

with open('diff.diff', 'r') as f:
	prompt.append(f.read())

response = client.chat.completions.with_raw_response.create(
    model="openai/gpt-4o-mini",
    messages=[
        {"role": "system", "content": "You diagnose failing Python tests. Reply in JSON."},
        {"role": "user", "content": "".join(prompt)},
    ],
)

http = raw.http_response
print("Status:", http.status_code)
print("Content-Type:", http.headers.get("content-type"))
print(http.text[:800])

#print(response.choices[0].message.content)
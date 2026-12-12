import os
from openai import OpenAI

client = OpenAI(
    base_url="https://models.github.ai/inference",
    api_key=os.environ["GITHUB_TOKEN"],
)
prompt = ["Here's the report xml file:"]
with f as open('report.xml', 'r'):
	prompt.append(f.read())

prompt.append("\n\nHere's the git diff:\n")

with f as open('diff.diff', 'r'):
	prompt.append(f.read())

response = client.chat.completions.create(
    model="openai/gpt-4o-mini",
    messages=[
        {"role": "system", "content": "You diagnose failing Python tests. Reply in JSON."},
        {"role": "user", "content": "...failing test output and source code here..."},
    ],
)
print(response.choices[0].message.content)
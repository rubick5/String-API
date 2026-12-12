import os, sys
import anthropic

if not os.environ.get("ANTHROPIC_API_KEY"):
    sys.exit("ANTHROPIC_API_KEY is not set. Pass it to this step from secrets.")

client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY from the environment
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

message = client.messages.create(
    max_tokens=1024,
    messages=[
        {"role": "system", "content": "You diagnose failing Python tests. Reply in JSON."},
        {"role": "user", "content": "".join(prompt)},
    ],
    model="claude-haiku-5-5",
)

print(message.contents)

#print(response.choices[0].message.content)
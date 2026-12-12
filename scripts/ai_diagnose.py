import os
import sys
import anthropic

if not os.environ.get("ANTHROPIC_API_KEY"):
    sys.exit("ANTHROPIC_API_KEY is not set. Pass it to this step from secrets.")

client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY from the environment

prompt = ["Here's the report xml file:"]
with open('report.xml', 'r') as f:
    prompt.append(f.read())

prompt.append("\n\nHere's the git diff:\n")

with open('diff.diff', 'r') as f:
    prompt.append(f.read())

message = client.messages.create(
    max_tokens=1024,
	system = "You diagnose failing Python tests. Reply in JSON.",
	messages = [
		{
			"role": "user",
			"content": "".join(prompt)
		}
	],
    model="claude-haiku-5-5",
)


answer = "".join(block.text for block in message.content if block.type == "text")
print(answer)

#print(response.choices[0].message.content)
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

prompt_system = """\
    You diagnose failing Python tests. Lay out your answer in a nice human readbable
    way. State the number of failing tests, and then for each failing test diagnose
    why, and tersely state your proposed fix. Make sure to show the current code snippet
    that you want to change, and then relate your fix to that. Nothing else is necessary."""

message = client.messages.create(
    max_tokens=1024,
	system = prompt_system,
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
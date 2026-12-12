import os
import sys
import anthropic



prompt_system = """\
    You diagnose failing Python tests. Lay out your answer in a nice human readbable
    way. State the number of failing tests, and then for each failing test diagnose
    why, and tersely state your proposed fix. Make sure to show the current code snippet
    that you want to change, and then show the fixed snippet. If there are multiple far
    apart changes, make separate snippets rather than one big one to save space.
    Nothing else is necessary."""



def main():
    with open('report.xml', 'r') as f:
        report = f.read()

    with open('diff.diff', 'r') as f:
        diff = f.read()

    prompt = build_prompt(report, diff)

    print(diagnose(prompt))

def build_prompt(report, diff):
    prompt = ["Here's the report xml file:\n"]
    prompt.append(report)
    prompt.append("\n\nHere's the git diff:\n")
    prompt.append(diff)

    return "".join(prompt)

def diagnose(prompt):

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Pass it to this step from secrets.")

    client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY from the environment
    message = client.messages.create(
        max_tokens=2048,
        system = prompt_system,
        messages = [
            {
                "role": "user",
                "content": prompt
            }
        ],
        model="claude-haiku-5-5",
    )


    answer = "".join(block.text for block in message.content if block.type == "text")
    return answer


if __name__ == "__main__":
    main()
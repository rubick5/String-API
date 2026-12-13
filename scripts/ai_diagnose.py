import os
import sys
import xml.etree.ElementTree as ET
import anthropic



prompt_system = """\
    You diagnose failing Python tests. Lay out your answer in a nice human readbable
    way. State the number of failing tests, and then for each failing test diagnose
    why, and tersely state your proposed fix. Make sure to show the current code snippet
    that you want to change, and then show the fixed snippet. If there are multiple far
    apart changes, make separate snippets rather than one big one to save space.
    Nothing else is necessary."""



def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python /path/to/script <Working Directory>")
    dir_path = sys.argv[1]

    with open(dir_path + '/report.xml', 'r') as f:
        report = f.read()

    with open(dir_path + '/diff.diff', 'r') as f:
        diff = f.read()

    prompt = build_prompt(report, diff)

    answer, _, _ = diagnose(prompt)
    print(answer)

def failing_only(report_xml):
    """Drop every <testcase> that has no <failure> or <error> inside it.
    The <testsuite> totals (tests, failures, errors) are kept."""
    root = ET.fromstring(report_xml)
    for suite in root.iter("testsuite"):
        for case in list(suite.findall("testcase")):
            if case.find("failure") is None and case.find("error") is None:
                suite.remove(case)
    return ET.tostring(root, encoding="unicode")

def build_prompt(report, diff):
    report = failing_only(report)
    prompt = ["Here's the report xml file:\n"]
    prompt.append(report)
    prompt.append("\n\nHere's the git diff:\n")
    prompt.append(diff)

    return "".join(prompt)

def diagnose(prompt, log_usage=False):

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

    if log_usage:
        print(message.usage)

    answer = "".join(block.text for block in message.content if block.type == "text")
    return answer, message.stop_reason, message.usage.to_dict()


if __name__ == "__main__":
    main()
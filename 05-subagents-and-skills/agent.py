"""05 part 2: Subagents and skills. Part 1 plus a Skill tool that loads know-how from SKILL.md files.

Run it:
    uv run python 05-subagents-and-skills/agent.py
    uv run python 05-subagents-and-skills/agent.py "load the code-review skill and list its steps"
"""

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"
MAX_SUBAGENT_TURNS = 30

AGENT_TYPES = {
    "explore": {
        "description": "Reads and searches. Never changes files.",
        "tools": ["bash", "read_file"],
        "prompt": "Search and read, but never change a file.",
    },
    "code": {
        "description": "Writes and edits files to build or fix something.",
        "tools": ["bash", "read_file", "write_file", "edit_file"],
        "prompt": "Make the change you are asked for, with as few steps as you can.",
    },
    "plan": {
        "description": "Reads the code and writes a numbered plan. Never changes files.",
        "tools": ["bash", "read_file"],
        "prompt": "Read what you need, then write a numbered plan. Do not change any file.",
    },
}


def get_agent_descriptions() -> str:
    return "\n".join(f"- {name}: {kind['description']}" for name, kind in AGENT_TYPES.items())


class TodoManager:
    """The plan from module 04: at most 20 items, and one in_progress at a time."""

    MAX_ITEMS = 20
    STATUSES = ("pending", "in_progress", "completed")

    def __init__(self):
        self.items = []

    def update(self, items: list) -> str:
        if len(items) > self.MAX_ITEMS:
            raise ValueError(f"Keep the list to {self.MAX_ITEMS} items or fewer.")
        checked = []
        for number, item in enumerate(items, 1):
            content = str(item.get("content", "")).strip()
            status = str(item.get("status", "pending")).lower()
            active_form = str(item.get("activeForm", "")).strip()
            if not content or not active_form:
                raise ValueError(f"Item {number} needs content and activeForm.")
            if status not in self.STATUSES:
                raise ValueError(f"Item {number} has an unknown status '{status}'.")
            checked.append({"content": content, "status": status, "activeForm": active_form})
        if sum(item["status"] == "in_progress" for item in checked) > 1:
            raise ValueError("Only one item can be in_progress at a time.")
        self.items = checked
        return self.render()

    def render(self) -> str:
        if not self.items:
            return "No todos."
        marks = {"completed": "[x]", "in_progress": "[>]", "pending": "[ ]"}
        lines = [f"{marks[item['status']]} {item['content']}" for item in self.items]
        done = sum(item["status"] == "completed" for item in self.items)
        return "\n".join(lines) + f"\n({done}/{len(self.items)} completed)"


TODO = TodoManager()


class SkillLoader:
    """Reads skills/<name>/SKILL.md. The model sees each description and loads a body only when it asks."""

    def __init__(self, skills_dir: Path):
        self.skills = {}
        for path in sorted(skills_dir.glob("*/SKILL.md")):
            skill = self.parse_skill_md(path)
            if skill:
                self.skills[skill["name"]] = skill

    def parse_skill_md(self, path: Path) -> dict | None:
        """Read name and description from the header between the --- lines. The rest is the body."""
        found = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", path.read_text(), re.DOTALL)
        if not found:
            return None
        header, body = found.groups()
        fields, key = {}, None
        for line in header.splitlines():
            if line[:1] in (" ", "\t") and key:
                fields[key] = f"{fields[key]} {line.strip()}".strip()
            elif ":" in line:
                key, value = (part.strip() for part in line.split(":", 1))
                value = value.strip("\"'")
                fields[key] = "" if value in ("|", ">", "|-", ">-") else value
        if not fields.get("name") or not fields.get("description"):
            return None
        return {
            "name": fields["name"],
            "description": fields["description"],
            "body": body.strip(),
            "dir": path.parent,
        }

    def get_descriptions(self) -> str:
        if not self.skills:
            return "(no skills found)"
        return "\n".join(f"- {name}: {skill['description']}" for name, skill in self.skills.items())

    def get_skill_content(self, name: str) -> str | None:
        skill = self.skills.get(name)
        if not skill:
            return None
        content = f"# Skill: {name}\n\n{skill['body']}"
        extras = [
            f"{folder}: {', '.join(sorted(p.name for p in (skill['dir'] / folder).iterdir()))}"
            for folder in ("scripts", "references", "assets")
            if (skill["dir"] / folder).is_dir()
        ]
        if extras:
            content += f"\n\nFiles in {skill['dir']}:\n" + "\n".join(f"- {line}" for line in extras)
        return content

    def list_skills(self) -> list:
        return list(self.skills)


SKILLS = SkillLoader(SKILLS_DIR)

SYSTEM = f"""You are a coding agent in {WORKDIR}.
Work like this: plan, act with tools, report.
Skills hold know-how for one kind of job. When a task matches one, load it with the Skill tool first:
{SKILLS.get_descriptions()}
You can hand a focused job to a subagent with the Task tool:
{get_agent_descriptions()}
Use TodoWrite to track work with more than one step.
Use tools instead of long answers. At the end, say in short what changed."""

TODO_ITEM = {
    "type": "object",
    "properties": {
        "content": {"type": "string"},
        "status": {"type": "string", "enum": list(TodoManager.STATUSES)},
        "activeForm": {"type": "string"},
    },
    "required": ["content", "status", "activeForm"],
}

BASE_TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file. Pass limit to read only the first lines.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["path"],
            },
        },
    },
    llm.tool("write_file", "Write a whole file.", path={"type": "string"}, content={"type": "string"}),
    llm.tool(
        "edit_file",
        "Replace one exact piece of text in a file.",
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
    ),
    llm.tool("TodoWrite", "Replace the whole to-do list.", items={"type": "array", "items": TODO_ITEM}),
]

TASK_TOOL = llm.tool(
    "Task",
    "Start a subagent for one focused job. It gets a fresh chat and cannot see this one, "
    "so put everything it needs in the prompt. Only its final summary comes back.\n"
    f"Agent types:\n{get_agent_descriptions()}",
    description={"type": "string", "description": "A short name for the job, three to five words"},
    prompt={"type": "string", "description": "Full instructions for the subagent"},
    agent_type={"type": "string", "enum": list(AGENT_TYPES)},
)

SKILL_TOOL = llm.tool(
    "Skill",
    "Load a skill: the full instructions for one kind of job. "
    f"Load it before you start that job.\nSkills:\n{SKILLS.get_descriptions()}",
    skill={"type": "string", "description": "The skill name"},
)

TOOLS = BASE_TOOLS + [TASK_TOOL, SKILL_TOOL]


def safe_path(path: str) -> Path:
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR):
        raise ValueError(f"{path} is outside the work folder.")
    return full


def run_bash(command: str) -> str:
    if any(word in command for word in ("rm -rf /", "sudo", "shutdown", "reboot")):
        return "Error: that command is blocked."
    try:
        done = subprocess.run(command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def run_read(path: str, limit: int | None = None) -> str:
    lines = safe_path(path).read_text().splitlines()
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write(path: str, content: str) -> str:
    target = safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    return f"Wrote {len(content)} characters to {path}"


def run_edit(path: str, old_text: str, new_text: str) -> str:
    target = safe_path(path)
    text = target.read_text()
    if old_text not in text:
        return f"Error: the text was not found in {path}"
    target.write_text(text.replace(old_text, new_text, 1))
    return f"Edited {path}"


def run_todo(items: list) -> str:
    return TODO.update(items)


def run_task(description: str, prompt: str, agent_type: str) -> str:
    """Run a new agent loop with its own messages. Only its last answer goes back."""
    if agent_type not in AGENT_TYPES:
        return f"Error: unknown agent type '{agent_type}'."
    kind = AGENT_TYPES[agent_type]
    tools = [tool for tool in BASE_TOOLS if tool["function"]["name"] in kind["tools"]]
    messages = [
        {"role": "system", "content": f"You are a {agent_type} subagent in {WORKDIR}. {kind['prompt']} "
         "End with a short summary of what you found or did."},
        {"role": "user", "content": prompt},
    ]
    print(f"\033[35m  [{agent_type}] {description}\033[0m")
    for _ in range(MAX_SUBAGENT_TURNS):
        reply = llm.chat(messages=messages, tools=tools)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text or "(the subagent sent no text)"
        for call in reply.tool_calls:
            print(f"\033[35m  [{agent_type}] > {call.name}\033[0m")
            messages.append(llm.tool_result(call, run_tool(call, kind["tools"])))
    return f"Error: the subagent stopped after {MAX_SUBAGENT_TURNS} turns."


def run_skill(skill: str) -> str:
    """The skill goes back as a tool result, so the system prompt never changes."""
    content = SKILLS.get_skill_content(skill)
    if content is None:
        return f"Error: unknown skill '{skill}'. Skills: {', '.join(SKILLS.list_skills()) or 'none'}"
    return f'<skill-loaded name="{skill}">\n{content}\n</skill-loaded>\n\nFollow the skill above for this task.'


TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
    "TodoWrite": run_todo,
    "Task": run_task,
    "Skill": run_skill,
}


def run_tool(call: llm.ToolCall, allowed) -> str:
    if call.name not in allowed:
        return f"Error: this agent cannot use {call.name}."
    try:
        return TOOL_HANDLERS[call.name](**call.args)
    except Exception as error:
        return f"Error: {error}"


def agent_loop(messages: list) -> str:
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            print(f"\033[33m> {call.name}\033[0m")
            output = run_tool(call, TOOL_HANDLERS)
            print(output[:300])
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"05 subagents and skills in {WORKDIR}. Type q to quit.")
    print(f"Skills: {', '.join(SKILLS.list_skills()) or 'none'}. Agent types: {', '.join(AGENT_TYPES)}.")
    while True:
        try:
            task = input("\033[36m>> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task:
            history.append({"role": "user", "content": task})
            print(agent_loop(history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))

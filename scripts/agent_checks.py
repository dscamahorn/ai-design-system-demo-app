"""Format and lint checks that Claude Code runs on its own, as hooks.

Copied from the stack-new-project skill's template into a project as
scripts/agent_checks.py. The project's .claude/settings.local.json runs it at
two moments (a hook is a command Claude Code runs every time an event
happens, so the check never depends on the agent remembering it):

  --format-edited-file   after every Edit or Write: formats that one file
  --lint-before-stop     when the agent is about to finish a turn that edited
                         files: runs the linter, and on errors sends them back
                         so the agent fixes them, at most MAX_FIX_ROUNDS times.
                         Before the linter, when the project has a
                         DECISIONS.md, it also checks that every new entry
                         says who confirmed it, and sends the agent back once
                         to ask Doug when one does not

Why: instructions guide, hooks enforce. A file the agent writes is never
saved in the editor, so format-on-save never touches it, and a style rule in
AGENTS.md is followed most of the time while a hook runs all of the time.
From CS146S week 4 (November 15, 2026).

In a Claude Desktop worktree session the hooks start in the main checkout,
not in the worktree (found December 27, 2026). So the edit hook works out
which checkout the edited file is in and writes that down, and the stop hook
checks that folder. A new worktree has no node_modules, so the main checkout's
tools are borrowed; when they are missing there too, the stop hook says so.

Set the two commands below for this project. The defaults are the house
JavaScript tools (Prettier and ESLint); a project without them leaves a
command empty and that check is skipped.
"""

import json
import os
import subprocess
import sys

# The formatter, run on one file at a time; the file path is added at the end.
FORMAT_COMMAND = ["node_modules/.bin/prettier", "--write", "--ignore-unknown"]

# Only these kinds of files are formatted. Markdown is left out on purpose so
# PRD.md, DECISIONS.md, and notes are never rewritten behind Doug's back.
FORMATTED_EXTENSIONS = [".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".css", ".html", ".json"]

# The linter, run on the whole project when the agent stops.
# The same files and flags as `npm run app:lint`: only the files this project
# owns, because the rest is the upstream design system's code.
LINT_COMMAND = [
    "node_modules/.bin/eslint",
    "src/examples/SampleUI.tsx",
    "src/sample-ui-main.tsx",
    "src/figma/primitives/button/ButtonSuccess.figma.ts",
    "--report-unused-disable-directives",
    "--max-warnings",
    "0",
]

# How many times a failing lint is handed back before the agent may stop
# anyway. Two, after Stripe's rule: each further round costs time and context
# for less and less return.
MAX_FIX_ROUNDS = 2

# Exit code 2 tells Claude Code to show this script's error output to the
# agent; at the Stop event it also keeps the agent working.
EXIT_SEND_BACK_TO_AGENT = 2

# The folder Claude Code started the hook for. In a Desktop worktree session
# this is the main checkout, even though the edits happen in the worktree.
PROJECT_FOLDER = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR", "") or os.getcwd())

# Where Claude Desktop keeps its worktrees, one folder per session.
WORKTREES_FOLDER = os.path.join(PROJECT_FOLDER, ".claude", "worktrees")

# Where each session's edit marker and round count are kept between hook
# runs; .claude/ is git-ignored. A full path, because the checks move into the
# checkout they are checking.
STATE_FOLDER = os.path.join(PROJECT_FOLDER, ".claude", "agent-checks")

# The project's decision log, and the check that every entry in it says who
# confirmed it. The check lives in the stack-markdown skill, which is at the
# same path on the Mac and in a dev container (mounted read-only there). Where
# either file is missing, the check is skipped.
DECISIONS_FILE = "DECISIONS.md"
DECISIONS_CHECK_SCRIPT = os.path.join("~", ".claude", "skills", "stack-markdown", "scripts", "check_decisions.py")

HELP_TEXT = """Runs a project's formatter and linter as Claude Code hooks.

  --format-edited-file  read the hook's JSON from stdin and format the file
                        that was just edited (used by the PostToolUse hook)
  --lint-before-stop    after a turn that edited files, run the linter; on
                        errors, print them and exit 2 so the agent fixes
                        them, at most 2 rounds (Stop hook). First, when
                        there is a DECISIONS.md, check that every new entry
                        has a Confirmed line; if not, exit 2 once so the
                        agent asks Doug
  --dry-run             print the command that would run, and run nothing
  --help                show this text

Run from the project root. Set FORMAT_COMMAND and LINT_COMMAND at the top of
the script for the project's own tools."""


def read_hook_input() -> dict:
    """Read the JSON that Claude Code sends to a hook on stdin; empty if there is none."""
    # Run by hand in a terminal, stdin is the keyboard and reading it would
    # wait forever, so there is no hook input to read.
    if sys.stdin.isatty():
        return {}
    raw_text = sys.stdin.read()
    if raw_text.strip() == "":
        return {}
    return json.loads(raw_text)


def find_installed_command(command: list[str], checkout: str) -> list[str]:
    """Return the command with its program's full path, or an empty list when it is not installed."""
    if len(command) == 0:
        return []
    program = command[0]
    # The checkout's own tools come first. A new worktree has none until its
    # own npm install, so the main checkout's are the second choice. (A full
    # path such as /usr/bin/swift stays as it is when joined to a folder.)
    for folder in [checkout, PROJECT_FOLDER]:
        program_path = os.path.join(folder, program)
        if os.path.exists(program_path):
            return [program_path] + command[1:]
    return []


def session_file_path(session_id: str, kind: str) -> str:
    """Return this session's bookkeeping file of one kind ("rounds" or "edited")."""
    return os.path.join(STATE_FOLDER, session_id + "." + kind)


def is_inside(path: str, folder: str) -> bool:
    """Say whether a path is somewhere inside a folder."""
    return path.startswith(folder + os.sep)


def find_checkout(file_path: str) -> str:
    """Return the checkout an edited file is in: a worktree, the project folder, or "" for neither."""
    full_path = os.path.realpath(file_path)
    if is_inside(full_path, WORKTREES_FOLDER):
        path_in_worktrees = os.path.relpath(full_path, WORKTREES_FOLDER)
        worktree_name = path_in_worktrees.split(os.sep)[0]
        return os.path.join(WORKTREES_FOLDER, worktree_name)
    if is_inside(full_path, PROJECT_FOLDER):
        return PROJECT_FOLDER
    # Somewhere else, such as a memory note: not this project's to check.
    return ""


def read_edited_checkouts(session_id: str) -> list[str]:
    """Return the checkouts edited since the last lint that passed or gave up."""
    path = session_file_path(session_id, "edited")
    if not os.path.exists(path):
        return []
    with open(path) as marker_file:
        lines = marker_file.read().splitlines()
    checkouts = []
    for line in lines:
        # A worktree may have been removed since. This also skips the plain
        # word "edited" that older copies of this script wrote.
        if os.path.isdir(line):
            checkouts.append(line)
    return checkouts


def checkouts_to_check(session_id: str, dry_run: bool) -> list[str]:
    """Return the checkouts edited this turn; a dry run by hand has none, so it shows the project folder."""
    checkouts = read_edited_checkouts(session_id)
    if dry_run and len(checkouts) == 0:
        checkouts.append(PROJECT_FOLDER)
    return checkouts


def mark_edit_happened(session_id: str, checkout: str) -> None:
    """Write down which checkout was edited, so the Stop hook knows where to lint."""
    if checkout in read_edited_checkouts(session_id):
        return
    os.makedirs(STATE_FOLDER, exist_ok=True)
    with open(session_file_path(session_id, "edited"), "a") as marker_file:
        marker_file.write(checkout + "\n")


def read_rounds_used(session_id: str) -> int:
    """Return how many times lint errors were already sent back in this session."""
    path = session_file_path(session_id, "rounds")
    if not os.path.exists(path):
        return 0
    with open(path) as rounds_file:
        text = rounds_file.read().strip()
    if text.isdigit():
        return int(text)
    return 0


def save_rounds_used(session_id: str, rounds_used: int) -> None:
    """Record the round count for this session."""
    os.makedirs(STATE_FOLDER, exist_ok=True)
    with open(session_file_path(session_id, "rounds"), "w") as rounds_file:
        rounds_file.write(str(rounds_used))


def clear_session_state(session_id: str) -> None:
    """Forget the edit marker and the round count, after lint passes or the cap is reached."""
    for kind in ["edited", "rounds"]:
        path = session_file_path(session_id, kind)
        if os.path.exists(path):
            os.remove(path)


def format_edited_file(dry_run: bool) -> int:
    """Mark that an edit happened, then format the edited file when it is a kind the formatter handles."""
    hook_input = read_hook_input()
    session_id = hook_input.get("session_id", "no-session")
    tool_input = hook_input.get("tool_input", {})
    file_path = tool_input.get("file_path", "")
    if file_path == "":
        return 0
    checkout = find_checkout(file_path)
    if checkout == "":
        return 0
    # The file path is made full before moving, so it still points at the
    # same file. The formatter runs in the checkout so it reads the settings
    # files there.
    file_path = os.path.realpath(file_path)
    os.chdir(checkout)
    if not dry_run:
        mark_edit_happened(session_id, checkout)
    extension = os.path.splitext(file_path)[1].lower()
    if extension not in FORMATTED_EXTENSIONS:
        return 0
    # A missing formatter is reported once, by the Stop hook, rather than
    # after every edit.
    format_command = find_installed_command(FORMAT_COMMAND, checkout)
    if len(format_command) == 0:
        return 0
    command = format_command + [file_path]
    if dry_run:
        print("would run: " + " ".join(command))
        return 0
    # A formatting failure (usually a syntax error) is not reported here;
    # the linter at the Stop hook reports it with a clearer message.
    subprocess.run(command, capture_output=True, text=True)
    return 0


def decisions_before_stop(hook_input: dict, dry_run: bool) -> int:
    """Send the agent back once when an edited checkout's DECISIONS.md has an entry that does not say who confirmed it."""
    session_id = hook_input.get("session_id", "no-session")
    check_script = os.path.expanduser(DECISIONS_CHECK_SCRIPT)
    if not os.path.exists(check_script):
        return 0
    # Claude Code sets stop_hook_active when the agent is already continuing
    # because a Stop hook sent it back. Only Doug can confirm an entry, so the
    # agent is sent back one time (to mark the entry and ask him) and is then
    # allowed to stop; sending it back again would loop with no way out.
    if hook_input.get("stop_hook_active"):
        return 0
    exit_code = 0
    # Same as the linter: a turn that edited nothing wrote no entry.
    for checkout in checkouts_to_check(session_id, dry_run):
        decisions_path = os.path.join(checkout, DECISIONS_FILE)
        if not os.path.exists(decisions_path):
            continue
        # -I keeps Python from loading code out of the project folder.
        command = [sys.executable, "-I", check_script, "--file", decisions_path]
        if dry_run:
            print("would run: " + " ".join(command))
            continue
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            print("DECISIONS.md has an entry that is not confirmed. Before finishing:", file=sys.stderr)
            print(result.stdout + result.stderr, file=sys.stderr)
            exit_code = EXIT_SEND_BACK_TO_AGENT
    return exit_code


def find_missing_tools(checkout: str) -> list[str]:
    """Return the formatter and linter programs that are set but not installed for a checkout."""
    missing_tools = []
    for command in [FORMAT_COMMAND, LINT_COMMAND]:
        # An empty command means the project chose to skip that check.
        if len(command) > 0 and len(find_installed_command(command, checkout)) == 0:
            missing_tools.append(command[0])
    return missing_tools


def show_message_to_doug(message: str) -> None:
    """Show a line to the person at the keyboard; Claude Code reads "systemMessage" from the output."""
    print(json.dumps({"systemMessage": message}))


def lint_checkouts(checkouts: list[str], dry_run: bool) -> dict:
    """Run the linter in each checkout; return whether any failed, what they printed, and warnings for Doug."""
    lint_failed = False
    lint_output = ""
    warnings = []
    for checkout in checkouts:
        # The linter runs in the checkout so it reads the settings files there.
        os.chdir(checkout)
        missing_tools = find_missing_tools(checkout)
        if len(missing_tools) > 0:
            tool_names = ", ".join(missing_tools)
            warnings.append("Checks skipped in " + checkout + ": " + tool_names + " not found. Run the Install command from AGENTS.md there.")
        lint_command = find_installed_command(LINT_COMMAND, checkout)
        if len(lint_command) == 0:
            continue
        if dry_run:
            print("would run in " + checkout + ": " + " ".join(lint_command))
            continue
        result = subprocess.run(lint_command, capture_output=True, text=True)
        # The exit code decides, not the output: a linter that crashes can
        # fail without printing anything.
        if result.returncode != 0:
            lint_failed = True
            lint_output = lint_output + "In " + checkout + ":\n" + result.stdout + result.stderr
    return {"failed": lint_failed, "output": lint_output, "warnings": warnings}


def lint_before_stop(hook_input: dict, dry_run: bool) -> int:
    """Lint each edited checkout; hand errors back until MAX_FIX_ROUNDS is reached."""
    session_id = hook_input.get("session_id", "no-session")
    # A turn that only answered a question edited nothing, so there is
    # nothing new to lint; old errors in the repo do not hold it up.
    checkouts = checkouts_to_check(session_id, dry_run)
    lint_result = lint_checkouts(checkouts, dry_run)
    if dry_run:
        return 0

    lint_failed = lint_result["failed"]
    warnings = lint_result["warnings"]
    rounds_used = read_rounds_used(session_id)
    if lint_failed and rounds_used < MAX_FIX_ROUNDS:
        round_number = rounds_used + 1
        save_rounds_used(session_id, round_number)
        header = "Lint failed (fix round " + str(round_number) + " of " + str(MAX_FIX_ROUNDS) + "). Fix these before finishing:"
        print(header, file=sys.stderr)
        print(lint_result["output"], file=sys.stderr)
        return EXIT_SEND_BACK_TO_AGENT

    # Either lint passed or the rounds are used up. Forget this edit, so the
    # next lint happens only after the next edit, and let the agent finish.
    clear_session_state(session_id)
    if lint_failed:
        warnings.append("Lint still fails after " + str(MAX_FIX_ROUNDS) + " fix rounds; the agent stopped retrying. Run the Lint command from AGENTS.md to see what is left.")
    if len(warnings) > 0:
        show_message_to_doug(" ".join(warnings))
    return 0


def main() -> int:
    """Read the flags and run the chosen check."""
    arguments = sys.argv[1:]
    if "--help" in arguments or len(arguments) == 0:
        print(HELP_TEXT)
        return 0
    dry_run = "--dry-run" in arguments
    if "--format-edited-file" in arguments:
        return format_edited_file(dry_run)
    if "--lint-before-stop" in arguments:
        # The hook's JSON can be read from stdin only once, so it is read
        # here and handed to both checks. The decisions check goes first
        # because a passing lint clears the "edited" marker it also reads.
        hook_input = read_hook_input()
        decisions_result = decisions_before_stop(hook_input, dry_run)
        if decisions_result != 0:
            return decisions_result
        return lint_before_stop(hook_input, dry_run)
    print("Unknown flag. Try --help. (Retrying the same command will not help.)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

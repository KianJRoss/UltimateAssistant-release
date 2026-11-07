"""Talk to the assistant from a terminal (any terminal, including VS Code's).

    ua                     interactive chat, continuing this device's terminal conversation
    ua "message"           one turn; the reply goes to stdout, progress to stderr
    echo text | ua         the piped text is the message
    ua --new ...           start a fresh conversation
    ua --list              recent conversations

It takes the same path as the ACP editors (acp_agent.py): Herald's relay to the
main node, so it is the one assistant with the same memory and conversations.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from pathlib import Path

import httpx

from .acp_agent import AssistantError, MainNode, _main_url

DIM, RESET = "\033[2m", "\033[0m"


def state_file() -> Path:
    from .settings import settings
    return Path(os.environ["ULTIMATE_ASSISTANT_TERMINAL_STATE"]) if os.environ.get("ULTIMATE_ASSISTANT_TERMINAL_STATE") else settings.user_data_dir / "terminal-conversation"


def last_conversation() -> str | None:
    try:
        return state_file().read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def remember(conversation_id: str) -> None:
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(conversation_id, encoding="utf-8")


def interface_text(cwd: str, env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    where = "VS Code's integrated terminal" if env.get("TERM_PROGRAM") == "vscode" else "a terminal"
    return (f"The user is talking to you from {where} on this device, through the `ua` command. "
            f"Its working folder is: {cwd}\n"
            "Replies are shown as plain text in the terminal: keep formatting simple.")


class Turn:
    """One message to the main node; follows objective switches to the new conversation."""

    def __init__(self, main: MainNode, conversation_id: str, out=None, err=None, color: bool = False) -> None:
        self.main, self.conversation_id = main, conversation_id
        self.out, self.err = out or sys.stdout, err or sys.stderr
        self.color = color

    def note(self, text: str) -> None:
        self.err.write(f"{DIM}{text}{RESET}\n" if self.color else text + "\n")
        self.err.flush()

    async def send(self, message: str, cwd: str) -> str:
        reply = ""
        async for kind, data in self.main.chat(self.conversation_id, message, interface_text(cwd)):
            if kind == "conversation":
                self.conversation_id = data["conversation_id"]
                self.note(("New conversation" if data.get("kind") == "new"
                           else f"Back to: {data.get('title') or 'an earlier conversation'}")
                          + f" ({data.get('reason') or 'objective changed'})")
            elif kind == "ack" and data.get("text"):
                self.note(str(data["text"]))
            elif kind == "progress" and data.get("label"):
                self.note(str(data["label"]))
            elif kind == "complete":
                reply = str(data.get("reply") or "")
                break
            elif kind == "error":
                raise AssistantError(f"The assistant could not finish this: {data}")
        else:
            raise AssistantError("The assistant stopped without a reply.")
        self.out.write(reply.rstrip() + "\n")
        self.out.flush()
        return reply


async def list_conversations(main: MainNode, out=None) -> None:
    out = out or sys.stdout
    for row in list(reversed(await main.conversations()))[:20]:
        out.write(f"{row['id']}  {row.get('last_at') or '':<25}  {row.get('title') or 'Conversation'}\n")


async def interactive(turn: Turn, cwd: str) -> None:
    turn.note("Ultimate Assistant. Ctrl+D to leave, /new for a fresh conversation.")
    loop = asyncio.get_running_loop()
    while True:
        try:
            line = await loop.run_in_executor(None, input, "you> ")
        except EOFError:
            print()
            return
        line = line.strip()
        if not line:
            continue
        if line == "/new":
            turn.conversation_id = str(uuid.uuid4())
            remember(turn.conversation_id)
            turn.note("Started a new conversation.")
            continue
        try:
            await turn.send(line, cwd)
        except (AssistantError, httpx.HTTPError) as exc:
            turn.note(str(exc) or "Could not reach the assistant.")
        remember(turn.conversation_id)


async def _run(args: argparse.Namespace) -> int:
    from .node_link import load_router_key
    load_router_key()
    main = MainNode(_main_url(args.main), os.environ.get("HERALD_API_KEY"))
    main.agent = args.agent
    if args.list:
        await list_conversations(main)
        return 0
    conversation = args.conversation or (None if args.new else last_conversation()) or str(uuid.uuid4())
    remember(conversation)
    turn = Turn(main, conversation, color=sys.stderr.isatty())
    cwd = os.getcwd()
    message = " ".join(args.message).strip()
    if not message and not sys.stdin.isatty():
        message = sys.stdin.read().strip()
    if not message:
        await interactive(turn, cwd)
        return 0
    try:
        await turn.send(message, cwd)
    except (AssistantError, httpx.HTTPError) as exc:
        turn.note(str(exc) or "Could not reach the assistant.")
        return 1
    finally:
        remember(turn.conversation_id)
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ua", description="Talk to Ultimate Assistant from a terminal")
    parser.add_argument("message", nargs="*", help="one message to send (omit for interactive chat)")
    parser.add_argument("--new", action="store_true", help="start a fresh conversation")
    parser.add_argument("--conversation", help="continue this conversation id")
    parser.add_argument("--list", action="store_true", help="list recent conversations")
    parser.add_argument("--agent", help="use this named assistant agent for every turn")
    parser.add_argument("--main", help="the main node's API (default: <HERALD_URL>/nodes/main/http)")
    args = parser.parse_args(argv)
    try:
        sys.exit(asyncio.run(_run(args)))
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()

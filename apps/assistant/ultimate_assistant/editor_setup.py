"""Make the assistant available in editors and terminals on this device.

Zed and JetBrains IDEs (AI Assistant) run ACP agents listed in a JSON file;
both get one entry, "Ultimate Assistant", that runs a launcher for acp_agent.
Terminals (any, including VS Code's) get a `ua` command on PATH. The
launchers carry only this device's Python, app path and Herald URL; the
router key stays in Herald's own .env (see node_link.load_router_key).

    python -m ultimate_assistant.editor_setup           # set up Zed, JetBrains and `ua`
    python -m ultimate_assistant.editor_setup --remove  # take them out again

Zed's settings file allows comments. One that has them is edited as text so
the comments survive; anything this cannot place safely is reported with the
entry to paste by hand instead of rewriting the user's file.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from pathlib import Path

AGENT_NAME = "Ultimate Assistant"


def zed_settings(home: Path) -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", home / "AppData" / "Roaming")) / "Zed" / "settings.json"
    return (Path(base) if base else home / ".config") / "zed" / "settings.json"


def jetbrains_settings(home: Path) -> Path:
    return home / ".jetbrains" / "acp.json"


def launcher_dir() -> Path:
    from .settings import settings
    return settings.user_settings_file.parent / "launchers"


def write_launchers(directory: Path, python: str, app: str, herald_url: str) -> dict[str, Path]:
    """`acp` starts the ACP interface, `ua` the terminal chat."""
    directory.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, module in (("acp", "ultimate_assistant.acp_agent"), ("ua", "ultimate_assistant.terminal_chat")):
        if os.name == "nt":
            path = directory / ("ua.cmd" if name == "ua" else f"ultimate-assistant-{name}.cmd")
            path.write_text("@echo off\r\n"
                            f'set "PYTHONPATH={app}"\r\n'
                            f'set "HERALD_URL={herald_url}"\r\n'
                            f'"{python}" -m {module} %*\r\n', encoding="utf-8")
        else:
            path = directory / f"ultimate-assistant-{name}"
            path.write_text("#!/bin/sh\n"
                            f"export PYTHONPATH={shlex.quote(app)}\n"
                            f"export HERALD_URL={shlex.quote(herald_url)}\n"
                            f"exec {shlex.quote(python)} -m {module} \"$@\"\n", encoding="utf-8")
            path.chmod(0o755)
        made[name] = path
    return made


def strip_jsonc(text: str) -> str:
    """JSON with comments and trailing commas -> plain JSON (strings untouched)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            i = text.find("\n", i)
            i = n if i < 0 else i
        elif text.startswith("/*", i):
            i = text.find("*/", i + 2)
            i = n if i < 0 else i + 2
        else:
            out.append(c)
            i += 1
    plain = "".join(out)
    out, i = [], 0
    while i < len(plain):
        if plain[i] == '"':
            j = i + 1
            while j < len(plain) and plain[j] != '"':
                j += 2 if plain[j] == "\\" else 1
            out.append(plain[i:j + 1]); i = j + 1
        elif plain[i] == ',':
            j = i + 1
            while j < len(plain) and plain[j].isspace(): j += 1
            if j == len(plain) or plain[j] not in '}]': out.append(',')
            i += 1
        else:
            out.append(plain[i]); i += 1
    return "".join(out)


def agent_entry(launcher: Path, zed: bool) -> dict:
    entry = {"command": str(launcher), "args": [], "env": {}}
    return {"type": "custom", **entry} if zed else entry


def register(path: Path, launcher: Path, zed: bool) -> str:
    """Add or update this agent in an editor's JSON file; returns what happened."""
    entry = agent_entry(launcher, zed)
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"agent_servers": {AGENT_NAME: entry}}, indent=2) + "\n", encoding="utf-8")
        return f"created {path}"
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict):
        servers = data.setdefault("agent_servers", {})
        if servers.get(AGENT_NAME) == entry:
            return f"already set up in {path}"
        servers[AGENT_NAME] = entry
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return f"updated {path}"
    try:
        data = json.loads(strip_jsonc(text))
    except ValueError:
        return manual(path, entry, "it is not valid JSON")
    servers = data.get("agent_servers")
    if servers is not None and AGENT_NAME in servers:
        if servers[AGENT_NAME] == entry:
            return f"already set up in {path}"
        return manual(path, entry, "it has comments and an older entry for this agent")
    snippet = json.dumps(entry)
    if servers is None:
        match = re.match(r"\s*(?://[^\n]*\n\s*|/\*.*?\*/\s*)*\{", text, re.S)
        if not match:
            return manual(path, entry, "its layout was not recognised")
        insert = f'\n  "agent_servers": {{ {json.dumps(AGENT_NAME)}: {snippet} }},'
    else:
        match = re.search(r'"agent_servers"\s*:\s*\{', text)
        if not match:
            return manual(path, entry, "its layout was not recognised")
        insert = f"\n    {json.dumps(AGENT_NAME)}: {snippet},"
    new = text[:match.end()] + insert + text[match.end():]
    try:
        json.loads(strip_jsonc(new))
    except ValueError:
        return manual(path, entry, "the edit would not have been valid")
    path.write_text(new, encoding="utf-8")
    return f"updated {path} (comments kept)"


def manual(path: Path, entry: dict, why: str) -> str:
    return (f"could not edit {path} ({why}); add this under \"agent_servers\" by hand:\n"
            f"    {json.dumps(AGENT_NAME)}: {json.dumps(entry)}")


def unregister(path: Path) -> str:
    if not path.exists():
        return f"nothing to remove in {path}"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return f"remove the {AGENT_NAME!r} entry from {path} by hand (the file has comments)"
    servers = data.get("agent_servers") or {}
    if AGENT_NAME not in servers:
        return f"nothing to remove in {path}"
    del servers[AGENT_NAME]
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return f"removed from {path}"


def link_ua(launcher: Path, home: Path) -> str:
    if os.name == "nt":
        return f"terminal command: {launcher} (add its folder to PATH to type `ua`)"
    target = home / ".local" / "bin" / "ua"
    if target.exists() or target.is_symlink():
        if target.is_symlink() and target.resolve() == launcher.resolve():
            return f"`ua` already on PATH ({target})"
        if not target.is_symlink():
            return f"{target} exists and is not ours; run {launcher} directly"
        target.unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(launcher)
    return f"`ua` linked at {target}"


def setup(home: Path, directory: Path, python: str, app: str, herald_url: str) -> list[str]:
    launchers = write_launchers(directory, python, app, herald_url)
    return [
        "Zed: " + register(zed_settings(home), launchers["acp"], zed=True),
        "JetBrains: " + register(jetbrains_settings(home), launchers["acp"], zed=False),
        "Terminal: " + link_ua(launchers["ua"], home),
    ]


def remove(home: Path) -> list[str]:
    lines = ["Zed: " + unregister(zed_settings(home)), "JetBrains: " + unregister(jetbrains_settings(home))]
    target = home / ".local" / "bin" / "ua"
    if target.is_symlink() and "ultimate-assistant-ua" in os.readlink(target):
        target.unlink()
        lines.append(f"Terminal: removed {target}")
    return lines


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Set up the assistant in Zed, JetBrains IDEs and terminals")
    parser.add_argument("--remove", action="store_true", help="remove what setup added")
    args = parser.parse_args(argv)
    home = Path.home()
    if args.remove:
        lines = remove(home)
    else:
        from .settings import settings
        app = str(Path(__file__).resolve().parent.parent)
        lines = setup(home, launcher_dir(), os.path.normpath(sys.executable), app, settings.herald_url.rstrip("/"))
    print("\n".join(lines))


if __name__ == "__main__":
    main()

"""What the pages show of the example model, read as the site is built."""

from pathlib import Path

import yaml

EXAMPLE = Path(__file__).parents[1] / "examples" / "mount_isa"
FREIGHT = EXAMPLE / "freight"
COLORS = ("#257de0", "#f47230", "#00b894")  # as charts.js


def settings() -> dict:
    """The settings of the example"""
    return yaml.safe_load((FREIGHT / "settings.yml").read_text(encoding="utf-8"))


def code(name: str, language: str = "yaml") -> None:
    """Print a file of the example, by its path in the project, as a code block"""
    print(f"```{language}\n{(EXAMPLE / name).read_text(encoding='utf-8').rstrip()}\n```")


def excerpt(name: str, key: str) -> None:
    """Print a section of a YAML file of the example"""
    section = yaml.safe_load((EXAMPLE / name).read_text(encoding="utf-8"))[key]
    print(f"```yaml\n{yaml.safe_dump({key: section}, sort_keys=False).rstrip()}\n```")


def section(part: str, name: str) -> None:
    """Print a class or segment of the example's settings, as its file has it"""
    lines = (FREIGHT / "settings.yml").read_text(encoding="utf-8").splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(f"  {name}:"))
    last = next((i for i in range(first + 1, len(lines)) if not lines[i].startswith("    ")), len(lines))
    print("\n".join(["```yaml", f"{part}:", *lines[first:last], "```"]))

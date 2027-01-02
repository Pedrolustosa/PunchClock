import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "punch_clock"

COMMAND_FILES = frozenset(
    {
        SOURCE_ROOT / "maintenance" / "__main__.py",
        SOURCE_ROOT / "core" / "demo_seed.py",
    }
)


def print_calls(path: Path) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def test_only_the_commands_print() -> None:
    found = {
        path.relative_to(SOURCE_ROOT).as_posix(): lines
        for path in sorted(SOURCE_ROOT.rglob("*.py"))
        if path not in COMMAND_FILES and (lines := print_calls(path))
    }

    assert found == {}


def test_the_commands_are_still_there() -> None:
    assert all(path.is_file() for path in COMMAND_FILES)

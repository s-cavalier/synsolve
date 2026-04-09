from __future__ import annotations

import importlib.util
import os
import sysconfig


def _load_stdlib_ast():
    stdlib_dir = sysconfig.get_paths()["stdlib"]
    ast_path = os.path.join(stdlib_dir, "ast.py")
    spec = importlib.util.spec_from_file_location("_stdlib_ast", ast_path)
    if spec is None or spec.loader is None:
        raise ImportError("Could not load Python stdlib ast module")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_stdlib_ast = _load_stdlib_ast()

for _name in dir(_stdlib_ast):
    if _name.startswith("__") and _name not in {"__all__", "__doc__"}:
        continue
    globals().setdefault(_name, getattr(_stdlib_ast, _name))

from dataclasses import dataclass, field


INDENT = "  "


def _format_text(value: str, limit: int = 60) -> str:
    escaped = value.encode("unicode_escape").decode("ascii")
    if len(escaped) > limit:
        escaped = escaped[: limit - 3] + "..."
    return f'"{escaped}"'


def _render_tree(node: "Node", prefix: str = "", is_last: bool = True) -> list[str]:
    connector = "`-- " if is_last else "|-- "
    lines = [f"{prefix}{connector}{node.label()}"]
    children = node.tree_children()
    child_prefix = prefix + ("    " if is_last else "|   ")

    for index, child in enumerate(children):
        lines.extend(
            _render_tree(
                child,
                prefix=child_prefix,
                is_last=index == len(children) - 1,
            )
        )

    return lines


@dataclass(slots=True, repr=False)
class Location:
    line: int
    col: int

    def __str__(self) -> str:
        return f"{self.line}:{self.col}"


class Node:
    position: Location | None

    def label(self) -> str:
        raise NotImplementedError

    def tree_children(self) -> list["Node"]:
        return []

    def pretty(self, indent: int = 0) -> str:
        lines = [self.label()]
        children = self.tree_children()
        for index, child in enumerate(children):
            lines.extend(_render_tree(child, is_last=index == len(children) - 1))
        return "\n".join(lines)

    def __repr__(self) -> str:
        return self.pretty()

    def __str__(self) -> str:
        return self.pretty()


@dataclass(slots=True, repr=False)
class Text(Node):
    value: str
    position: Location | None = None

    def label(self) -> str:
        return f"TEXT {_format_text(self.value)}"


@dataclass(slots=True, repr=False)
class RawText(Node):
    value: str
    position: Location | None = None

    def label(self) -> str:
        return f"RAW_TEXT {_format_text(self.value)}"


@dataclass(slots=True, repr=False)
class Group(Node):
    kind: str
    children: list[Node] = field(default_factory=list)
    position: Location | None = None

    def label(self) -> str:
        return "{}" if self.kind == "brace" else "[]"

    def tree_children(self) -> list[Node]:
        return self.children


@dataclass(slots=True, repr=False)
class Command(Node):
    name: str
    arguments: list[Group] = field(default_factory=list)
    position: Location | None = None

    def label(self) -> str:
        return self.name

    def tree_children(self) -> list[Node]:
        return self.arguments


@dataclass(slots=True, repr=False)
class Environment(Node):
    name: str
    arguments: list[Group] = field(default_factory=list)
    children: list[Node] = field(default_factory=list)
    position: Location | None = None

    def label(self) -> str:
        return f"\\begin{{{self.name}}}"

    def tree_children(self) -> list[Node]:
        return [*self.arguments, *self.children]


@dataclass(slots=True, repr=False)
class Document(Node):
    children: list[Node] = field(default_factory=list)
    position: Location | None = None

    def label(self) -> str:
        return "<document>"

    def tree_children(self) -> list[Node]:
        return self.children


__all__ = list(getattr(_stdlib_ast, "__all__", [])) + [
    "Location",
    "Node",
    "Text",
    "RawText",
    "Group",
    "Command",
    "Environment",
    "Document",
]

from __future__ import annotations

from ast import Command, Document, Environment, Group, Node, RawText, Text


class LatexFormatter:
    GROUP_DELIMITERS = {
        "brace": ("{", "}"),
        "bracket": ("[", "]"),
    }

    def format(self, node: Node) -> str:
        if isinstance(node, Document):
            return "".join(self.format(child) for child in node.children)

        if isinstance(node, Text):
            return node.value

        if isinstance(node, RawText):
            return node.value

        if isinstance(node, Group):
            opener, closer = self.GROUP_DELIMITERS[node.kind]
            return f"{opener}{''.join(self.format(child) for child in node.children)}{closer}"

        if isinstance(node, Command):
            arguments = "".join(self.format(argument) for argument in node.arguments)
            return f"{node.name}{arguments}"

        if isinstance(node, Environment):
            arguments = "".join(self.format(argument) for argument in node.arguments)
            children = "".join(self.format(child) for child in node.children)
            return f"\\begin{{{node.name}}}{arguments}{children}\\end{{{node.name}}}"

        raise TypeError(f"Unsupported node type {type(node).__name__}")


def format_latex(node: Node) -> str:
    return LatexFormatter().format(node)

from __future__ import annotations

import re

from ast import Command, Document, Environment, Group, Location, RawText, Text
from lexer import Lexer


class ParseError(SyntaxError):
    pass


class Parser:
    GROUP_OPENERS = {"LBRACE": ("RBRACE", "brace"), "LBRACKET": ("RBRACKET", "bracket")}
    TEXT_TOKENS = {"TEXT", "WHITESPACE"}

    def __init__(self, tokens):
        self.tokens = list(tokens)
        self.index = 0

    @classmethod
    def from_file(cls, path: str) -> "Parser":
        with Lexer(path) as lexer:
            return cls(lexer)

    def parse(self) -> Document:
        children = self._parse_until()
        return Document(children=children, position=self._position_from_index(0))

    def _parse_until(self, stop_type: str | None = None, stop_env: str | None = None):
        children = []
        while True:
            token = self.current()
            if token is None:
                if stop_type is not None:
                    self._error_at_index(
                        self.index - 1,
                        f"Expected {stop_type} before end of file",
                    )
                return children

            if stop_type is not None and token.type == stop_type:
                if stop_type != "ENV_END":
                    return children

                env_name = self._environment_name(token.value)
                if env_name == stop_env:
                    return children
                self._error(token, f"Mismatched environment end {token.value!r}")

            if token.type in {"RBRACE", "RBRACKET", "ENV_END"}:
                self._error(token, f"Unexpected closing token {token.value!r}")

            children.append(self._parse_node())

    def _parse_node(self):
        token = self.current()
        if token is None:
            self._error_at_index(self.index - 1, "Unexpected end of file")

        if token.type in self.TEXT_TOKENS:
            return self._parse_text()
        if token.type == "RAW_TEXT":
            self.advance()
            return RawText(value=token.value, position=self._location(token))
        if token.type == "COMMAND":
            return self._parse_command()
        if token.type == "ENV_BEGIN":
            return self._parse_environment()
        if token.type in self.GROUP_OPENERS:
            return self._parse_group()

        self._error(token, f"Unexpected token {token.type}")

    def _parse_text(self) -> Text:
        token = self.current()
        pieces = []
        while self.current() is not None and self.current().type in self.TEXT_TOKENS:
            pieces.append(self.advance().value)
        return Text(value="".join(pieces), position=self._location(token))

    def _parse_command(self) -> Command:
        token = self.expect("COMMAND")
        arguments = self._parse_argument_groups()
        return Command(name=token.value, arguments=arguments, position=self._location(token))

    def _parse_environment(self) -> Environment:
        token = self.expect("ENV_BEGIN")
        name = self._environment_name(token.value)
        arguments = self._parse_argument_groups()
        children = self._parse_until(stop_type="ENV_END", stop_env=name)
        self.expect("ENV_END", value=f"\\end{{{name}}}")
        return Environment(
            name=name,
            arguments=arguments,
            children=children,
            position=self._location(token),
        )

    def _parse_group(self) -> Group:
        opener = self.advance()
        closer_type, kind = self.GROUP_OPENERS[opener.type]
        children = self._parse_until(stop_type=closer_type)
        self.expect(closer_type)
        return Group(kind=kind, children=children, position=self._location(opener))

    def _parse_argument_groups(self):
        arguments = []
        while self._argument_starts_here():
            if self.current().type == "WHITESPACE":
                self.advance()
            arguments.append(self._parse_group())
        return arguments

    def _argument_starts_here(self) -> bool:
        token = self.current()
        if token is None:
            return False
        if token.type in self.GROUP_OPENERS:
            return True
        if token.type != "WHITESPACE":
            return False

        next_token = self.peek_non_whitespace()
        return next_token is not None and next_token.type in self.GROUP_OPENERS

    def current(self):
        if self.index >= len(self.tokens):
            return None
        return self.tokens[self.index]

    def advance(self):
        token = self.current()
        if token is None:
            self._error_at_index(self.index - 1, "Unexpected end of file")
        self.index += 1
        return token

    def expect(self, token_type: str, value: str | None = None):
        token = self.current()
        if token is None:
            wanted = value if value is not None else token_type
            self._error_at_index(self.index - 1, f"Expected {wanted} before end of file")
        if token.type != token_type:
            self._error(token, f"Expected {token_type}, got {token.type}")
        if value is not None and token.value != value:
            self._error(token, f"Expected {value!r}, got {token.value!r}")
        self.index += 1
        return token

    def peek_non_whitespace(self):
        lookahead = self.index
        while lookahead < len(self.tokens) and self.tokens[lookahead].type == "WHITESPACE":
            lookahead += 1
        if lookahead >= len(self.tokens):
            return None
        return self.tokens[lookahead]

    def _environment_name(self, token_value: str) -> str:
        match = re.match(r"\\(?:begin|end)\{([A-Za-z]+)\}", token_value)
        if match is None:
            raise ParseError(f"Malformed environment token {token_value!r}")
        return match.group(1)

    def _location(self, token) -> Location:
        return Location(line=token.line, col=token.col)

    def _position_from_index(self, index: int) -> Location | None:
        if not self.tokens:
            return None
        index = max(0, min(index, len(self.tokens) - 1))
        token = self.tokens[index]
        return self._location(token)

    def _error(self, token, message: str):
        raise ParseError(f"{message} at line {token.line}, column {token.col}")

    def _error_at_index(self, index: int, message: str):
        location = self._position_from_index(index)
        if location is None:
            raise ParseError(message)
        raise ParseError(f"{message} at line {location.line}, column {location.col}")

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from typing import Callable

from ast import Command, Document, Environment, Group, Node


class RuleError(RuntimeError):
    pass


class UnknownRuleError(RuleError):
    pass


class InvalidRewriteError(RuleError):
    pass


@dataclass(slots=True, frozen=True)
class RuleStep:
    name: str
    changes: int


@dataclass(slots=True, frozen=True)
class RuleRun:
    target: str
    tree: Document
    changes: int
    steps: tuple[RuleStep, ...]


@dataclass(slots=True, frozen=True)
class RuleSet:
    name: str
    rule_names: tuple[str, ...]
    description: str = ""


class Rule(ABC):
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description

    @abstractmethod
    def transform(self, node: Node) -> Node | None:
        raise NotImplementedError


class FunctionRule(Rule):
    def __init__(self, name: str, description: str, fn: Callable[[Node], Node | None]):
        super().__init__(name=name, description=description)
        self._fn = fn

    def transform(self, node: Node) -> Node | None:
        return self._fn(node)


class RenameCommandRule(Rule):
    def __init__(
        self,
        source_name: str,
        target_name: str,
        *,
        name: str | None = None,
        description: str = "",
    ):
        super().__init__(
            name=name or f"rename_{source_name}_to_{target_name}",
            description=description or f"Rename {source_name} commands to {target_name}.",
        )
        self.source_name = source_name
        self.target_name = target_name

    def transform(self, node: Node) -> Node | None:
        if isinstance(node, Command) and node.name == self.source_name:
            return replace(node, name=self.target_name)
        return None


def rule(name: str, description: str = ""):
    def decorator(fn: Callable[[Node], Node | None]) -> FunctionRule:
        return FunctionRule(name=name, description=description, fn=fn)

    return decorator


class TreeRewriter:
    def __init__(self, rule: Rule):
        self.rule = rule
        self.changes = 0

    def apply(self, tree: Document) -> RuleRun:
        updated = self._rewrite_node(tree)
        if not isinstance(updated, Document):
            raise InvalidRewriteError(
                f"Rule {self.rule.name!r} rewrote the document root into {type(updated).__name__}"
            )

        return RuleRun(
            target=self.rule.name,
            tree=updated,
            changes=self.changes,
            steps=(RuleStep(self.rule.name, self.changes),),
        )

    def _rewrite_node(self, node: Node) -> Node:
        rewritten = self._rewrite_children(node)
        transformed = self.rule.transform(rewritten)
        if transformed is None:
            return rewritten

        self.changes += 1
        return transformed

    def _rewrite_children(self, node: Node) -> Node:
        if isinstance(node, Document):
            return replace(node, children=[self._rewrite_node(child) for child in node.children])

        if isinstance(node, Group):
            return replace(node, children=[self._rewrite_node(child) for child in node.children])

        if isinstance(node, Command):
            return replace(
                node,
                arguments=[self._rewrite_group(argument, owner=node.name) for argument in node.arguments],
            )

        if isinstance(node, Environment):
            return replace(
                node,
                arguments=[self._rewrite_group(argument, owner=f"\\begin{{{node.name}}}") for argument in node.arguments],
                children=[self._rewrite_node(child) for child in node.children],
            )

        return node

    def _rewrite_group(self, group: Group, owner: str) -> Group:
        rewritten = self._rewrite_node(group)
        if not isinstance(rewritten, Group):
            raise InvalidRewriteError(
                f"Rule {self.rule.name!r} rewrote an argument of {owner} into {type(rewritten).__name__}"
            )
        return rewritten


class RuleBook:
    def __init__(self):
        self._rules: dict[str, Rule] = {}
        self._rule_sets: dict[str, RuleSet] = {}

    def register_rule(self, rule: Rule) -> None:
        if rule.name in self._rules or rule.name in self._rule_sets:
            raise RuleError(f"Duplicate rule name {rule.name!r}")
        self._rules[rule.name] = rule

    def register_ruleset(
        self,
        name: str,
        rule_names: list[str] | tuple[str, ...],
        *,
        description: str = "",
    ) -> None:
        if name in self._rules or name in self._rule_sets:
            raise RuleError(f"Duplicate ruleset name {name!r}")

        missing = [rule_name for rule_name in rule_names if rule_name not in self._rules]
        if missing:
            missing_list = ", ".join(sorted(missing))
            raise UnknownRuleError(f"Ruleset {name!r} references unknown rules: {missing_list}")

        self._rule_sets[name] = RuleSet(
            name=name,
            rule_names=tuple(rule_names),
            description=description,
        )

    def rules(self) -> tuple[Rule, ...]:
        return tuple(self._rules.values())

    def rule_sets(self) -> tuple[RuleSet, ...]:
        return tuple(self._rule_sets.values())

    def has_target(self, name: str) -> bool:
        return name in self._rules or name in self._rule_sets

    def apply(self, tree: Document, target: str) -> RuleRun:
        if target in self._rules:
            return TreeRewriter(self._rules[target]).apply(tree)

        if target in self._rule_sets:
            return self._apply_ruleset(tree, self._rule_sets[target])

        raise UnknownRuleError(f"Unknown rule or ruleset {target!r}")

    def _apply_ruleset(self, tree: Document, rule_set: RuleSet) -> RuleRun:
        current = tree
        steps: list[RuleStep] = []
        total_changes = 0

        for rule_name in rule_set.rule_names:
            result = TreeRewriter(self._rules[rule_name]).apply(current)
            current = result.tree
            total_changes += result.changes
            steps.extend(result.steps)

        return RuleRun(
            target=rule_set.name,
            tree=current,
            changes=total_changes,
            steps=tuple(steps),
        )


@rule(
    name="code_to_texttt",
    description="Rewrite \\code{...} commands as \\texttt{...}.",
)
def code_to_texttt_rule(node: Node) -> Node | None:
    if isinstance(node, Command) and node.name == "\\code":
        return replace(node, name="\\texttt")
    return None


@rule(
    name="solution_to_environment",
    description="Rewrite \\solution{...} into \\begin{Solution}...\\end{Solution}.",
)
def solution_to_environment_rule(node: Node) -> Node | None:
    if not isinstance(node, Command) or node.name != "\\solution":
        return None

    if not node.arguments:
        return Environment(name="Solution", position=node.position)

    body = node.arguments[0]
    if body.kind != "brace":
        return None

    return Environment(
        name="Solution",
        children=body.children,
        position=node.position,
    )


def build_default_rulebook() -> RuleBook:
    rulebook = RuleBook()
    rulebook.register_rule(code_to_texttt_rule)
    rulebook.register_rule(solution_to_environment_rule)
    rulebook.register_ruleset(
        "default",
        ("code_to_texttt",),
        description="Default transformation pipeline.",
    )
    return rulebook

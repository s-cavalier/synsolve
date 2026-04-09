from __future__ import annotations

import shlex
import sys

from fmt import format_latex
from parser import Parser
from rules import InvalidRewriteError, RuleBook, RuleRun, UnknownRuleError, build_default_rulebook


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python main.py <file>", file=sys.stderr)
        return 1

    original_tree = Parser.from_file(args[0]).parse()
    current_tree = original_tree
    rulebook = build_default_rulebook()

    print(current_tree)
    print('Type "help" for commands.')

    prompt = "synsolve> " if sys.stdin.isatty() else ""

    while True:
        try:
            line = input(prompt)
        except EOFError:
            if sys.stdin.isatty():
                print()
            return 0
        except KeyboardInterrupt:
            print()
            continue

        line = line.strip()
        if not line:
            continue

        try:
            parts = shlex.split(line)
        except ValueError as exc:
            print(f"input error: {exc}")
            continue

        command = parts[0]
        arguments = parts[1:]

        if command in {"quit", "exit"}:
            return 0
        if command == "help":
            print_help()
            continue
        if command in {"show", "tree"}:
            print(current_tree)
            continue
        if command == "rules":
            print_rules(rulebook)
            continue
        if command in {"sets", "rulesets"}:
            print_rule_sets(rulebook)
            continue
        if command in {"latex", "source"}:
            print(format_latex(current_tree))
            continue
        if command == "reset":
            current_tree = original_tree
            print("tree reset")
            print(current_tree)
            continue
        if command == "apply":
            if len(arguments) != 1:
                print("usage: apply <rule-or-ruleset>")
                continue

            target = arguments[0]
            try:
                result = rulebook.apply(current_tree, target)
            except (InvalidRewriteError, UnknownRuleError) as exc:
                print(exc)
                continue

            current_tree = result.tree
            print_run_summary(result)
            print(current_tree)
            continue
        if command == "compile":
            if len(arguments) != 1:
                print("usage: compile <output-file>")
                continue

            output_path = arguments[0]
            try:
                with open(output_path, "w") as handle:
                    handle.write(format_latex(current_tree))
            except OSError as exc:
                print(f"write error: {exc}")
                continue

            print(f"wrote {output_path}")
            continue

        print(f"unknown command {command!r}")
        print('type "help" for commands')

    return 0


def print_help() -> None:
    print("Commands:")
    print("  show               print the current tree")
    print("  rules              list available rules")
    print("  sets               list available rulesets")
    print("  apply <name>       apply a rule or ruleset")
    print("  latex              print the current tree as LaTeX")
    print("  compile <path>     write the current tree as LaTeX")
    print("  reset              restore the original parsed tree")
    print("  quit               exit the program")


def print_rules(rulebook: RuleBook) -> None:
    print("Rules:")
    for rule in rulebook.rules():
        description = rule.description or "(no description)"
        print(f"  {rule.name}: {description}")


def print_rule_sets(rulebook: RuleBook) -> None:
    print("Rulesets:")
    for rule_set in rulebook.rule_sets():
        members = ", ".join(rule_set.rule_names)
        description = rule_set.description or "(no description)"
        print(f"  {rule_set.name}: {description}")
        print(f"    contains: {members}")


def print_run_summary(result: RuleRun) -> None:
    print(f"applied {result.target}: {result.changes} change(s)")
    if len(result.steps) <= 1:
        return

    for step in result.steps:
        print(f"  {step.name}: {step.changes} change(s)")


if __name__ == "__main__":
    raise SystemExit(main())

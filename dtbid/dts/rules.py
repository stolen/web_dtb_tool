"""Load dtspretty dereferencing rules from YAML, resolving ``$extends``."""

import os

import yaml


def recursive_load_yaml(rules_path):
    """Load a rules file and merge any ``$extends`` bases beneath it."""
    with open(rules_path, encoding="utf-8") as handle:
        rules = yaml.safe_load(handle)

    if "$extends" in rules:
        for entry in rules["$extends"]:
            base_path = os.path.join(os.path.dirname(rules_path), entry)
            base_rules = recursive_load_yaml(base_path)
            rules = base_rules | rules

    return rules


def load_yaml_rules(rules_path):
    """Load rules and normalize every entry to a ``{patterns, struct?}`` dict."""
    rules = recursive_load_yaml(rules_path)

    for key, value in rules.items():
        if key[0] == "$":
            continue
        if isinstance(value, list):
            rules[key] = {"patterns": [f"^{key}$"], "struct": value}
        elif isinstance(value, dict):
            rules[key].setdefault("patterns", [f"^{key}$"])
        else:
            raise ValueError(f"Unexpected rule format for key '{key}': {value}")

    return rules

#!/usr/bin/env python3
"""M1 schema + semantic validation, not the future device pack loader."""
import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]


def path_string(keys):
    return "$" + "".join(f"[{key}]" if isinstance(key, int) else f".{key}" for key in keys)


def validate(kind, doc):
    schema = json.loads((ROOT / "contracts" / f"{kind}.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    errors = [f"{path_string(e.absolute_path)}: {e.message}" for e in
              Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(doc)]
    if errors:
        return errors

    def unique(values, prefix, label):
        seen = set()
        for i, value in enumerate(values):
            if value in seen:
                errors.append(f"{prefix}[{i}]{label}: duplicate {value!r}")
            seen.add(value)
        return seen

    if kind == "story":
        ids = unique((n["id"] for n in doc["nodes"]), "$.nodes", ".id")
        if doc["start"] not in ids:
            errors.append("$.start: unknown node")
        effect_ids, graph = set(), {}
        for i, node in enumerate(doc["nodes"]):
            prefix = f"$.nodes[{i}].choices"
            unique((c["id"] for c in node["choices"]), prefix, ".id")
            unique((c["action"] for c in node["choices"]), prefix, ".action")
            graph[node["id"]] = []
            for j, choice in enumerate(node["choices"]):
                current = f"{prefix}[{j}]"
                if choice["next"] not in ids:
                    errors.append(f"{current}.next: unknown node")
                graph[node["id"]].append(choice["next"])
                condition = choice["condition"]
                if (condition["op"] == "always") != (condition["id"] is None):
                    errors.append(f"{current}.condition.id: null only allowed for always")
                for k, effect in enumerate(choice["effects"]):
                    key = effect["id"]
                    if key in effect_ids:
                        errors.append(f"{current}.effects[{k}].id: duplicate {key!r}")
                    effect_ids.add(key)
        seen, pending = set(), [doc["start"]]
        while pending:
            node = pending.pop()
            if node not in seen:
                seen.add(node)
                pending.extend(graph.get(node, []))
        for i, node in enumerate(doc["nodes"]):
            if node["id"] not in seen:
                errors.append(f"$.nodes[{i}].id: unreachable")
    elif kind == "pack":
        unique((a["path"] for a in doc["resources"]), "$.resources", ".path")
    elif kind == "save":
        for key in ("flags", "inventory", "choices", "applied_ids"):
            unique(doc[key], f"$.{key}", "")
    return errors


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=("story", "pack", "save"))
    p.add_argument("file", type=Path)
    args = p.parse_args()
    try:
        errors = validate(args.kind, json.loads(args.file.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        errors = [f"$: {e}"]
    if errors:
        print("\n".join(f"{args.file}:{e}" for e in errors), file=sys.stderr)
        return 1
    print(f"PASS {args.kind}: {args.file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

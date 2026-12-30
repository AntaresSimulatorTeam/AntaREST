# Copyright (c) 2026, RTE (https://www.rte-france.com)
#
# See AUTHORS.txt
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# SPDX-License-Identifier: MPL-2.0
#
# This file is part of the Antares project.

"""
Check production code (`antarest/`) for dead code using Vulture.

Scans all paths configured under `[tool.vulture]` in `pyproject.toml` (including
`tests/`, `alembic/`, and `scripts/vulture_whitelist.py`) so symbols referenced
there count as used, then reports unused items located in `antarest/`.

Class-body variable definitions (Pydantic fields, SQLAlchemy columns, Enum
members, TypedDict keys) are excluded because Vulture cannot distinguish
schema/enum declarations from unused class variables.
"""

import ast
import sys
from pathlib import Path

from vulture import Vulture
from vulture.config import make_config

REPO_ROOT = Path(__file__).resolve().parent.parent
PROD_ROOT = REPO_ROOT / "antarest"


def _class_body_vars(filepath: Path) -> set[tuple[int, str]]:
    tree = ast.parse(filepath.read_text(encoding="utf-8"), filename=str(filepath))
    result: set[tuple[int, str]] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for stmt in node.body:
            if isinstance(stmt, ast.Assign):
                targets = stmt.targets
            elif isinstance(stmt, ast.AnnAssign):
                targets = [stmt.target]
            else:
                continue
            for target in targets:
                if isinstance(target, ast.Name):
                    result.add((target.lineno, target.id))
    return result


def main() -> int:
    config = make_config(["--config", str(REPO_ROOT / "pyproject.toml")])
    paths = [str(REPO_ROOT / p) for p in config["paths"]]

    vulture = Vulture(
        verbose=config["verbose"],
        ignore_names=config["ignore_names"],
        ignore_decorators=config["ignore_decorators"],
    )
    vulture.scavenge(paths, exclude=config["exclude"])

    class_vars_cache: dict[Path, set[tuple[int, str]]] = {}
    findings = []
    for item in vulture.get_unused_code(
        min_confidence=config["min_confidence"],
        sort_by_size=config["sort_by_size"],
    ):
        filepath = Path(item.filename).resolve()
        if not filepath.is_relative_to(PROD_ROOT):
            continue
        if item.typ == "variable":
            if filepath not in class_vars_cache:
                class_vars_cache[filepath] = _class_body_vars(filepath)
            if (item.first_lineno, item.name) in class_vars_cache[filepath]:
                continue
        findings.append((filepath.relative_to(REPO_ROOT), item))

    for rel_path, item in findings:
        size_report = f", {item.size} line{'s' if item.size != 1 else ''}" if config["sort_by_size"] else ""
        print(f"{rel_path}:{item.first_lineno}: {item.message} ({item.confidence}% confidence{size_report})")

    return 3 if findings else 0


if __name__ == "__main__":
    sys.exit(main())

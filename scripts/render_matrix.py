"""Render the permission matrix in company.yaml as a Markdown table.

Usage: python scripts/render_matrix.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
MATRIX_PATH = REPO_ROOT / "crm" / "permissions" / "matrix" / "company.yaml"


def load_matrix(path: Path = MATRIX_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def render_table(matrix: dict) -> str:
    roles = list(matrix["roles"])
    endpoints = matrix["endpoints"]
    header = "| 端点 | 方法 | 路径 | " + " | ".join(roles) + " |"
    divider = "| --- | --- | --- | " + " | ".join("---" for _ in roles) + " |"
    lines = [header, divider]
    for spec in endpoints.values():
        cells = " | ".join(str(spec["expected"][role]) for role in roles)
        lines.append(
            f"| {spec['description']} | {spec['method']} | `{spec['path']}` | {cells} |"
        )
    return "\n".join(lines)


def main() -> int:
    matrix = load_matrix()
    print(render_table(matrix))
    print()
    print(
        f"roles={len(matrix['roles'])} endpoints={len(matrix['endpoints'])} "
        f"cases={len(matrix['roles']) * len(matrix['endpoints'])}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

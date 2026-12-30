#!/usr/bin/env python3
"""Parse every CI YAML in this templates repository."""

from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / "ci" / "workflow.yml",
    ROOT / "ci" / "php-symfony.yml",
    ROOT / "ci" / "sonarqube.yml",
    ROOT / "ci" / "kaniko.yml",
    ROOT / "ci" / "gitops-promote.yml",
    ROOT / "ci" / "symfony-argocd.yml",
    ROOT / "ci" / "gitops-promote-cuatro-ambientes.yml",
    ROOT / "ci" / "symfony-argocd-cuatro-ambientes.yml",
    ROOT / "templates" / "symfony-argocd.yml",
    ROOT / "templates" / "symfony-argocd-cuatro-ambientes.yml",
]


def load_all(path: Path):
    with path.open(encoding="utf-8") as handle:
        return list(yaml.safe_load_all(handle))


def main() -> int:
    missing = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.is_file()]
    if missing:
        print("Faltan archivos:")
        for item in missing:
            print(f"  - {item}")
        return 1

    errors = 0
    for path in REQUIRED:
        try:
            docs = load_all(path)
        except yaml.YAMLError as exc:
            print(f"YAML inválido: {path.relative_to(ROOT)}: {exc}")
            errors += 1
            continue
        if not docs or docs == [None]:
            print(f"YAML vacío: {path.relative_to(ROOT)}")
            errors += 1
            continue
        print(f"OK  {path.relative_to(ROOT)}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Parse YAML examples and check that consumer includes point at existing templates."""

from pathlib import Path
import sys

try:
    import yaml
except ImportError:
    sys.stderr.write("Instala PyYAML: python3 -m pip install pyyaml\n")
    sys.exit(1)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "ejemplos" / "ci-templates"


def load_docs(path: Path):
    with path.open(encoding="utf-8") as handle:
        return list(yaml.safe_load_all(handle))


def yaml_files():
    for path in sorted(ROOT.rglob("*")):
        if path.suffix not in {".yml", ".yaml"} or ".git" in path.parts:
            continue
        # Helm templates contain Go syntax and are not plain YAML.
        if "gitops" in path.parts and "templates" in path.parts:
            continue
        yield path


def local_includes(doc):
    if not isinstance(doc, dict):
        return []
    include = doc.get("include")
    if include is None:
        return []
    if isinstance(include, dict):
        include = [include]
    files = []
    for item in include:
        if isinstance(item, dict) and "local" in item:
            files.append(item["local"])
    return files


def project_includes(doc):
    if not isinstance(doc, dict):
        return []
    include = doc.get("include")
    if include is None:
        return []
    if isinstance(include, dict):
        include = [include]
    files = []
    for item in include:
        if isinstance(item, dict) and item.get("project") == "infra/ci-templates":
            files.append(item.get("file"))
    return files


def main() -> int:
    errors = 0
    for path in yaml_files():
        rel = path.relative_to(ROOT)
        try:
            docs = load_docs(path)
        except yaml.YAMLError as exc:
            print(f"YAML inválido: {rel}: {exc}")
            errors += 1
            continue
        print(f"OK  {rel}")

        for doc in docs:
            for local in local_includes(doc):
                target = TEMPLATES / local.lstrip("/")
                if not target.is_file():
                    print(f"  include local inexistente: {local} (desde {rel})")
                    errors += 1
            for remote in project_includes(doc):
                if not remote:
                    print(f"  include:project sin file en {rel}")
                    errors += 1
                    continue
                target = TEMPLATES / remote.lstrip("/")
                if not target.is_file():
                    print(f"  plantilla inexistente: {remote} (desde {rel})")
                    errors += 1

    if errors:
        print(f"\n{errors} problema(s)")
        return 1
    print("\nTodos los YAML de ejemplo parsean y los includes apuntan a plantillas existentes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

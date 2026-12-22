"""Build the offline architecture guide from the current source (no imports/API calls)."""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source_entry(path):
    source = path.read_text()
    functions = []
    if path.suffix == ".py":
        tree = ast.parse(source)
        lines = source.splitlines()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                members = [(node.name, node)]
            elif isinstance(node, ast.ClassDef):
                members = [(f"{node.name}.{member.name}", member)
                           for member in node.body
                           if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))]
            else:
                members = []
            for name, member in members:
                start = min([member.lineno] + [d.lineno for d in member.decorator_list])
                functions.append({"name": name, "line": start,
                    "doc": ast.get_docstring(member) or "",
                    "source": "\n".join(lines[start - 1:member.end_lineno])})
    return {"path": str(path.relative_to(ROOT)), "source": source, "functions": functions}


def main():
    paths = sorted(path for folder in ["app", "scripts", "tests"]
                   for path in (ROOT / folder).rglob("*.py")
                   if path.name != "build_architecture.py")
    paths += [ROOT / "compose.yaml", ROOT / "requirements.txt"]
    entries = [source_entry(path) for path in paths]
    # No .env files, credentials, or runtime records are read or embedded.
    data = json.dumps(entries, ensure_ascii=True).replace("<", "\\u003c")
    template = (ROOT / "docs/architecture.template.html").read_text()
    assert template.count("__SOURCE_DATA__") == 1
    (ROOT / "architecture.html").write_text(template.replace("__SOURCE_DATA__", data))
    print(f"Built architecture.html: {len(entries)} files, "
          f"{sum(len(entry['functions']) for entry in entries)} functions/methods.")


if __name__ == "__main__":
    main()

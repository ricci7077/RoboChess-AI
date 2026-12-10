"""Analisi statica del codice di RoboChess AI con la sola libreria standard.

Produce un inventario per modulo (righe, classi, funzioni, importazioni), il grafo delle
dipendenze interne con i cicli, le funzioni più lunghe e ramificate, le importazioni non
usate e le definizioni di primo livello senza riferimenti nel repository. I risultati
sono indicazioni da verificare a mano: riferimenti dinamici (getattr, stringhe,
importazioni pigre, script esterni) non vengono visti come usi.

Uso: python -m scripts.code_audit [--json percorso] [--markdown percorso]
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("robochess", "scripts", "tests")
BRANCHES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.ExceptHandler,
            ast.BoolOp, ast.IfExp, ast.comprehension, ast.Match, ast.match_case)


@dataclass
class FunctionInfo:
    name: str
    line: int
    length: int
    complexity: int


@dataclass
class ModuleInfo:
    path: str
    module: str
    lines: int
    code_lines: int
    classes: list[str] = field(default_factory=list)
    functions: int = 0
    imports: list[str] = field(default_factory=list)          # internal modules imported at top level
    lazy_imports: list[str] = field(default_factory=list)     # internal modules imported inside functions
    type_imports: list[str] = field(default_factory=list)     # internal modules imported only for type checking
    external: list[str] = field(default_factory=list)         # third-party / stdlib top-level packages
    lazy_external: list[str] = field(default_factory=list)    # third-party / stdlib imported inside functions
    unused_imports: list[str] = field(default_factory=list)
    long_functions: list[FunctionInfo] = field(default_factory=list)
    largest_class: tuple[str, int] | None = None
    docstring: str = ""


def module_name(path: Path) -> str:
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def resolve(module: str, node: ast.ImportFrom | ast.Import, alias: ast.alias | None = None) -> list[str]:
    """Internal modules referenced by an import statement."""
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    base = node.module or ""
    if node.level:
        package = module.split(".")
        if not module.endswith("__init__"):
            package = package[:-1] if len(package) > 1 else package
        package = package[: len(package) - (node.level - 1)] if node.level > 1 else package
        base = ".".join(package + ([base] if base else []))
    targets = [base]
    if alias is not None:
        targets.insert(0, f"{base}.{alias.name}")
    return targets


def complexity(node: ast.AST) -> int:
    return 1 + sum(isinstance(child, BRANCHES) for child in ast.walk(node))


def analyse(path: Path, internal: set[str]) -> ModuleInfo:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    module = module_name(path)
    lines = source.count("\n") + 1
    code = sum(1 for line in source.splitlines() if line.strip() and not line.strip().startswith("#"))
    info = ModuleInfo(str(path.relative_to(ROOT)).replace("\\", "/"), module, lines, code,
                      docstring=(ast.get_docstring(tree) or "").split("\n")[0])
    imported: dict[str, int] = {}
    top_level = set()
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            top_level.add(id(node))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        typing_only = _inside_type_checking(tree, node)
        lazy = id(node) not in top_level and not typing_only
        for alias in node.names:
            targets = resolve(module, node, alias if isinstance(node, ast.ImportFrom) else None)
            hit = next((t for t in targets if t in internal), None)
            if hit:
                (info.type_imports if typing_only else info.lazy_imports if lazy else info.imports).append(hit)
            elif not typing_only and not (isinstance(node, ast.ImportFrom) and node.level):
                (info.lazy_external if lazy else info.external).append((targets[-1] or "").split(".")[0])
            if not lazy and not typing_only and alias.name != "*":
                local = alias.asname or alias.name.split(".")[0]
                imported[local] = node.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    exported = _dunder_all(tree)
    strings = " ".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    if not path.name == "__init__.py":
        info.unused_imports = sorted(name for name in imported if name not in used and name not in exported
                                     and name != "annotations" and not re.search(rf"\b{re.escape(name)}\b", strings))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            info.classes.append(node.name)
            size = (node.end_lineno or node.lineno) - node.lineno + 1
            if info.largest_class is None or size > info.largest_class[1]:
                info.largest_class = (node.name, size)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            info.functions += 1
            length = (node.end_lineno or node.lineno) - node.lineno + 1
            score = complexity(node)
            if length >= 60 or score >= 20:
                info.long_functions.append(FunctionInfo(node.name, node.lineno, length, score))
    info.imports = sorted(set(info.imports))
    info.lazy_imports = sorted(set(info.lazy_imports) - set(info.imports))
    info.type_imports = sorted(set(info.type_imports) - set(info.imports))
    info.external = sorted(set(info.external) - {""})
    info.lazy_external = sorted(set(info.lazy_external) - set(info.external) - {""})
    info.long_functions.sort(key=lambda f: (-f.complexity, -f.length))
    return info


def _inside_type_checking(tree: ast.Module, target: ast.AST) -> bool:
    for node in tree.body:
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            if any(child is target for child in ast.walk(node)):
                return True
    return False


def _dunder_all(tree: ast.Module) -> set[str]:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            try:
                return set(ast.literal_eval(node.value))
            except ValueError:
                return set()
    return set()


def cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected components with more than one module (Tarjan)."""
    index, low, stack, on_stack, result, counter = {}, {}, [], set(), [], [0]

    def visit(node):
        index[node] = low[node] = counter[0]
        counter[0] += 1
        stack.append(node)
        on_stack.add(node)
        for target in graph.get(node, ()):
            if target not in index:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in on_stack:
                low[node] = min(low[node], index[target])
        if low[node] == index[node]:
            component = []
            while True:
                item = stack.pop()
                on_stack.discard(item)
                component.append(item)
                if item == node:
                    break
            if len(component) > 1:
                result.append(sorted(component))

    for node in sorted(graph):
        if node not in index:
            visit(node)
    return result


def unreferenced_definitions(modules: list[ModuleInfo]) -> list[tuple[str, str, int]]:
    """Top-level functions and classes of robochess whose name appears nowhere else in the repository."""
    corpus_files = [p for folder in SOURCES for p in (ROOT / folder).rglob("*.py")]
    corpus_files += [p for p in (ROOT / "robochess").rglob("*") if p.suffix in {".html", ".js"}]
    texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in corpus_files}
    counts = defaultdict(int)
    for text in texts.values():
        for word in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text):
            counts[word] += 1
    found = []
    for info in modules:
        if not info.module.startswith("robochess"):
            continue
        tree = ast.parse((ROOT / info.path).read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.name.startswith("__") or node.name in {"main"}:
                    continue
                if counts[node.name] <= 1:
                    found.append((info.path, node.name, node.lineno))
    return found


def run() -> dict:
    files = sorted(p for folder in SOURCES for p in (ROOT / folder).rglob("*.py") if ".venv" not in p.parts)
    internal = {module_name(p) for p in files}
    modules = [analyse(p, internal) for p in files]
    graph = {m.module: [i for i in m.imports if i.startswith("robochess")] for m in modules if m.module.startswith("robochess")}
    typed = {m.module: [i for i in m.imports + m.type_imports if i.startswith("robochess")]
             for m in modules if m.module.startswith("robochess")}
    users = defaultdict(set)
    for m in modules:
        for target in m.imports + m.lazy_imports:
            users[target].add(m.module)
    return {
        "modules": [asdict(m) | {"used_by": sorted(users.get(m.module, ()))} for m in modules],
        "cycles": cycles(graph),
        "type_cycles": [c for c in cycles(typed) if c not in cycles(graph)],
        "unreferenced": unreferenced_definitions(modules),
        "totals": {folder: {"files": sum(m.path.startswith(folder + "/") for m in modules),
                            "lines": sum(m.lines for m in modules if m.path.startswith(folder + "/")),
                            "code_lines": sum(m.code_lines for m in modules if m.path.startswith(folder + "/"))}
                   for folder in SOURCES},
    }


def markdown(report: dict) -> str:
    out = ["# Analisi statica · `scripts/code_audit.py`", ""]
    out.append("| Cartella | File | Righe | Righe di codice |\n|---|---|---|---|")
    for folder, total in report["totals"].items():
        out.append(f"| `{folder}` | {total['files']} | {total['lines']} | {total['code_lines']} |")
    out += ["", "## Cicli di importazione di primo livello", ""]
    out += [f"- {' ↔ '.join(c)}" for c in report["cycles"]] or ["Nessuno."]
    out += ["", "Cicli che passano solo da importazioni `TYPE_CHECKING` (nessun effetto a runtime):", ""]
    out += [f"- {' ↔ '.join(c)}" for c in report["type_cycles"]] or ["Nessuno."]
    out += ["", "## Importazioni non usate", ""]
    rows = [(m["path"], ", ".join(m["unused_imports"])) for m in report["modules"] if m["unused_imports"]]
    out += [f"- `{p}`: {names}" for p, names in rows] or ["Nessuna."]
    out += ["", "## Funzioni lunghe o molto ramificate (≥ 60 righe o complessità ≥ 20)", "",
            "| Modulo | Funzione | Riga | Righe | Complessità |", "|---|---|---|---|---|"]
    functions = [(m["path"], f) for m in report["modules"] for f in m["long_functions"] if m["path"].startswith("robochess")]
    for path, f in sorted(functions, key=lambda item: -item[1]["complexity"])[:40]:
        out.append(f"| `{path}` | `{f['name']}` | {f['line']} | {f['length']} | {f['complexity']} |")
    out += ["", "## Definizioni di primo livello senza altri riferimenti", ""]
    out += [f"- `{path}:{line}` `{name}`" for path, name, line in report["unreferenced"]] or ["Nessuna."]
    return "\n".join(out) + "\n"


def _users(module: dict) -> tuple[list[str], int, int]:
    users = module["used_by"]
    return ([u for u in users if u.startswith("robochess")], sum(u.startswith("tests") for u in users),
            sum(u.startswith("scripts") for u in users))


def _status(module: dict) -> str:
    package, tests, scripts = _users(module)
    if module["module"] in ("robochess", "robochess.__main__", "robochess.gui"):
        return "attivo (avvio)"
    if package:
        return "attivo"
    if module["module"] in ("robochess.bench", "robochess.voice_piper", "robochess.voice_recognition"):
        return "attivo (processo o comando separato)"
    return "strumento" if scripts or tests else "da verificare"


def module_index(report: dict) -> str:
    """Indice dei moduli: responsabilità dalla docstring, classi, utilizzatori e stato."""
    out = ["# Indice dei moduli", "",
           "Generato da `python -m scripts.code_audit --module-index`. Responsabilità dalla docstring del modulo;",
           "«usato da» conta i moduli del pacchetto che lo importano (anche in modo pigro), i test e gli script.", ""]
    for folder, title in (("robochess", "Pacchetto `robochess`"), ("scripts", "Comandi in `scripts`"),
                          ("tests", "Test e supporti")):
        modules = [m for m in report["modules"] if m["path"].startswith(folder + "/")]
        out += [f"## {title}", ""]
        if folder == "robochess":
            out += ["| Modulo | Righe | Responsabilità | Classi principali | Usato da (pacchetto · test · script) | Stato |",
                    "|---|---:|---|---|---|---|"]
            for m in modules:
                package, tests, scripts = _users(m)
                classes = ", ".join(f"`{name}`" for name in m["classes"][:4]) + (" …" if len(m["classes"]) > 4 else "")
                out.append(f"| `{m['path']}` | {m['lines']} | {m['docstring'] or '—'} | {classes or '—'} | "
                           f"{len(package)} · {tests} · {scripts} | {_status(m)} |")
        else:
            out += ["| File | Righe | Scopo |", "|---|---:|---|"]
            out += [f"| `{m['path']}` | {m['lines']} | {m['docstring'] or '—'} |" for m in modules]
        out.append("")
    return "\n".join(out)


def dependency_map(report: dict) -> str:
    """Dipendenze interne ed esterne dei moduli del pacchetto."""
    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    package = [m for m in report["modules"] if m["path"].startswith("robochess/")]
    external = defaultdict(list)
    for m in package:
        for name in m["external"] + m["lazy_external"]:
            if name not in stdlib:
                lazy = "" if name in m["external"] else " (pigra)"
                external[name].append(m["module"].removeprefix("robochess.") + lazy)
    out = ["# Mappa delle dipendenze", "",
           "Generata da `python -m scripts.code_audit --dependency-map`. Nessun ciclo di importazione a tempo di esecuzione"
           if not report["cycles"] else "Generata da `python -m scripts.code_audit --dependency-map`.", "",
           "## Librerie esterne", "", "| Libreria | Moduli che la importano |", "|---|---|"]
    for name in sorted(external, key=str.casefold):
        out.append(f"| `{name}` | {', '.join(sorted(external[name]))} |")
    out += ["", "## Dipendenze interne", "",
            "Importazioni pigre: eseguite dentro funzioni, per ridurre l'avvio o evitare cicli.", "",
            "| Modulo | Importa all'avvio | Importa in modo pigro |", "|---|---|---|"]
    short = lambda names: ", ".join(sorted(n.removeprefix("robochess.") for n in names)) or "—"
    for m in package:
        out.append(f"| `{m['module'].removeprefix('robochess.')}` | {short(m['imports'])} | {short(m['lazy_imports'])} |")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--module-index", type=Path)
    parser.add_argument("--dependency-map", type=Path)
    args = parser.parse_args()
    report = run()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for target, render in ((args.module_index, module_index), (args.dependency_map, dependency_map)):
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(report), encoding="utf-8")
    text = markdown(report)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()

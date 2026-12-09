"""Inventario dei controlli Qt raggiungibili e prova di attivazione in simulazione.

Costruisce la finestra con provider finti, apre le finestre tecniche, elenca per
introspezione ogni controllo interattivo e lo attiva. Webcam, porte seriali,
processi audio, URL e finestre modali sono intercettati. L'esito va in
`.local/collaudo/inventario/` come JSON e Markdown; `--summary` produce anche la
tabella di copertura per pagina.
"""
import argparse
from collections import defaultdict
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))

from collaudo_support import application, build_window, explore_all, guarded  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

NEW_TESTS = ("test_collaudo_ui.py", "test_collaudo_grafica.py")


def test_sources(names: tuple[str, ...] | None = None, exclude: tuple[str, ...] = ()) -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in sorted((ROOT / "tests").glob("test_*.py"))
            if path.name not in exclude and (names is None or path.name in names)}


def covering_tests(element, sources: dict[str, str]) -> list[str]:
    terms = []
    if element["attribute"]:
        terms.append(re.compile(r"\." + re.escape(element["attribute"].rsplit(".", 1)[-1].split("[")[0]) + r"\b"))
    for text in {element["label"].strip(), element["accessible"].strip()}:
        cleaned = text.replace("▸  ", "").replace("▾  ", "")
        if len(cleaned) >= 3:
            terms.append(re.compile(r"[\"']" + re.escape(cleaned) + r"[\"']"))
    return [name for name, source in sources.items() if any(term.search(source) for term in terms)]


def write_markdown(elements, destination: Path):
    rows = ["| # | Pagina | Sezione | Tipo | Elemento | Attributo | Abil. | Effetto osservato | Problemi | ms | "
            "Test specifici preesistenti |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for number, element in enumerate(elements, 1):
        cells = [str(number), element["page"], element["section"], element["kind"],
                 element["label"] or element["accessible"], element["attribute"], "sì" if element["enabled"] else "no",
                 element["effect"], str(len(element["problems"])) if element["problems"] else "",
                 f"{element['elapsed_ms']:.0f}",
                 ", ".join(t.removeprefix("test_").removesuffix(".py") for t in element["tests"]) or "—"]
        rows.append("| " + " | ".join(cell.replace("|", "/").replace("\n", " ") for cell in cells) + " |")
    destination.write_text("\n".join(rows) + "\n", encoding="utf-8")


def page_summary(elements) -> str:
    pages = defaultdict(lambda: [0, 0, 0])
    for element in elements:
        page = element["page"].split(" · ")[0] if element["page"].startswith("Finestra modale") else element["page"]
        row = pages[page]
        row[0] += 1
        row[1] += bool(element["tests"])
        row[2] += not element["tests"]
    lines = ["| Pagina o finestra | Elementi | Con test specifico preesistente | Coperti solo dal collaudo |",
             "|---|---|---|---|"]
    for page, (total, tested, untested) in sorted(pages.items(), key=lambda item: -item[1][0]):
        lines.append(f"| {page} | {total} | {tested} | {untested} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "collaudo" / "inventario")
    args = parser.parse_args()
    application().setStyle("Fusion")
    args.output.mkdir(parents=True, exist_ok=True)
    existing = test_sources(exclude=NEW_TESTS)
    (ROOT / ".local").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="ui-inventory-", dir=ROOT / ".local") as scratch, guarded() as guard:
        window, _transport = build_window(Path(scratch))
        try:
            elements = [asdict(element) for element in explore_all(window, guard)]
        finally:
            window.close()
            QApplication.processEvents()
        guard_log = {name: getattr(guard, name) for name in
                     ("dialogs", "message_boxes", "file_dialogs", "urls", "processes", "devices", "qt_messages")}
        exceptions = list(guard.exceptions)
    for element in elements:
        element["tests"] = covering_tests(element, existing)
    summary = {
        "total": len(elements),
        "with_existing_tests": sum(bool(e["tests"]) for e in elements),
        "without_existing_tests": sum(not e["tests"] for e in elements),
        "activated": sum(not e["effect"].startswith(("disabilitato", "non attivato", "vista personalizzata"))
                         for e in elements),
        "disabled": sum(e["effect"] == "disabilitato" for e in elements),
        "not_activated": sum(e["effect"].startswith("non attivato") for e in elements),
        "custom_views": sum(e["effect"].startswith("vista personalizzata") for e in elements),
        "with_problems": sum(bool(e["problems"]) for e in elements),
        "slow_over_200ms": sum(e["elapsed_ms"] > 200 for e in elements),
    }
    payload = {"summary": summary, "elements": elements, "guard": guard_log, "exceptions": exceptions}
    (args.output / "inventario.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    write_markdown(elements, args.output / "inventario.md")
    (args.output / "copertura-per-pagina.md").write_text(page_summary(elements) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for text in exceptions[:20]:
        print("-" * 60)
        print(text[-1500:])


if __name__ == "__main__":
    main()

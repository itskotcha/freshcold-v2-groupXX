"""Static analysis ของ coldstore_legacy.py ด้วยโมดูล ast (LAB-ENGSE209-W04)

อ่านซอร์สโค้ดอย่างเดียว ไม่ import และไม่รันโปรแกรมเดิม
วิธีใช้ (รันจากโฟลเดอร์หลักของ repo):
    python docs/analyze_legacy.py
    python docs/analyze_legacy.py path/to/file.py -o path/to/summary.txt
"""
import argparse
import ast
from pathlib import Path

DOCS = Path(__file__).resolve().parent
DEFAULT_SOURCE = DOCS.parent / "coldstore_legacy.py"
DEFAULT_OUTPUT = DOCS / "static_analysis_summary.txt"
KINDS = ("if", "elif", "for", "while", "except")


def module_globals(tree):
    """ชื่อตัวแปรที่กำหนดค่าไว้ระดับโมดูล -> บรรทัดที่ประกาศ"""
    found = {}
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) else [])
        for target in targets:
            if isinstance(target, ast.Name):
                found[target.id] = node.lineno
    return found


def count_decisions(func):
    counts = dict.fromkeys(KINDS, 0)
    # ast เก็บ elif เป็น If ที่อยู่ลำพังใน orelse และเริ่มคอลัมน์เดียวกับ if ตัวแม่
    elifs = {
        id(n.orelse[0]) for n in ast.walk(func)
        if isinstance(n, ast.If) and len(n.orelse) == 1
        and isinstance(n.orelse[0], ast.If)
        and n.orelse[0].col_offset == n.col_offset
    }
    for node in ast.walk(func):
        if isinstance(node, ast.If):
            counts["elif" if id(node) in elifs else "if"] += 1
        elif isinstance(node, ast.For):
            counts["for"] += 1
        elif isinstance(node, ast.While):
            counts["while"] += 1
        elif isinstance(node, ast.ExceptHandler):
            counts["except"] += 1
    return counts


def analyze(tree):
    names = module_globals(tree)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    func_names = {f.name for f in functions}
    rows = []
    for func in functions:
        declared, used, calls = set(), {}, []
        for node in ast.walk(func):
            if isinstance(node, ast.Global):
                declared.update(node.names)
            elif isinstance(node, ast.Name) and node.id in names:
                used.setdefault(node.id, set()).add(node.lineno)
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                  and node.func.id in func_names):
                calls.append((node.lineno, node.func.id))
        rows.append({
            "name": func.name, "start": func.lineno, "end": func.end_lineno,
            "loc": func.end_lineno - func.lineno + 1,
            "declared": sorted(declared), "used": used,
            "decisions": count_decisions(func), "calls": sorted(calls),
        })
    return names, rows


def build_report(source, names, rows, total_lines):
    out = [f"STATIC ANALYSIS SUMMARY: {source.name}",
           f"Total lines: {total_lines} | Functions: {len(rows)} | "
           f"Module-level variables: {len(names)}", ""]

    out += ["1) FUNCTIONS", f"{'Function':<28}{'Start':>6}{'End':>6}{'LOC':>6}", "-" * 46]
    out += [f"{r['name']:<28}{r['start']:>6}{r['end']:>6}{r['loc']:>6}" for r in rows]
    out += ["-" * 46, f"{'Total LOC in functions':<40}{sum(r['loc'] for r in rows):>6}", ""]

    out += ["2) GLOBAL VARIABLES PER FUNCTION",
            "   declared = names in the 'global' statement; used = lines that reference the name"]
    for r in rows:
        out.append(f"{r['name']}()")
        out.append(f"   declared: {', '.join(r['declared']) or '-'}")
        for name in sorted(r["used"]):
            out.append(f"   used    : {name} @ {', '.join(map(str, sorted(r['used'][name])))}")
        if not r["used"]:
            out.append("   used    : -")
    everywhere = {n for r in rows for n in r["used"]}
    unused = [f"{n} (line {line})" for n, line in names.items() if n not in everywhere]
    out += [f"Never used in any function: {', '.join(unused) or '-'}", ""]

    out += ["3) DECISION POINTS PER FUNCTION",
            f"{'Function':<28}" + "".join(f"{k:>8}" for k in KINDS) + f"{'Total':>8}", "-" * 76]
    for r in rows:
        d = r["decisions"]
        out.append(f"{r['name']:<28}" + "".join(f"{d[k]:>8}" for k in KINDS)
                   + f"{sum(d.values()):>8}")
    sums = [sum(r["decisions"][k] for r in rows) for k in KINDS]
    out += ["-" * 76, f"{'Total':<28}" + "".join(f"{s:>8}" for s in sums) + f"{sum(sums):>8}", ""]

    out.append("4) INTERNAL CALLS (caller -> callee @ line)")
    out += [f"{r['name']} -> {callee} @ {line}" for r in rows for line, callee in r["calls"]]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    text = args.source.read_text(encoding="utf-8")
    names, rows = analyze(ast.parse(text, filename=str(args.source)))
    report = build_report(args.source, names, rows, len(text.splitlines()))
    print(report)
    args.output.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()

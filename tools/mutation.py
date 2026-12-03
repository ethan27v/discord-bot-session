"""Small mutation-testing script for the bot's pure modules.

mutmut 3 could not be used: it maps source files to dotted module names, and the
bot's modules live in a folder called "code files" (with a space) that is not a
package. This script applies one change at a time to a copy of the folder and
runs a chosen test suite against it. A mutant is "killed" if any test fails.

Operators (one mutant per site):
  CMP   swap < and <=, > and >=, == and !=, in and not in, is and is not
  BOOL  swap and/or; drop a 'not'; swap True/False
  NUM   integer constant n -> n + 1
  ARITH swap + and -
  RET   'return <expr>' -> 'return None'
  SQL   inside SQL string literals: swap < and <=, > and >=, = and !=
  LIST  delete one element from a list of constants (e.g. a format string)

Usage: python tools/mutation.py [--modules timeparse table ...] --out report.txt
"""
import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code files"
SUITES = {"all": ["tests"]}
CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
SQL_WORDS = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|WHERE)\b")
SQL_OPS = [(r"<=", "<"), (r"(?<![<>!])<(?!=)", "<="), (r">=", ">"), (r"(?<![<>!])>(?!=)", ">="),
           (r"(?<![<>!=])=(?!=)", "!=")]


def sites(tree):
    """Yield (description, mutate(node)) for every mutation site, in a stable order."""
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    yield line, f"CMP {type(op).__name__}->{CMP_SWAP[type(op)].__name__}", node, ("cmp", i)
        elif isinstance(node, ast.BoolOp):
            yield line, f"BOOL {type(node.op).__name__} swapped", node, ("boolop",)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield line, "BOOL drop not", node, ("not",)
        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            yield line, f"BOOL {node.value}->{not node.value}", node, ("bool",)
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            yield line, f"NUM {node.value}->{node.value + 1}", node, ("num",)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            yield line, f"ARITH {type(node.op).__name__} swapped", node, ("arith",)
        elif isinstance(node, ast.Return) and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is None):
            yield line, "RET -> None", node, ("ret",)
        elif isinstance(node, ast.List) and len(node.elts) > 1 and all(isinstance(e, ast.Constant) for e in node.elts):
            for i, e in enumerate(node.elts):
                yield line, f"LIST drop {e.value!r}", node, ("list", i)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL_WORDS.search(node.value):
            for j, (pattern, repl) in enumerate(SQL_OPS):
                for k, m in enumerate(re.finditer(pattern, node.value)):
                    yield line, f"SQL '{m.group()}'->'{repl}' (#{k + 1})", node, ("sql", j, k)


def apply(node, how):
    kind = how[0]
    if kind == "cmp":
        node.ops[how[1]] = CMP_SWAP[type(node.ops[how[1]])]()
    elif kind == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif kind == "not":
        return node.operand
    elif kind == "bool":
        node.value = not node.value
    elif kind == "num":
        node.value += 1
    elif kind == "arith":
        node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
    elif kind == "ret":
        node.value = ast.Constant(None)
    elif kind == "list":
        del node.elts[how[1]]
    elif kind == "sql":
        pattern, repl = SQL_OPS[how[1]]
        m = list(re.finditer(pattern, node.value))[how[2]]
        node.value = node.value[:m.start()] + repl + node.value[m.end():]
    return node


class Replace(ast.NodeTransformer):
    def __init__(self, target, how):
        self.target, self.how = target, how

    def visit(self, node):
        if node is self.target:
            return apply(node, self.how)
        return self.generic_visit(node)


def mutants(module):
    source = (CODE / f"{module}.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    found = list(sites(tree))
    for index in range(len(found)):
        fresh = ast.parse(source)
        line, desc, target, how = list(sites(fresh))[index]
        mutated = Replace(target, how).visit(fresh)
        ast.fix_missing_locations(mutated)
        yield module, line, desc, ast.unparse(mutated)


def run_one(args):
    (module, line, desc, code), suite = args
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(CODE, tmp / "code files", ignore=shutil.ignore_patterns("__pycache__"))
        os.symlink(ROOT / "json files", tmp / "json files")
        (tmp / "code files" / f"{module}.py").write_text(code, encoding="utf-8")
        env = dict(os.environ, CODE_DIR=str(tmp / "code files"), PYTHONDONTWRITEBYTECODE="1")
        cmd = [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *SUITES[suite]]
        try:
            rc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, timeout=120).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
    return module, line, desc, "killed" if rc != 0 else "SURVIVED"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=SUITES, default="all")
    ap.add_argument("--modules", nargs="+", default=["timeparse", "table", "gamesearch", "songsearch"])
    ap.add_argument("--out", default="mutation-report.txt")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()

    todo = [(m, a.suite) for mod in a.modules for m in mutants(mod)]
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(run_one, todo))

    lines = [f"suite {a.suite} ({' + '.join(SUITES[a.suite])}), modules {' '.join(a.modules)}", ""]
    for mod in a.modules:
        rows = [r for r in results if r[0] == mod]
        killed = sum(r[3] == "killed" for r in rows)
        lines.append(f"{mod}: {killed}/{len(rows)} killed")
    killed = sum(r[3] == "killed" for r in results)
    lines.append(f"TOTAL: {killed}/{len(results)} killed ({100 * killed / max(len(results), 1):.1f}%)")
    lines.append("")
    lines.append("Survivors (module:line operator):")
    lines += [f"  {m}:{ln} {d}" for m, ln, d, s in sorted(results) if s == "SURVIVED"]
    report = "\n".join(lines) + "\n"
    Path(a.out).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()

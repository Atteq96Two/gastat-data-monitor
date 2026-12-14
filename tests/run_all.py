"""The gate. Run: python3 -I tests/run_all.py     (CI runs it on every push and pull request: .github/workflows/tests.yml)

It fails when
  1. a pipeline step is stubbed or skipped: webdata.main() must call every step unconditionally, and no code or test may replace a pipeline
     function with a no-op, patch one out, or skip a test;
  2. a test file does not even load (syntax or import error) or any test file exits non-zero, prints a traceback, a FAIL line,
     "failures: N" with N > 0, or a non-empty skip list.
Each test file is run on its own, with -I, in a fresh interpreter, so one file cannot hide another."""
import ast, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PIPELINE_STEPS = ("reportdata.main", "sector_story.main")           # called by webdata.main(), in this order, with no condition around them
STUB = [
    (r"\b(?:reportdata|sector_story|webdata|reportv2|insights|collect|sector_build)\.\w+\s*=\s*(?:lambda\b|None\b|noop\b)", "a pipeline function replaced by a no-op"),
    (r"\bmock\.patch|\bmonkeypatch\b|\bpatch\.object\b", "a patched pipeline"),
    (r"\bunittest\.skip|\bpytest\.(?:skip|mark\.skip)|\bskipTest\b", "a skipped test"),
    (r"GASTAT_(?:SKIP|STUB)\w*|\bSKIP_(?:REPORT|STORY|PIPELINE)\w*", "a skip switch for a pipeline step"),
]
failures = []


def fail(msg):
    failures.append(msg); print("FAIL", msg)


def guard_steps():
    src = (ROOT / "gastat" / "webdata.py").read_text(encoding="utf-8")
    main = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "main")
    top = {ast.unparse(n.value.func) for n in main.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)}
    for step in PIPELINE_STEPS:
        if step not in top:
            fail(f"gastat/webdata.py main(): the step {step}() is not called unconditionally")
    print("ok   webdata.main() calls", ", ".join(PIPELINE_STEPS), "unconditionally")


def guard_stubs():
    n = 0
    for f in sorted([*(ROOT / "gastat").glob("*.py"), *(ROOT / "src").glob("*.py"), *(ROOT / "tests").glob("*.py")]):
        if f.name == "run_all.py":
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            for pat, what in STUB:
                if re.search(pat, code):
                    fail(f"{f.relative_to(ROOT)}:{i}: {what}: {line.strip()[:100]}")
        n += 1
    print(f"ok   {n} files scanned for stubs and skips")


def run_tests():
    files = sorted((ROOT / "tests").glob("test_*.py"))
    for f in files:
        name = f.name
        try:
            compile(f.read_text(encoding="utf-8"), str(f), "exec")
        except SyntaxError as e:
            fail(f"{name}: does not load: {e}"); continue
        r = subprocess.run([sys.executable, "-I", str(f)], cwd=ROOT, capture_output=True, text=True, timeout=1800)
        out = r.stdout + r.stderr
        last = (out.strip().splitlines() or [""])[-1][:110]
        bad = []
        if r.returncode != 0:
            bad.append(f"exit code {r.returncode}")
        if "Traceback (most recent call last)" in out:
            bad.append("traceback")
        if re.search(r"^\s*FAIL\b", out, re.M):
            bad.append("FAIL lines")
        m = re.findall(r"failures:\s*(\d+)", out)
        if m and any(int(x) for x in m):
            bad.append("failures reported")
        if re.search(r"skipped:\s*\[[^\]]", out):
            bad.append("tests skipped")
        if not out.strip():
            bad.append("no output (nothing was checked)")
        if bad:
            fail(f"{name}: {', '.join(bad)} | {last}")
        else:
            print(f"ok   {name}: {last}")
    print(f"{len(files)} test files")


guard_steps(); guard_stubs(); run_tests()
print("ALL PASS" if not failures else f"{len(failures)} problem(s)")
sys.exit(1 if failures else 0)

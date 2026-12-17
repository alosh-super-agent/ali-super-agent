#!/usr/bin/env python3
"""Local Muse pre-merge gate. Run with installed dependencies and egress blocked."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


STAGES = ("unit", "arabic-acceptance", "security", "secret-scan")


def evaluate(run):
    results = {}
    for name in STAGES:
        try:
            code = run(name)
        except (OSError, subprocess.SubprocessError):
            results[name] = "error"
        else:
            results[name] = {0: "pass", 1: "fail"}.get(code, "error")
    return results


def fixture_env(root, home, original):
    paths = [root / "apps/api", root / "apps/worker", *sorted((root / "packages").glob("*"))]
    env = {k: original[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in original}
    env.update(HOME=str(home), APP_ENV="development", PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH=os.pathsep.join(map(str, paths)), CI="1")
    return env


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True, timeout=20).strip()


def resolve_inputs(root, base_ref):
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("A clean checkout is required to identify the gated commit")
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}")
    base = git(root, "rev-parse", "--verify", "--end-of-options", f"{base_ref}^{{commit}}")
    return head, git(root, "merge-base", base, head)


def run_stage(name, root, temp, env, head, base):
    py = sys.executable
    web = root / "apps/web"

    def call(args, cwd=root, stdin=None):
        return subprocess.run(args, cwd=cwd, env=env, input=stdin, timeout=180, check=False).returncode

    def pytest(*paths):
        return call([py, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", *paths])

    if name == "unit":
        return pytest("tests/unit/test_muse_eng5_premerge.py", "tests/unit/test_muse_eng5_eval_gate.py",
                      "tests/unit/test_worker_fencing.py", "tests/unit/test_calendar_readonly_spike.py")
    if name == "arabic-acceptance":
        node_deps = web / "node_modules"
        tsc = node_deps / "typescript/bin/tsc"
        vitest = node_deps / "vitest/vitest.mjs"
        if not tsc.is_file() or not vitest.is_file():
            return 2
        outcomes = [
            call([py, "-B", "evals/run_evals.py", "--strict", "--report-dir", str(temp / "evals")]),
            call(["node", str(tsc), "--noEmit"], cwd=web),
            call(["node", str(vitest), "run", "src/i18n/langSplit.test.tsx",
                  "tests/unit/rtl-logical-w11.test.ts", "src/screens/approvalsCard.test.tsx"], cwd=web),
        ]
        return 2 if any(code not in (0, 1) for code in outcomes) else max(outcomes)
    if name == "security":
        return pytest("tests/unit/test_untrusted_wrap.py", "tests/unit/test_untrusted_data_escape.py",
                      "tests/unit/test_approval_decision_edge_cases_b6.py", "tests/unit/test_tool_gateway_secret_recursion.py")
    if name == "secret-scan":
        diff = subprocess.check_output(["git", "diff", "--no-ext-diff", "--no-textconv", "--no-color", base, head],
                                       cwd=root, env=env, timeout=30)
        return call([py, "-B", "scripts/secret_scan.py", "--stdin"], stdin=diff)
    raise ValueError(f"Unknown stage {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="trusted target ref for the exact commit diff")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        head, base = resolve_inputs(root, args.base)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"Preflight failed: {exc}", file=sys.stderr)
        return 2
    print(f"Muse pre-merge gate: commit {head} against {base}", flush=True)
    with TemporaryDirectory(prefix="muse-merge-gate-") as work:
        temp = Path(work)
        env = fixture_env(root, temp, os.environ)

        def stage(name):
            print(f"Running {name}", flush=True)
            return run_stage(name, root, temp, env, head, base)

        results = evaluate(stage)
    for name, state in results.items():
        print(f"{name}: {state}")
    return 0 if all(state == "pass" for state in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

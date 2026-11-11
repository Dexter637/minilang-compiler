#!/usr/bin/env python3
"""MiniLang 测试用例批量执行器。

用法（在仓库根目录执行）：

    python testcases/run_cases.py

对每个用例检查四件事：

1. 编译结果与预期一致（编译成功，或报出指定的稳定诊断码）；
2. 运行时输出逐行一致；
3. 运行结果一致（退出值 = main 的返回值，或指定的运行时陷阱码）；
4. 优化模式与未优化模式（--no-opt）的输出、退出值完全一致（差分检查）。

实现方式为进程内调用 ``minilang.compile_source`` 与 ``minilang.vm.execute``，
不启动任何子进程，因此不依赖管道、在受限环境里也能跑。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from minilang import compile_source  # noqa: E402
from minilang.vm import execute  # noqa: E402

CASES_DIR = Path(__file__).resolve().parent

# 期望结果表。键为文件名，值说明：
#   out   : 期望的 stdout 行（不含换行）
#   exit  : 期望退出值（main 的返回值）
#   error : 期望的编译期错误码（此时不执行）
#   trap  : 期望的运行时陷阱码（此时 out 是陷阱前已产生的输出）
EXPECTED = {
    # ---------- 简单组 ----------
    "s1_hello.ml": {"out": ["42", "true", "false", "hello, minilang"], "exit": 0},
    "s2_precedence.ml": {"out": ["14", "20", "14", "2", "-3", "-1", "1", "5", "3", "true"], "exit": 0},
    "s3_if_else.ml": {"out": ["large", "flag is true"], "exit": 0},
    "s4_while_sum.ml": {"out": ["15"], "exit": 15},
    "s5_string_eq.ml": {"out": ["true", "false", "true", "true", "true", "true"], "exit": 0},
    # ---------- 中等组 ----------
    "m1_factorial.ml": {"out": ["3628800", "3628800", "1"], "exit": 0},
    "m2_mutual_recursion.ml": {"out": ["true", "false", "false", "true"], "exit": 0},
    "m3_gcd.ml": {"out": ["21", "6", "1"], "exit": 0},
    "m4_scope_shadow.ml": {"out": ["1", "2", "3", "2", "1"], "exit": 0},
    "m5_primes.ml": {
        "out": ["2", "3", "5", "7", "11", "13", "17", "19", "23", "29", "10"],
        "exit": 0,
    },
    # ---------- 复杂组 ----------
    "c1_collatz.ml": {"out": ["111", "0", "118"], "exit": 0},
    "c2_int64_bounds.ml": {
        "out": [
            "9223372036854775807",
            "-9223372036854775808",
            "-9223372036854775808",
            "9223372036854775807",
            "0",
            "-3",
            "-1",
            "-3",
            "1",
        ],
        "exit": 0,
    },
    "c3_shortcircuit.ml": {
        "out": ["false", "true", "3", "true", "4", "true", "false", "true"],
        "exit": 0,
    },
    "c4_tree_recursion.ml": {"out": ["6765", "0", "9"], "exit": 0},
    # ---------- 运行时陷阱组 ----------
    "t1_div_zero.ml": {"out": ["before trap"], "trap": "E_DIV_ZERO"},
    "t2_int64_min_div.ml": {"out": ["before trap"], "trap": "E_ARITH_OVERFLOW"},
    # ---------- 编译期错误组 ----------
    "e1_use_before_init.ml": {"error": "E_UNINITIALIZED"},
    "e2_condition_not_bool.ml": {"error": "E_CONDITION_TYPE"},
    "e3_missing_return.ml": {"error": "E_MISSING_RETURN"},
    "e4_syntax_err.ml": {"error": "E_PARSE_EXPECTED"},
    "e5_dup_var.ml": {"error": "E_DUP_VARIABLE"},
}

# 执行顺序：由简单到复杂，最后是陷阱与错误组。
ORDER = [
    "s1_hello.ml",
    "s2_precedence.ml",
    "s3_if_else.ml",
    "s4_while_sum.ml",
    "s5_string_eq.ml",
    "m1_factorial.ml",
    "m2_mutual_recursion.ml",
    "m3_gcd.ml",
    "m4_scope_shadow.ml",
    "m5_primes.ml",
    "c1_collatz.ml",
    "c2_int64_bounds.ml",
    "c3_shortcircuit.ml",
    "c4_tree_recursion.ml",
    "t1_div_zero.ml",
    "t2_int64_min_div.ml",
    "e1_use_before_init.ml",
    "e2_condition_not_bool.ml",
    "e3_missing_return.ml",
    "e4_syntax_err.ml",
    "e5_dup_var.ml",
]


def compile_once(path: Path, optimize: bool):
    """编译并（如果编译成功）执行一次，返回 (错误码列表, 输出行, 退出值, 陷阱码)。"""
    source = path.read_text(encoding="utf-8")
    result = compile_source(source, filename=path.name, optimize=optimize)
    errors = [d.code for d in result.diagnostics if d.severity == "error"]
    if errors:
        return errors, [], None, None

    buffer = io.StringIO()
    run = execute(result.bytecode, output=buffer)
    lines = buffer.getvalue().splitlines()
    trap = run.runtime_diagnostic.code if run.runtime_diagnostic else None
    return [], lines, run.exit_code, trap


def check(name: str, expected: dict) -> list[str]:
    """返回失败原因列表，空列表表示通过。"""
    path = CASES_DIR / name
    problems: list[str] = []

    fast = compile_once(path, optimize=True)
    slow = compile_once(path, optimize=False)

    # 4. 双模式差分：错误码、输出、退出值、陷阱都必须一致
    if fast != slow:
        problems.append(f"优化/未优化结果不一致：{fast!r} != {slow!r}")

    errors, lines, exit_code, trap = fast

    if "error" in expected:
        if not errors:
            problems.append("期望编译失败，但编译通过了")
        elif expected["error"] not in errors:
            problems.append(f"期望错误码 {expected['error']}，实际 {errors}")
        return problems

    if errors:
        problems.append(f"期望编译成功，但报了错误 {errors}")
        return problems

    if "trap" in expected:
        if trap != expected["trap"]:
            problems.append(f"期望陷阱 {expected['trap']}，实际 {trap}")
    elif trap is not None:
        problems.append(f"期望正常结束，但出现运行时陷阱 {trap}")

    if lines != expected["out"]:
        problems.append(f"输出不符：期望 {expected['out']}，实际 {lines}")

    if "exit" in expected and exit_code != expected["exit"]:
        problems.append(f"退出值不符：期望 {expected['exit']}，实际 {exit_code}")

    return problems


def _force_utf8_when_redirected() -> None:
    """重定向到文件/管道时改用 UTF-8，避免 Windows 默认代码页导致乱码。

    输出到真实控制台时保持原样，中文在 GBK 控制台上仍然正常显示。
    """
    stream = sys.stdout
    try:
        if stream.isatty():
            return
    except (AttributeError, ValueError):
        return
    try:
        stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def main() -> int:
    _force_utf8_when_redirected()
    print("MiniLang 测试用例批量执行")
    print(f"用例目录：{CASES_DIR}")
    print("=" * 72)

    passed = 0
    failed = 0
    for name in ORDER:
        expected = EXPECTED[name]
        problems = check(name, expected)
        if problems:
            failed += 1
            print(f"[FAIL] {name}")
            for problem in problems:
                print(f"       {problem}")
        else:
            passed += 1
            if "error" in expected:
                summary = f"编译期错误 {expected['error']}"
            elif "trap" in expected:
                summary = f"运行时陷阱 {expected['trap']}"
            else:
                summary = f"退出值 {expected['exit']}，输出 {len(expected['out'])} 行"
            print(f"[PASS] {name:<26} {summary}")

    print("=" * 72)
    print(f"总计 {passed + failed} 个用例：通过 {passed}，失败 {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
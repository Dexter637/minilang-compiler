# MiniLang 测试用例集

本目录是一批**可直接执行的 MiniLang 程序**及其**已验证的正确结果**，用于测试编译器、优化器、字节码验证器和 VM 的功能。所有期望值都是这些文件在真实运行中产生的输出，不是推算出来的。

## 一、三种使用方式

### 1. 批量执行（推荐，自动比对）

```console
python testcases/run_cases.py
```

它会用 Python API 在进程内逐个编译并执行，检查四件事：

1. 编译结果是否符合预期（成功，或报出指定的稳定诊断码）；
2. 运行时输出是否逐行一致；
3. 退出值（= `main` 的返回值）或运行时陷阱码是否一致；
4. **优化模式与 `--no-opt` 模式的输出、退出值是否完全一致**（差分检查）。

全部通过时最后一行是 `总计 21 个用例：通过 21，失败 0`，退出码 0。

> 若在 Windows 上输出中文乱码，先执行 `chcp 65001` 切到 UTF-8 代码页再运行；或设置环境变量 `PYTHONIOENCODING=utf-8`。

### 2. 命令行逐个跑

```console
python -m minilang.cli run testcases\s1_hello.ml
python -m minilang.cli run --no-opt testcases\c2_int64_bounds.ml
python -m minilang.cli check testcases\e1_use_before_init.ml
```

### 3. 网页工作台里跑

先 `web\start-workbench.bat` 启动，把任意 `.ml` 文件内容粘进编辑器，点「检查」或「运行」即可。

## 二、结果表

说明：

- `print` 每次输出**一行**，下表的「期望输出」按行列出，`/` 表示换行；
- **退出值**即 `main` 返回的 `int`（`void main` 为 0），也就是进程退出码；
- 运行时陷阱与编译期错误，CLI 的进程退出码都是 **1**。

### 简单组

| 文件 | 覆盖点 | 期望输出 | 退出值 |
|---|---|---|---|
| `s1_hello.ml` | `print` 三种类型 | `42` / `true` / `false` / `hello, minilang` | 0 |
| `s2_precedence.ml` | 优先级、括号、一元 `+ -`、除法截断、余数符号 | `14` / `20` / `14` / `2` / `-3` / `-1` / `1` / `5` / `3` / `true` | 0 |
| `s3_if_else.ml` | `if` / `else if` 链、`bool` 变量作条件 | `large` / `flag is true` | 0 |
| `s4_while_sum.ml` | `while` 累加 1..5 | `15` | **15** |
| `s5_string_eq.ml` | 字符串相等（空串、中文、转义、`!=`） | `true` / `false` / `true` / `true` / `true` / `true` | 0 |

### 中等组

| 文件 | 覆盖点 | 期望输出 | 退出值 |
|---|---|---|---|
| `m1_factorial.ml` | 递归阶乘 vs 循环阶乘、`factorial(0)` | `3628800` / `3628800` / `1` | 0 |
| `m2_mutual_recursion.ml` | 互递归 + **前向引用**（`is_even` 里调后面的 `is_odd`） | `true` / `false` / `false` / `true` | 0 |
| `m3_gcd.ml` | 欧几里得算法、循环内声明局部变量 | `21` / `6` / `1` | 0 |
| `m4_scope_shadow.ml` | 嵌套块作用域与三层变量遮蔽 | `1` / `2` / `3` / `2` / `1` | 0 |
| `m5_primes.ml` | 嵌套 `while` + bool 函数 + 提前 `return` | `2` / `3` / `5` / `7` / `11` / `13` / `17` / `19` / `23` / `29` / `10` | 0 |

> `m5` 最后一行 `10` 是「30 以内质数个数」。

### 复杂组

| 文件 | 覆盖点 | 期望输出 | 退出值 |
|---|---|---|---|
| `c1_collatz.ml` | 考拉兹步数（`while` + 奇偶分支） | `111` / `0` / `118` | 0 |
| `c2_int64_bounds.ml` | 64 位边界：回绕、`INT64_MIN` 字面量、除法/余数符号矩阵 | `9223372036854775807` / `-9223372036854775808` / `-9223372036854775808` / `9223372036854775807` / `0` / `-3` / `-1` / `-3` / `1` | 0 |
| `c3_shortcircuit.ml` | 短路求值：被跳过的一侧不执行（含除零）、`&&`/`\|\|` 四种组合 | `false` / `true` / `3` / `true` / `4` / `true` / `false` / `true` | 0 |
| `c4_tree_recursion.ml` | 树形递归 `fib`、双递归 `ackermann`（自调用作实参） | `6765` / `0` / `9` | 0 |

> `c2` 的第 3、4 行验证溢出**回绕**：`INT64_MAX + 1` 得 `INT64_MIN`，`INT64_MIN - 1` 得 `INT64_MAX`；第 5 行验证 `INT64_MIN % -1 == 0`（不陷阱）。

### 运行时陷阱组

| 文件 | 覆盖点 | 陷阱前输出 | 期望陷阱码 |
|---|---|---|---|
| `t1_div_zero.ml` | 除零 | `before trap` | `E_DIV_ZERO` |
| `t2_int64_min_div.ml` | `INT64_MIN / -1` 溢出 | `before trap` | `E_ARITH_OVERFLOW` |

CLI 表现（stderr，进程退出码 1）：

```text
runtime error E_DIV_ZERO in main@16: division by zero
runtime error E_ARITH_OVERFLOW in main@16: signed division overflow
```

注意：陷阱发生在执行时，**已产生的输出必须保留**（所以期望输出里有 `before trap`）。

### 编译期错误组

| 文件 | 覆盖点 | 期望诊断码 | 位置 |
|---|---|---|---|
| `e1_use_before_init.ml` | 读取未初始化的局部变量 | `E_UNINITIALIZED` | 4:11 |
| `e2_condition_not_bool.ml` | 条件不是 `bool`（无隐式转换） | `E_CONDITION_TYPE` | 3:9 |
| `e3_missing_return.ml` | 非 void 函数存在未返回路径 | `E_MISSING_RETURN` | 2:17 |
| `e4_syntax_err.ml` | 缺少分号 | `E_PARSE_EXPECTED` | 4:5 |
| `e5_dup_var.ml` | 同作用域重复声明 | `E_DUP_VARIABLE` | 4:5 |

CLI 表现（stderr，退出码 1）形如：

```text
testcases\e1_use_before_init.ml:4:11: error: E_UNINITIALIZED: 'x' may be uninitialized
```

编译失败时不执行程序，因此没有 stdout。

## 三、建议的测试路线

1. **先跑批量执行器**，确认环境正常且 21 个用例全 PASS；
2. **再用 CLI 单跑** `s4_while_sum.ml`，用 `echo %ERRORLEVEL%`（cmd）或 `$LASTEXITCODE`（PowerShell）确认退出值是 `15`；
3. **跑陷阱用例** `t1_div_zero.ml`，确认 stdout 有 `before trap`、stderr 有陷阱码、退出码为 1；
4. **跑错误用例** `e1`–`e5`，确认诊断码与行列位置，并验证 `check` 不做任何执行；
5. **做差分测试**：对任一可运行用例，比较 `run` 与 `run --no-opt` 的输出和退出码，必须完全一致（批量执行器已自动做这一步）;
6. **在网页工作台里**打开 `c2_int64_bounds.ml`，切换优化开关前后运行，输出应不变；再改一个字符，确认旧产物被标记过期且下载按钮禁用。
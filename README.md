# MiniLang 编译器

> 本仓库实现了一门名为 **MiniLang** 的小型静态类型编程语言（类 C 语法），配套一个从零手写的编译器与栈式虚拟机，以及一个可在本机浏览器里编写、检查、运行程序的中文图形工作台。
>
> 实现语言为 Python 3.11+，且仅依赖标准库；字节码为自定义的 `MLBC` 容器，由 Python 虚拟机执行。

---

## 一、快速开始

### 1. 环境需求

| 需求 | 是否必需 | 说明 |
|---|---|---|
| **Windows** | 一键脚本必需 | `start-workbench.bat` 是批处理脚本；其他系统见「二、手动安装与启动」 |
| **Python 3.11 或更高** | **必需** | 编译器本体用它实现；本机实测 3.12.4。`python` 或 `py` 需在 PATH 中 |
| **Node.js 22.12+ 与 npm** | 一般**不需要** | 仅当要**重新构建**前端页面时才需要。仓库已附带构建好的页面产物，正常启动不需要 Node.js |
| 现代浏览器 | 必需 | 用于打开工作台页面（Edge / Chrome 等） |
| 网络 | 不需要 | 全部本机运行，服务只监听 `127.0.0.1`，不访问外网 |

### 2. 一键启动（Windows）

**双击 `web\start-workbench.bat` 即可。**

脚本会自动完成：定位项目根目录 → 找可用的 Python → 前端产物缺失时才构建 → 需要时才安装 Python 包 → 启动本机服务并**自动打开浏览器**。

页面地址：<http://127.0.0.1:8765/>

### 3. 脚本参数

在命令行里调用时可以带参数：

```bat
web\start-workbench.bat                  :: 默认 8765 端口
web\start-workbench.bat --port 9000      :: 指定端口
web\start-workbench.bat --rebuild        :: 强制重新构建前端（npm ci + npm run build）
web\start-workbench.bat --install        :: 强制执行 python -m pip install -e .
web\start-workbench.bat --check          :: 只打印环境检查结果，不构建、不安装、不启动
```

`--check` 是最安全的试跑方式，输出类似：

```text
[1/5] repo root : D:\workspace\bianyiqi
[2/5] python    : python   Python 3.12.4
[3/5] assets    : already built, skip
[4/5] package   : importable, skip pip install
[5/5] launch    : python -m minilang.cli ui --port 8765
```

### 4. 停止

关闭那个命令行窗口，或按 `Ctrl+C`。脚本结束时会打印退出码。

### 5. 常见问题

- **提示 `minilang.exe` 不在 PATH**：用户级 Python 安装可能把 `minilang.exe` 放进不在 `PATH` 的 Scripts 目录。脚本已自动回退为 `python -m minilang.cli ui`，功能完全一致；也可以把提示的 Scripts 目录加入 `PATH`。
- **端口被占用**：换一个端口，`web\start-workbench.bat --port 9000`。
- **浏览器没自动打开**：手动访问 <http://127.0.0.1:8765/>。
- **提示需要 Node.js**：说明前端产物缺失而触发了构建。要么装 Node.js 22.12+，要么恢复 `minilang\web_static\` 目录。
- **报 Python 版本过低**：升级到 3.11+。

---

## 二、手动安装与启动

### 安装并验证 CLI

在本目录下：

```console
python -m pip install -e .
minilang check examples/factorial.ml
minilang run examples/factorial.ml
minilang compile examples/factorial.ml -o factorial.mlbc
```

### 构建并启动图形工作台

```console
cd web
npm ci
npm run build
cd ..
python -m pip install -e .
minilang ui
```

服务只绑定 `127.0.0.1`，页面与编译器 API 由同一源提供。构建完产物之后，生产工作台只使用 Python 标准库，不需要 Node.js。

若 `minilang` 命令不可用，用等价方式启动：

```console
python -m minilang.cli ui
```

### 前端开发模式

改界面时先起后端：

```console
python -m minilang.web --api-only --port 8765
```

再在 `web/` 下运行 `npm run dev`（Vite 使用 `127.0.0.1:5173`，并把 `/api` 代理到 Python 服务）。

---

## 三、项目介绍

### 一门能真正跑的小语言

MiniLang 支持类型 `int` / `bool` / `string` / `void`，函数与递归、词法块、局部变量、`if`/`else`、`while`、算术与比较、短路 `&&`/`||`，以及内建输出 `print`。

```c
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    print(factorial(6));   // 输出 720
    return 0;
}
```

`main` 的 `int` 返回值会成为进程退出码。

### 一条完整的编译流水线

```text
源码 .ml
  → 词法分析(lexer)      tokens + 源码位置
  → 语法分析(parser)     AST
  → 语义分析(sema)       类型检查 / 作用域 / 槽位 / 确定赋值 / 返回路径
  → 中间表示(TAC)        三地址码
  → 控制流图(CFG)        每函数一张图
  → 数据流分析 + 优化     常量传播、常量折叠、CSE、死代码消除、CFG 清理
  → 字节码汇编            MLBC 容器（带版本号）
  → 字节码验证器          执行前拒绝非法栈高/类型/分支/槽位
  → 栈式虚拟机(VM)        调用帧、递归、运行时陷阱
```

每个阶段都产出**可观察**的结果：`--dump-ast`、`--dump-ir`、`--dump-bytecode` 能直接看到中间产物；优化与未优化两种模式的结果必须逐字一致，这也是本项目的核心测试手段。

### 一个本机图形工作台

- CodeMirror 6 编辑器，MiniLang 语法高亮、行号、撤销重做、括号匹配、四空格缩进；
- 载入内置示例（递归阶乘、条件与循环），打开/保存本地 `.ml` 文件，草稿存浏览器本地；
- **检查**（只编译不执行）与**运行**（看 stdout、退出值、运行时陷阱）；
- 诊断列表带稳定错误码与行列位置，点击可跳转到源码对应位置；
- AST / IR / 字节码三个检查标签，可下载 `.mlbc` 字节码文件；
- 优化开关；源码一改，旧产物立即标记过期且禁止下载；
- 桌面端左右布局，窄屏自动改为上下布局。

### 一个 Lean 4 形式化内核

`lean/` 目录是与 Python 工程同语义的 Lean 4 形式化内核（Lean 4.33.1，仅依赖 core，不引入 Mathlib），按课程任务书四阶段组织，全部定理经 Lean 内核完整校验（无 sorry）：

| 阶段 | 模块 | 核心结论 |
|---|---|---|
| 一 | `Stage1/Arith.lean` | `inductive Expr`（算术+布尔十构造子）、关联列表环境、`eval`/`beval` 双求值器与环境引理 |
| 二 | `Stage2/Optimize.lean` | **`optimize_sound`**：常量折叠与代数化简保持 `eval` 语义（结构归纳，全称定理） |
| 三 | `Stage3/Stmt.lean` | 状态/异常单子解释器 + 大步操作语义 `Eval`，**双向一致性**（`eval_iff_runF`） |
| 四 | `Stage4/Instr.lean` | 栈式 VM ISA + 编译器 + **`compile_correct`**：编译产物终态与源语义严格一致 |

在 `lean/` 下执行 `lake build` 即构建全部模块并运行各阶段 `#eval` 冒烟用例；`docs/` 内含四份阶段实验报告（DOCX/PDF 及生成脚本）。

### 目录结构

| 路径 | 内容 |
|---|---|
| `minilang/` | 编译器与 VM 全部源码（词法/语法/语义/TAC/CFG/优化/字节码/验证器/VM/CLI/Web 服务） |
| `minilang/tests/` | Python 回归测试 |
| `minilang/web_static/` | 前端构建产物（随包发布，用户无需 Node.js） |
| `web/` | 前端源码（React + TypeScript + Vite）及**一键启动脚本** `start-workbench.bat` |
| `lean/` | Lean 4 形式化内核（四阶段，见上） |
| `docs/` | 四份阶段实验报告（DOCX/PDF）与生成脚本 |
| `tools/` | 实验报告生成辅助脚本与插图 |
| `examples/` | 示例程序 `factorial.ml`、`control_flow.ml` |
| `testcases/` | 21 个带预期结果的测试用例、批量执行器 `run_cases.py`（见 [testcases/README.md](testcases/README.md)） |

---

## 四、语言摘要与边界

- **类型**：`int`（有符号 64 位，溢出按 2^64 回绕）、`bool`、`string`（仅用于输出与相等比较）、`void`（仅作返回类型）。
- **无隐式转换**：条件必须是 `bool`（`if (1)` 是错误，要写 `if (1 != 0)`）。
- **整数**：除法向零截断；余数符号跟随被除数；`/0`、`%0`、`INT64_MIN / -1` 是**运行时陷阱**；`INT64_MIN % -1` 结果为 `0`。
- **确定赋值**：局部变量读前必须已赋值，这是编译期错误，不是未定义行为。
- **程序入口**：有且仅有一个不带参数的 `int main()` 或 `void main()`。
- **v1 明确不支持**：指针、数组、结构体、全局变量、闭包、模块/导入、异常、`break`/`continue`、`for`、隐式转换、字符串拼接、源码级函数值。

完整规则（含 EBNF、优先级、诊断类别、容量上限、测试用例矩阵）见 [LANGUAGE-REFERENCE.md](LANGUAGE-REFERENCE.md) 与 [MiniLang-Compiler-Spec.md](MiniLang-Compiler-Spec.md)。

---

## 五、命令行用法

```console
minilang check   examples/factorial.ml                     # 只做检查
minilang run     examples/factorial.ml                     # 编译并执行
minilang compile examples/factorial.ml -o factorial.mlbc   # 生成字节码文件
minilang ui [--port 8765]                                  # 启动图形工作台
```

可选：`--no-opt`（关闭优化）、`--dump-ast`、`--dump-ir`、`--dump-bytecode`。用 `--no-opt` 可以对比基线与开启优化后的流水线结果。

---

## 六、Python API

```python
from minilang import compile_source
from minilang.vm import execute

compiled = compile_source("int main() { print(42); return 0; }")
if compiled.diagnostics:
    for diagnostic in compiled.diagnostics:
        print(diagnostic)
else:
    result = execute(compiled.bytecode)
    print(result.output, end="")
```

`compile_source` 返回已完成的产物与诊断。`execute` 接受一个 `BytecodeProgram`；`minilang.bytecode` 中的 `serialize` 与 `deserialize` 负责转换版本 1 容器。

只用 Python 标准库，无第三方运行时依赖；VM 带步数上限（默认 1000 万步）与字节码验证，适合作为受控的表达式/脚本执行引擎。

---

## 七、文档索引

| 文档 | 内容 |
|---|---|
| [MiniLang-Compiler-Spec.md](MiniLang-Compiler-Spec.md) | 技术规格（权威基准：语义、语法、字节码、VM） |
| [LANGUAGE-REFERENCE.md](LANGUAGE-REFERENCE.md) | 语言规则速查 + 测试用例矩阵 |
| [FRONTEND-DEV.md](FRONTEND-DEV.md) | 图形工作台的前端开发规范与 API 契约 |
| [IEEE模板规范.md](IEEE模板规范.md) | IEEE Transactions 中文课程论文排版规范（自教师模板逐项提取） |
| [HANDOFF.md](HANDOFF.md) | 项目交接、开发阶段与验收记录（含四阶段形式化内核完成记录） |
| [docs/](docs/) | 四份阶段实验报告：任务描述、设计决策、核心代码、证明思路、运行验证、工程对照 |
| [testcases/README.md](testcases/README.md) | 测试用例集：覆盖点、已验证的正确输出与退出值 |

---

## 八、当前状态

编译器核心与 v1 图形工作台均已完成并通过验收：Python 回归测试 89 项、前端测试 13 项、生产构建与打包资源检查通过，实际浏览器端到端流程已验证（阶乘示例输出 `720`、条件循环示例输出 `sum is ten`）。

四阶段 Lean 4 形式化内核亦已完成，形成「工程实现 + 形式化证明」的双载体结构：`optimize_sound`（优化等价性，里程碑 1）、解释器与大步语义的双向一致、`compile_correct`（端到端编译正确性，里程碑 2）均通过 Lean 内核校验；改造全程遵守最小破坏性原则（Python 工程零修改），双门禁（Python 回归 89/89、`lake build` 零错误）保持绿色。课程论文与实验报告均已随内核更新。

实现语言为 Python 3.11+ 且仅使用标准库；前端依赖锁定在 `web/package-lock.json`；形式化内核依赖 Lean 4.33.1 工具链（`lean/lean-toolchain` 已固定版本）。
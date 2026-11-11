# MiniLang 编译器 — 技术规格

**状态：** 可交接基线（v1.0）
**实现语言：** Python 3.11+
**目标：** 由 Python 虚拟机执行的自定义栈式字节码
**范围：** 先完成编译器核心与 VM；可视化明确推迟。

## 1. 目标与非目标

为一门类 C 的静态类型语言构建一个小型、确定性的编译器。首个版本支持函数、词法块、局部变量、标量表达式、条件、循环、递归，以及一个小的内建打印设施。流水线：源码 → tokens → AST → 语义分析 → 类型化 AST → TAC → 每函数 CFG → 数据流与优化 → 字节码 → VM。

v1 不在范围内：指针、数组、结构体、闭包、模块/导入、异常、动态类型、垃圾回收的堆对象、本机代码，以及交互式可视化。整数为有符号 64 位；布尔与整数是不同的类型；字符串是仅用于输出的 UTF-8 常量。

## 2. 规范性设计决策

- 所有函数声明都在顶层，并且在分析任何函数体之前全部收集完毕。支持前向调用与互递归。块内的函数声明是语法错误。
- 程序有且仅有一个不带参数的 `int main()` 或 `void main()`。入口从它开始；其返回值成为进程退出码（`void` 表示 0）。函数表最多支持 65,535 个函数（索引 0..65,534）；每个函数最多支持 255 个参数和 65,535 个局部槽（含参数）。编译器在语义分析期间以稳定诊断拒绝超限；编码器绝不能截断。
- 类型：`int`、`bool`、`string`、`void`。`void` 只能作为函数返回类型；变量与参数不能是 void。无隐式转换。条件要求 bool。`int` 运算符要求 int 操作数；比较结果为 bool；相等要求相同的非 void 类型。字符串按解码后的 Unicode 标量序列进行相等比较，并支持输出，但不支持拼接；空字符串合法。标识符为 ASCII：`[A-Za-z_][A-Za-z0-9_]*`；关键字为保留字。
- 局部变量在读取前必须已初始化。声明可以带初始化器；不带时即为未初始化。确定赋值会在所有可达控制流路径上检查。参数与全局变量在函数入口即已初始化。v1 中没有全局变量（"全局"一词指的是程序范围的函数声明）。
- 非 void 函数必须在每条可达路径上都返回值。`return;` 只能出现在 void 函数中；`return expr;` 必须与声明的返回类型匹配。void 函数执行到末尾会隐式返回。非 void 函数执行到末尾是编译期错误。
- `&&` 与 `||` 短路求值，且从左到右求值。`!` 是布尔取反。`if` 与 `while` 的条件每次测试执行一次。
- 整数除法向零截断。余数为 `a - trunc(a/b) * b`，因此符号与被除数相同或为零。除零或对零取余在运行时陷阱。`INT64_MIN / -1` 会溢出陷阱。算术按 2^64 取模回绕后按有符号补码解释；比较为有符号比较。这使溢出行为有定义，从而允许常量折叠与 VM 保持一致。
- 词法作用域：参数与函数体最外层块中的声明共享同一个作用域；嵌套块引入新的作用域。同作用域内重复声明是错误；内层作用域可以遮蔽外层名字。函数占用独立的命名空间；局部变量不能被调用，函数名不能当作值使用。
- 变量存储为每函数槽位，按声明顺序确定性分配，参数排在前面（索引 0..n-1）。被遮蔽的声明获得不同的槽位。v1 中槽位索引永不复用。临时值在 TAC 中与局部槽分离，并在降级到字节码时映射为 VM 操作数栈上的值。
- `break` 与 `continue` 不包含在 v1 中，以避免对控制流做出含糊承诺；只在后续语言版本中添加。

## 3. 源语法（EBNF）

终结符以引号表示。`IDENT`、`INT_LITERAL`、`STRING_LITERAL` 与 `EOF` 来自词法分析器。注释（`//...`、`/*...*/`）与空白被忽略。声明与语句按所示要求分号。

```ebnf
program       = { function_decl }, EOF ;
function_decl = type, IDENT, "(", [ parameters ], ")", block ;
parameters    = parameter, { ",", parameter } ;
parameter     = type_nonvoid, IDENT ;
type          = type_nonvoid | "void" ;
type_nonvoid  = "int" | "bool" | "string" ;
block         = "{", { statement }, "}" ;
statement     = block
              | type_nonvoid, IDENT, [ "=", expression ], ";"
              | IDENT, "=", expression, ";"
              | expression, ";"
              | "if", "(", expression, ")", statement, [ "else", statement ]
              | "while", "(", expression, ")", statement
              | "return", [ expression ], ";"
              | ";" ;
expression    = logical_or ;
logical_or    = logical_and, { "||", logical_and } ;
logical_and   = equality, { "&&", equality } ;
equality      = comparison, { ("==" | "!="), comparison } ;
comparison    = additive, { ("<" | "<=" | ">" | ">="), additive } ;
additive      = multiplicative, { ("+" | "-"), multiplicative } ;
multiplicative= unary, { ("*" | "/" | "%"), unary } ;
unary         = ("!" | "-" | "+"), unary | primary ;
primary       = INT_LITERAL | STRING_LITERAL | "true" | "false"
              | IDENT, [ "(", [ arguments ], ")" ]
              | "(", expression, ")" ;
arguments     = expression, { ",", expression } ;
```

赋值是一种语句形式，而不是表达式。赋值语句的目标是单个标识符，其右侧是普通表达式，因此链式赋值在语法上不可能成立。其他表达式语句可以出现并丢弃结果，包括纯计算。空语句 `;` 可以出现。函数调用的实参个数与实参类型在降级之前的语义分析阶段检查。解析器对声明/语句使用递归下降，对表达式使用 Pratt 解析。绑定力（从低到高）：赋值 1（右结合）、`||` 2、`&&` 3、相等 4、比较 5、加减 6、乘除模 7、前缀 8、调用 9。链式比较按左结合解析，并按普通比较做类型检查（因此 `a < b < c` 会失败，因为 bool 不能与 int 比较）。

## 4. 词法分析与源位置

Token 模式：`Token(kind: TokenKind, lexeme: str, value: object|None, span: Span)`。`Span(start_offset, end_offset, start_line, start_column, end_line, end_column)` 使用从零开始的 offset 和从一开始的行列号。关键字为保留字。十进制整数字面量必须落在有符号 64 位正数范围内；一元负号仅在作为 `-` 的直接操作数时才允许 2^63 这一量级，从而得到 `INT64_MIN`。字符串支持 `\\`、`\"`、`\n`、`\r`、`\t`；非法转义、未结束的字符串/注释以及非法字符都是词法错误。

## 5. AST 模式

每个节点都携带 `span`。推荐使用不可变的 dataclass。语义分析通过只读侧表附加 `inferred_type` 与绑定 ID，而不是修改语法节点。

- `Program(functions: list[FunctionDecl])`
- `FunctionDecl(name, return_type, params: list[Param], body: Block)`；`Param(name, type)`
- 语句：`Block(statements)`、`VarDecl(name, type, initializer?)`、`ExprStmt(expr)`、`IfStmt(condition, then_branch, else_branch?)`、`WhileStmt(condition, body)`、`ReturnStmt(value?)`、`EmptyStmt`
- 表达式：`IntLiteral(value)`、`BoolLiteral(value)`、`StringLiteral(value)`、`NameExpr(name)`、`UnaryExpr(op, operand)`、`BinaryExpr(op, left, right)`、`AssignExpr(name, value)`、`CallExpr(callee_name, args)`

解析器绝不会构造对任意表达式的调用：只有标识符调用是合法的。每个声明/引用解析到一个 `Symbol(id, name, type, kind, slot, span)`；每次调用解析到一个 `FunctionSymbol(name, param_types, return_type, function_index)`。

## 6. 语义分析与确定赋值

第 1 遍注册所有函数签名，拒绝重复的名字/签名，并验证 `main`。第 2 遍用嵌套作用域检查每个函数体，分配槽位，解析名字/调用，检查类型与实参数，并执行确定赋值分析。降级到 CFG 之后，返回路径验证会检查合成的正常退出边是否可达：任何在非 void 函数中可达的贯穿路径都是错误；没有可达出口的无限循环不需要额外的 return。到达正常退出的 void 函数会获得隐式 return。参数在入口处被赋值。局部变量在声明处进入作用域；其初始化器在把它标记为已初始化之前检查，因此 `int x = x;` 会失败。赋值在检查右侧之后才把目标标记为已初始化。在分支汇合处，已赋值集合取各可达前驱的交集；缺少 else 分支时贡献的是进入该分支时的集合。while 循环体可能执行零次，因此其中的赋值不建立循环之后的初始化。不可达语句仍会被解析并做类型检查，但不影响可达性/返回证明。在可以安全恢复的地方累积诊断；只要存在任何错误，代码生成即停止。

## 7. TAC 中间表示

三地址码使用带类型的虚拟寄存器（`v0...`）和显式的基本块标签。指令是记录 `(op, dest?, args, type?, span?)`。函数参数与局部变量的读写使用已解析的槽位 ID；表达式结果使用虚拟寄存器。核心操作：

- `CONST dest, value, type`；`LOAD_SLOT dest, slot`；`STORE_SLOT slot, src`
- `NEG dest, src`；`NOT dest, src`；`ADD/SUB/MUL/DIV/MOD dest, lhs, rhs`
- `EQ/NE/LT/LE/GT/GE dest, lhs, rhs`
- `CALL dest?, function_index, [arg_regs]`（实参从左到右求值；void 调用没有目标）
- `PRINT src`；`PHI dest, [(pred_label, src)...]`（仅在选择 SSA 转换时；基线不要求 SSA）
- 终结指令：`JUMP label`；`BRANCH cond, true_label, false_label`；`RETURN [src]`；`TRAP message`

基线 TAC 是非 SSA 的：每次赋值写入一个槽，每次读取加载它。`&&`/`||` 降级为分支加一个 bool 结果槽/临时值，绝不使用急切求值的二元运算。表达式保持从左到右的求值顺序。每个基本块必须以恰好一条终结指令结束；终结指令之后不得有任何指令。

## 8. CFG 构建

每个函数一张 CFG，带有入口块与合成的出口块。在每条终结指令之后、以及每个标签目标之前进行切分；为跳转、两个分支目标、以及仅在降级明确发出时才存在的顺序贯穿添加边。返回边指向合成的出口。不可达块保留标记，但被排除在可达性分析之外。校验每个目标、前驱/后继的对称性、终结指令的位置以及可达性。循环由循环体末尾到条件块的回边表示。`if` 的汇合块可以只包含后续代码，除此之外为空。

## 9. 数据流与优化

使用通用的 worklist 引擎，作用于可达的 CFG 块，带方向、边界值、meet 与传递函数。确定性的块顺序与前驱顺序使输出可复现。

**常量传播**是对槽位/寄存器的前向 must 分析，格值为 `UNDEF`（可达执行尚未确立值）、`CONST(c)` 与 `OVERDEFINED`，顺序为 `UNDEF ⊑ CONST(c) ⊑ OVERDEFINED`；不同的常量 meet 得到 `OVERDEFINED`。求解器分别跟踪块可达性与前驱可用性：不可达块被排除在 meet 之外，尚未处理的可达前驱是 `PENDING`，而不是 `UNDEF`。入口处参数为 `OVERDEFINED`（运行时输入），其他局部变量为 `UNDEF`（除非已确定赋值，否则读取在静态阶段已被拒绝）；临时值从 `UNDEF` 开始。把其他可达块的输入初始化为 meet 单位元 `UNDEF`，然后处理确定性的 worklist，只要输出或可达性发生变化就把后继重新入队。`PENDING` 会阻止改写，且永远不被当作值。只有在收敛证明每条可达入边都提供同一常量之后，才把读取/表达式改写为 `CONST(c)`。改写之前，断言没有可达使用仍为 `UNDEF`；若存在，则保留原操作，并在调试模式下报告内部失败。不可达前驱绝不会使 meet 降级。在这个有限格上，循环单调收敛。算术遵循 VM 规则；除零与 `INT64_MIN / -1` 不会被折叠为编译错误，而是保留为运行时陷阱。

**活跃性**是对虚拟寄存器的后向 may 分析：`OUT[B] = union(IN[S] for S in succ[B])`；`IN[B] = USE[B] union (OUT[B] - DEF[B])`。调用实参是使用；调用目标是定义。初始阶段不要求槽位活跃性，因为存储对后续加载是可观察的；可选的槽位活跃性可以沿用同样的方程。

优化顺序：（1）表达式/TAC 内的常量折叠，（2）常量传播，（3）仅在基本块内的公共子表达式消除，（4）对未使用的纯结果指令做死代码消除，（5）CFG 清理（不可达块、跳转到下一条指令的移除），重复折叠/传播/死代码消除直到不动点，并设置代数上限与结构收敛检查。调用、print、存储以及可能陷阱的 DIV/MOD 不被视为纯操作；绝不删除或重排它们。CSE 的键包含操作码、操作数 ID 与类型；只有当操作数是不可变 SSA 值时才失效。由于基线 TAC 使用可变槽位，CSE 在一个块内对虚拟寄存器表达式操作，且不跨越存储/调用。为诊断/调试保留源码位置。

## 10. 字节码格式

版本 1 字节码是内存中/可序列化的小端容器。头部：魔数 `MLBC`（4 字节）、格式版本 `u16`（=1）、标志 `u16`、函数数量 `u32`、常量数量 `u32`，然后是常量池与函数记录。整数为小端有符号 i64。字符串为 `u32 byte_length` 加 UTF-8 字节。函数记录：名字常量索引 `u32`、返回类型 `u8`、参数数量 `u16`、局部槽数量 `u16`、最大操作数栈 `u16`、代码长度 `u32`，然后是代码字节。代码采用固定宽度的 1 字节操作码后跟操作数，全部小端；分支目标是该函数内的绝对字节偏移。常量池条目带标签：INT=1+i64、BOOL=2+u8、STRING=3+u32 长度+字节。函数引用使用函数表索引，绝不使用名字。加载器/验证器拒绝畸形的长度、索引、类型与分支目标。

指令集（栈效果）：

| 操作码 | 编码操作数 | 效果 |
|---|---|---|
| `CONST` | const_index:u32 | `+1` |
| `LOAD_LOCAL` | slot:u16 | `+1` |
| `STORE_LOCAL` | slot:u16 | `-1` |
| `POP` | — | `-1` |
| `DUP` | — | `+1` |
| `NEG`、`NOT` | — | `0` |
| `ADD`、`SUB`、`MUL`、`DIV`、`MOD`、`EQ`、`NE`、`LT`、`LE`、`GT`、`GE` | — | `-1` |
| `JUMP` | target:u32 | `0` |
| `JUMP_IF_FALSE` | target:u32 | `-1`（消耗 bool） |
| `CALL` | function:u16, argc:u8 | 非 void 为 `1-argc`，void 为 `-argc` |
| `PRINT` | — | `-1` |
| `RETURN` | has_value:u8 | 消耗可选的结果；终止 |

`CALL` 的实参按从左到右压栈；VM 弹栈到参数时保持顺序。`PRINT` 打印一个 int、bool（`true`/`false`）或 string，并追加换行。无隐式转换。编译器在 void 函数末尾发出 `RETURN 0`。分支必须指向指令边界。

### 10.1 类型元数据、上限与验证器

函数记录编码 `name_index:u32, return_type:u8, parameter_count:u8, parameter_types[parameter_count]:u8, local_slot_count:u16, local_slot_types[local_slot_count]:u8, max_operand_stack:u16, code_length:u32, code[code_length]`。参数类型必须等于前 `parameter_count` 个局部槽类型。类型标签为 INT=1、BOOL=2、STRING=3、VOID=4；VOID 禁止出现在参数/局部槽中。函数数量上限为 65,535，参数上限为 255，槽位上限为 65,535，均在汇编之前产生编译期错误。

容器顺序固定：头部、恰好 `constant_count` 个带标签常量、恰好 `function_count` 条记录，然后是 EOF（尾部多余字节非法）。每个长度在分配/读取之前都会做边界检查；UTF-8 严格；索引与枚举标签做范围检查。内存中的 `BytecodeProgram(constants: tuple[Constant,...], functions: tuple[BytecodeFunction,...], version: int)` 是规范模型；序列化/反序列化是纯转换并精确往返。

验证器先做结构解码，标记指令边界并校验操作数、索引、函数签名、槽位与分支目标。然后对每个函数从 offset 0 开始执行 worklist 抽象解释，状态为 `(stack_types: tuple[Type,...], initialized_locals: bitset)`。参数的局部变量初始即为已初始化。每条指令检查所需的输入类型、更新栈与已初始化位，并把状态传播到后继。条件分支把弹栈后的状态传播到两条边；返回没有后继。在汇合处，栈高度必须匹配，且每个对应类型必须精确匹配；已初始化局部变量集合按交集 meet。如果某个汇合的初始化交集收缩，则重新入队。读取可能未初始化的槽、下溢、类型不匹配、不兼容的汇合、越过代码末尾的贯穿、非法的返回形状或超过栈上限，都会拒绝该函数。调用按逆栈序弹出实参，并与签名类型比较；非 void 调用压入声明的返回类型。不可达字节仍会被结构解码与校验，但抽象执行只从可达指令开始。`max_operand_stack` 必须至少等于观测到的最大值，且不超过配置的实现上限。

## 11. VM 与调用约定

操作数栈由各帧共享。一个帧包含函数索引、指令指针（字节偏移）、`base_stack_index`、局部变量数组，以及调用者的返回位置（隐含在被挂起的调用者帧中）。`base_stack_index` 是 CALL 的实参被移除后调用者的操作数栈高度。CALL 按以下顺序进行：校验目标、实参个数与实参类型；按逆序弹出实参到临时列表；记录已越过 CALL 的调用者 IP；把新帧的 base 设为剩余栈高度；创建帧；按源码顺序用实参初始化被调者的局部变量 0..n-1，其余局部变量初始化为未初始化哨兵值。base 之下的调用者栈不受影响。RETURN 按以下顺序进行：取出可选的结果；要求当前操作数栈高度等于 `base_stack_index`，当且仅当有返回值时再加 1（不得残留临时值）；校验返回类型；丢弃被调者帧；恢复被挂起的调用者；仅对非 void 调用压入结果。在入口处 base 为零。这一不变量防止递归调用消耗或泄漏调用者的值。递归使用普通帧；不要求尾调用。VM 检查类型标签、槽位边界、栈下溢、分支边界、错误的调用实参个数、访问未初始化槽、算术陷阱与指令数上限（可配置，默认 10,000,000），并给出结构化的运行时诊断。入口为 `main`；不支持命令行参数。

运行时诊断携带当前函数与字节码偏移；当提供了可选的 source map 时也包含源码位置，否则明确标记为不可用。

## 12. Python 包与 API

建议的公共 API：

```python
compile_source(source: str, filename: str = "<memory>", *, optimize: bool = True) -> CompilationResult
run_bytecode(program: BytecodeProgram, *, output: TextIO, step_limit: int = 10_000_000) -> RunResult
```

`CompilationResult(bytecode, ast?, diagnostics, ir_text?)`；出错时 bytecode 为 `None`。`Diagnostic(severity, code, message, span, notes=[])`；稳定错误码便于工具使用。内部模块暴露聚焦的函数：

```text
lexer.lex(source, filename) -> (tokens, diagnostics)
parser.parse(tokens) -> (Program|None, diagnostics)
sema.analyze(program) -> (TypedProgram|None, diagnostics)
ir.lower(typed_program) -> ModuleIR
dataflow.analyze(cfg, analysis) -> InOutMap
optimize.run(module_ir, options) -> ModuleIR
bytecode.assemble(module_ir) -> BytecodeProgram
vm.execute(program, entry="main", output=...) -> RunResult
```

任何阶段都不直接打印；诊断/输出通过注入或返回。实现仅使用 Python 标准库；不需要第三方依赖。CLI：`minilang check file.ml`、`minilang compile file.ml -o file.mlbc`、`minilang run file.ml`，可选 `--no-opt`、`--dump-ast`、`--dump-ir`、`--dump-bytecode`。编译只写入请求的输出文件，诊断输出到 stderr；check/compile 成功时退出码为 0，出错时非零。run 把程序输出转发到 stdout、运行时诊断转发到 stderr，并把 main 的 int 结果作为进程状态返回（映射到平台的退出码范围）；void main 返回 0。

## 13. 项目目录树

```text
minilang/
  __init__.py
  cli.py
  source.py          # Span、source map
  diagnostics.py
  tokens.py
  lexer.py
  ast_nodes.py
  parser.py
  typesys.py
  symbols.py
  sema.py
  tac.py
  cfg.py
  lowering.py
  dataflow.py
  optimize.py
  bytecode.py
  verifier.py
  vm.py
  formatting.py
  tests/
    test_lexer.py
    test_parser.py
    test_sema.py
    test_dataflow.py
    test_optimize.py
    test_bytecode.py
    test_vm.py
    test_end_to_end.py
examples/
  factorial.ml
  control_flow.ml
pyproject.toml
README.md
```

## 14. 诊断

错误包含稳定错误码、文件名、行列范围、简洁消息，以及可选的指向声明处的 note。必需类别：词法非法 token/字面量；语法期望 token/未结束的块；重复函数/变量；未解析名字；调用实参个数/类型不匹配；非法操作数/条件；使用未初始化的变量；缺少返回；无效入口点；内部 CFG/字节码畸形；运行时除零/溢出/步数超限。缺失关键语法节点后不要产生级联错误；否则在分号、右花括号或下一个顶层函数处恢复。

### 12.1 跨阶段数据契约

- `TypedProgram(functions: tuple[TypedFunction,...], function_table: tuple[FunctionSymbol,...], source_map: SourceMap)`；每个 `TypedFunction` 包含其声明、已解析符号表、槽位类型元组，以及把 AST 节点 ID 映射到推断类型与已解析符号的只读侧表。语义分析之后不可变。
- `ModuleIR(functions: tuple[FunctionIR,...])`；每个 `FunctionIR` 具有函数索引/签名、槽位类型、有序基本块、入口/出口 ID、虚拟寄存器类型映射与源码位置。CFG 按函数划分，块具有稳定的整数 ID。
- `BytecodeProgram` 是 §10.1 定义、存在于内存中的规范表示；二进制序列化是该模型经过校验的编码。
- `Diagnostic` 具有 severity（`error|warning|note`）、稳定错误码、消息、主 span（合成/内部问题可为空），以及不可变的 notes。`CompilationResult` 保留直到第一个失败阶段为止的每一件已完成产物（`ast`、`typed_program`、`ir`、`bytecode`）；后续产物为 `None`。错误阻断后续阶段；警告不阻断。任何阶段都不修改其输入：优化器返回新的 `ModuleIR`（只允许对不可变节点做结构共享）。
- 接口：`lexer.lex -> LexResult(tokens, diagnostics)`；`parser.parse -> ParseResult(program, diagnostics)`；`sema.analyze -> SemanticResult(typed_program, diagnostics)`；`lowering.lower -> ModuleIR`；`optimize.run -> ModuleIR`；`bytecode.assemble -> BytecodeProgram`；`verifier.verify -> VerificationResult`；`vm.execute -> RunResult(exit_code, output, runtime_diagnostic?)`。各阶段结果按源码顺序保留诊断，次序相同时按稳定错误码排序。

## 15. 测试与验收标准

测试要求覆盖每个词法 token 与转义；Pratt 优先级/结合性；嵌套作用域/遮蔽；前向调用与互递归；静态类型错误；穿过分支与循环的初始化；所有返回规则；短路不求值（包括被跳过一侧的除零）；有符号除法/取余与溢出；CFG 边/终结指令不变量；菱形与循环上的数据流不动点；每项优化与副作用保留；字节码往返/验证器拒绝；VM 栈/调用/递归行为；端到端输出与退出码。

满足以下条件即验收通过：

1. `compile_source` 对合法程序产生确定性字节码，对非法程序产生带源码位置的诊断。
2. 前向声明/调用、互递归、词法遮蔽与递归均可工作。
3. §2 中的所有语义在优化与未优化执行下都成立。
4. 对一致性语料，优化与未优化的程序产生完全相同的输出与退出结果。
5. 验证器在执行前拒绝非法的栈高度/类型、非法槽位/函数/常量/分支，以及畸形的代码。
6. 核心模块与 CLI 在不依赖可视化的情况下可运行；AST/IR/字节码转储可读。

### 15.1 阶段交付门

| 阶段 | 交付物 | 交付门 |
|---|---|---|
| 词法分析 | Token 流与 span | token、注释、转义、畸形输入测试通过 |
| 语法分析 | AST | 语法、优先级、结合性、错误恢复测试通过 |
| 语义分析 | TypedProgram 与槽位 | 作用域、类型、实参数、初始化、返回路径测试通过 |
| IR/CFG | ModuleIR 与每函数 CFG | 表达式/控制流降级与图不变量测试通过 |
| 优化器 | 新的优化后 IR | 数据流不动点测试通过；差分执行与基线一致 |
| 后端 | BytecodeProgram 与序列化器 | 往返、边界、元数据与验证器测试通过 |
| VM | 执行引擎 | 调用、递归、陷阱、输出与退出码测试通过 |

## 16. 里程碑

1. **基础设施：** 包结构、源码 span、诊断、词法分析器；词法测试。
2. **前端：** AST、递归下降/Pratt 解析器、解析诊断；语法测试。
3. **语义：** 函数收集、作用域、类型检查、槽位分配、确定赋值、返回检查。
4. **TAC/CFG：** 带类型降级、短路分支、CFG 校验与转储。
5. **基线后端：** 字节码汇编器/验证器与 VM；调用、帧、递归。
6. **正确性套件：** 关闭优化时的端到端一致性。
7. **分析与优化：** 通用数据流、常量传播、活跃性、折叠、CSE、死代码消除、CFG 清理；与基线做差分检查。
8. **发布整理：** CLI、示例、文档、稳定诊断、序列化字节码兼容性。
9. **后续项目：** 可选的 CFG/AST/优化可视化，作为稳定转储/API 的消费者来设计。

## 17. 已知限制与后续决策

v1 没有全局可变变量、数组、用户自定义类型、break/continue、隐式转换、字符串拼接、源码级函数值、异常处理、二进制中的调试符号，也没有优化器的 SSA 转换。字节码格式有版本号，但最初只在版本 1 内保证兼容。`PRINT` 是一条内建指令，因此属于 VM 契约的一部分。在添加新特性之前，必须同时更新语法、类型规则、AST、TAC、验证器、VM 与一致性测试；不得静默更改 v1 的算术或初始化语义。
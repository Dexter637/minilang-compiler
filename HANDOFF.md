# HANDOFF — MiniLang 四阶段 Lean 4 形式化改造（已完成）

> **状态：全部完成（2026-11-22）。** 四阶段内核、四份阶段 PDF、主实验报告更新均已交付，
> 双门禁终态绿色。本文档其余章节保留为实施过程记录（含设计决策与已知差异），供复查。
> 更新时间：2026-11-22（Asia/Shanghai）

---

## 一、项目使命（一句话）

在 `D:\workspace\bianyiqi` 仓库内，以**最小破坏性**方式新增一个 Lean 4 形式化内核包，完成四阶段编译器课程任务（AST→求值→优化证明→大步语义→代码生成正确性），最终产出**四份阶段 PDF**；现有 Python 编译器**零修改**，89 个单元测试全程保持绿色作为安全网。

## 二、硬性约束（红线，接手人必须遵守）

1. **只增不改**：`minilang/**`、`web/**`、`examples/**`、`pyproject.toml`、`FRONTEND-DEV.md`、`.gitignore` 一个字符都不动。所有新工作只发生在 `lean/`（已建）与 `docs/`（待建）两个新目录。
2. **每个阶段结束必须双门禁**：
   - Gate A：`python -m unittest discover -s minilang/tests -q`（在仓库根目录跑）→ 必须 **89/89 OK**（约 5.5s）。变红即说明现有编译器被破坏，立即排查。
   - Gate B：`lake build`（在 `D:\workspace\bianyiqi\lean` 下跑）→ 必须零错误。
3. **不引 Mathlib**：只依赖 Lean core（`omega`、`simp`、`rw`、`exact`、`induction` 均为 core 自带）。这是已定决策，不为省证明麻烦而破坏。
4. **封面信息代填**（用户已确认授权）：姓名 `刘澎`｜学号 `2411310217`｜专业 `软件工程`｜班级 `软件 z2402`；**得分/阅卷人栏永远留空**。
5. 最终交付物是 **四份分阶段 PDF**（用户已确认），存 `docs/`。

## 三、四阶段任务要求（用户原始任务书摘要）

- **阶段一**：配置 Lean 4/Elan/Lake；`inductive` 定义算术表达式（Add/Sub/Mul/Const）与布尔表达式（Eq/Less/And/Not）AST；定义变量环境 Env（变量名→数值映射+查找）；纯函数 `eval : Expr → Env → Int`。
- **阶段二**（里程碑 1）：`optimize : Expr → Expr`（常量折叠如 `Add (Const 1) (Const 2) → Const 3`；代数化简如消除 `Add e (Const 0)`）；用**结构归纳法**证明 `∀ (env : Env) (e : Expr), eval env (optimize e) = eval env e`；掌握 `simp`/`rw`/`exact` 策略。
- **阶段三**：`inductive Stmt`（Assign/Seq/If-Then-Else/While）；用 StateM + Except 单子重构解释器；用 Inductive Propositions 定义 While 语言**大步操作语义**。
- **阶段四**（里程碑 2）：栈式 VM 的 ISA（Push/Load/Store/BinOp/Jmp/JmpIfFalse 等）；`compile : Stmt → List Instr`；定义 VM 执行语义，证明**运行生成机器码的最终内存状态**与源程序操作语义推导的状态严格一致。

## 四、已完成的工作（接手时的现状）

### 4.1 项目盘点结论（已全部读完现有代码）

现有仓库是一个**完整成熟的 Python 编译器工程**，质量很高：
- 管线：`lexer → parser(Pratt) → sema(类型+确定赋值+可达性) → lowering(TAC/CFG) → optimize(常量传播/折叠/CSE/DCE/分支剪枝) → assemble(栈式字节码) → verifier(类型化抽象解释) → vm`，外加 `cli.py`（check/compile/run/ui）与 `web.py`+`web/`（React+CodeMirror 本机工作台）。
- 测试：`minilang/tests/` 10 个文件 **89 个用例**，含一致性测试（优化前后输出+退出码必须一致）、边界测试（i64 极值/255 参数/65535 槽位/字节码逐前缀截断）、确定性编译测试。**基线实测 89/89 OK**。
- 与四阶段的对应关系：语言设计高度吻合（如 Python 的 `Op` 枚举 `CONST/LOAD_LOCAL/STORE_LOCAL/JUMP/JUMP_IF_FALSE` 与任务书 ISA 几乎一一对应），但任务要求的形式化对象（inductive AST、纯函数 eval、归纳证明、Monad 解释器、大步语义、编译正确性定理）**此前一件都不存在**。性质是"用 Lean 4 把已工程化验证的语言设计重新形式化"。

### 4.2 Lean 侧进度：阶段 0（建包）已完成并验证

```
D:\workspace\bianyiqi\lean\
├─ lean-toolchain        # leanprover/lean4:v4.33.1
├─ lakefile.toml         # name="MiniLang", defaultTargets=["MiniLang"], lean_lib MiniLang
├─ MiniLang.lean         # 模块头注释（各阶段模块说明，import 随实施逐步启用）
├─ lake-manifest.json    # lake 生成
└─ .lake\build\...       # 构建产物
```
- `lake build` 已实测通过（首次 10s）。
- **本机工具链已就绪**：`lean/lake/elan` 均在 `C:\Users\ASUS\.elan\bin\`，版本 Lean 4.33.1（x86_64-w64-windows-gnu）。
- `MiniLang/` 子目录（各阶段 .lean 文件）**尚未创建**——这是接手人的第一步。

### 4.3 用户已确认的决策（不要再来回问）

| 决策点 | 已确认 |
|---|---|
| PDF 形式 | 四份分阶段 PDF（+可选合并总览） |
| Lean 代码位置 | `lean/` 子目录，Python 工程原样保留 |
| 数值语义 | Lean 侧用数学整数 `Int`（证明干净）；与 Python i64 回绕的差异在每份 PDF"工程对照"小节显式声明，i64 形式化列为展望 |
| AST 形态 | 单一 `inductive Expr`（算术+布尔构造子）+ `eval : Expr → Env → Int` 与 `beval : Expr → Env → Bool` 双函数，贴合任务书字面签名 |
| 定理方向 | 单向：大步语义 ⇒ 解释器结果；大步语义 ⇒ VM 最终状态（任务书只要求最终状态一致，不需逐指令轨迹对应） |

## 五、既定实施计划（接手人按此继续）

### Lean 包目标结构

```
lean/MiniLang/
├─ Stage1/Arith.lean      # inductive Expr(Const|Var|Add|Sub|Mul|Eq|Less|And|Not)
│                         # def Env := List (String × Int)；lookup；eval；beval
├─ Stage2/Optimize.lean   # optimize（常量折叠+代数化简，Add e (Const 0)→e 等必须覆盖）
│                         # theorem optimize_sound : ∀ env e, eval env (optimize e) = eval env e
├─ Stage3/Stmt.lean       # inductive Stmt(Assign|Seq|If|While[|Skip])
│                         # abbrev M := StateT Env (Except String)（若 core 版本签名不合意则自带10行定义）
│                         # inductive Eval : Stmt → Env → Env → Prop（六条规则）
│                         # theorem interpreter_sound : Eval s σ σ' → M.run (run s) σ = Except.ok σ'
├─ Stage4/Instr.lean      # inductive Instr(Push|Load|Store|BinOp|Jmp Nat|JmpIfFalse Nat|Block Nat|Halt)
│                         # compile : Stmt → List Instr（PLFA 式 Jmp 0 标记技巧）
│                         # vm_step/vm_run；theorem compile_correct（最终状态单向一致）
└─ Tests.lean             # 各阶段 #eval 冒烟（对应现有 Python 测试用例）
```

### 设计细节预设

- Env 用关联列表；`lookup` 返回 `Option Int`，未绑定变量按 0 处理（或加 lookup 默认值引理，取证明最短路径，实施时定）。
- 阶段三 Eval 规则：Assign / Seq（两条）/ If-true / If-false / While-end / While-iter。
- 阶段四定理形式：
  `theorem compile_correct : Eval s σ σ' → vm_run ⟨compile s, [], σ⟩ = some ⟨compile s, [], σ'⟩`
  证明路线：逐指令不变式（栈内容守恒）+ 对 Eval 推导归纳。
- 内核 ISA 不含 CALL/PRINT（任务书未要求，列为展望）；`Block Nat` 用于块结构化跳转以简化证明。

### 每阶段收尾动作（固定流程）

1. 写完 .lean 文件 → `lake build`（Gate B 绿）。
2. 跑 Gate A 确认 89/89。
3. 更新 `lean/MiniLang.lean` 头注释启用该阶段 import。
4. 产出该阶段 PDF 到 `docs/`（结构：任务描述→设计决策→核心代码→证明思路与关键引理→运行验证（lake build/#eval 实际输出）→**与现有工程对照**）。
5. todo 打勾，进入下一阶段。

### 工期参考

阶段1 约 0.5~1 天；阶段2 约 1 天；阶段3 约 1.5~2 天；阶段4 约 2~3 天（最难，占比最大）；PDF 产出约 1 天。

## 六、已知问题与既定对策

| # | 问题 | 对策 |
|---|---|---|
| 1 | `FRONTEND-DEV.md` 引用的 `MiniLang-Compiler-Spec.md` 在仓库中**缺失**（语言规格文档不存在） | 不阻塞改造；PDF 的"语言规格"内容以现有 Python 实现行为为准归纳；可在报告中注明 |
| 2 | Lean `Int`（数学整数）与 Python i64 回绕语义存在分歧 | 已决策：接受分歧并在 PDF"工程对照"小节显式声明；i64 wrap 形式化列为展望 |
| 3 | `elan toolchain list` 会输出 warning: failed to query latest release（网络受限查询失败） | 无害可忽略；不影响构建 |
| 4 | 阶段四证明卡壳风险（全项目最大风险） | 三重保险已内建：ISA 最小化、单向最终状态定理、`Jmp 0` 标记技巧；仍卡则把 `vm_run` 改为结构递归定义 |
| 5 | Windows 沙箱 `workspace-write`：只有会话工作区可写 | 所有产物写 `D:\workspace\bianyiqi` 内（`lean/`、`docs/`），不要写工作区外 |
| 6 | 沙箱内**禁止捕获子进程输出**（`$x = & prog` 会因命名管道被拒） | 直接 `& prog args` 流式输出；或用文件重定向落盘后再读 |

## 七、完成记录（原「下一步行动」，全部勾结）

1. ✅ 双门禁基线复跑：Gate A 89/89 OK；Gate B 成功（Lean 4.33.1 / Lake 5.0.0）。
2. ✅ 阶段一 `lean/MiniLang/Stage1/Arith.lean`：Expr/Env/lookup/putVar/eval/beval + 环境引理。
3. ✅ 阶段二 `Stage2/Optimize.lean`：mk* 辅助函数 + optimize_sound 全称定理（结构归纳）。
4. ✅ 阶段三 `Stage3/Stmt.lean`：M 单子 + runF 燃料解释器 + Eval 七规则 + 双向一致性
   （interpreter_sound / runF_complete / eval_iff_runF）。
5. ✅ 阶段四 `Stage4/Instr.lean`：ISA + vm_step/vm_runN/vm_run + compE/compB/compS +
   compS_correct + compile_correct（含 vm_prog 机器可检验实例）。
6. ✅ `docs/`：四份阶段报告 DOCX+PDF（build_stage_reports.py / export_stage_pdf.ps1 生成，
   视觉验收通过）；主实验报告已更新（新增第六章 Lean 形式化内核、原总结章顺延为第七章，
   update_main_report.py / export_main_report_pdf.ps1）。
7. ✅ 终验：Gate A/B 复跑绿色。双载体定位：Python=工程实现（抽样测试验证），
   Lean=形式化内核（全称定理验证），同语义互补。

## 八、验证命令速查

```powershell
# Gate A：现有编译器安全网（在 D:\workspace\bianyiqi 根目录）
python -m unittest discover -s minilang/tests -q        # 期望: OK, 89 tests

# Gate B：Lean 构建（在 D:\workspace\bianyiqi\lean）
lake build                                              # 期望: Build completed successfully

# 示例程序手工冒烟（可选）
python -m minilang.cli run examples/factorial.ml        # 期望输出 720
```

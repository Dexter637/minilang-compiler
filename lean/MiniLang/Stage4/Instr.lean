import MiniLang.Stage3.Stmt

/-!
# 阶段四：栈式虚拟机与编译正确性证明（里程碑 2）

本模块对应课程任务书阶段四：

1. 定义栈式虚拟机的指令集体系结构（ISA）：`Push`/`Load`/`Store`/`BinOp`/
   `Jmp`/`JmpIfFalse` 等指令；
2. 编写编译器后端主函数 `compS : Stmt → List Instr`（任务书的
   `compile : Stmt → List Instr`）；
3. 定义虚拟机的执行语义模型，并证明**运行生成的机器码序列所产生的最终
   内存状态，与源程序通过大步操作语义推导出的状态严格一致**：

     `compile_correct : Eval s σ σ' →
        ∃ n, vm_run (n + 1) (compS s ++ [halt]) ⟨0, [], σ⟩
             = some ⟨(compS s).length, [], σ'⟩`

## 关键设计决策

- **栈上值的编码**：栈统一存放 `Int`，布尔按 0/1 编码（`b2i`/`i2b`）。
  这与 PLFA 的处理一致，让栈形状不变式成为纯整数推理，大幅缩短证明。
- **布尔/算术双编译器**：阶段一的求值约定是 `eval` 把布尔节点映射为 0、
  `beval` 把算术节点映射为 false（未定型 AST 上的全函数）。为使两者都
  得到**全称**的编译正确性，本模块提供两个编译函数——
  `compE e` 编译出的代码栈顶结果恰为 `eval e σ`；
  `compB e` 编译出的代码栈顶结果恰为 `b2i (beval e σ)`。
  语句条件用 `compB`，赋值右部用 `compE`。
- **相对跳转 + 自然数 pc**：`jmp d` 前跳 `d` 条、`jmpBack d` 回跳
  `d + 1` 条，`pc` 与位移全部使用自然数，避免有符号地址运算；取指通过
  `(code.drop pc).head?` 定义，配合 `(l₁ ++ l₂).drop i` 型列表引理，
  所有取指在证明中可逐步规约。
- **步数精确的执行函数**：组合式不变式要求「恰好执行 n 步后到达语句
  边界」，因此核心证明使用 `vm_runN`（步数不足则失败）；最后的
  `compile_correct` 通过桥引理 `vm_runN_run` 过渡到「跑到 halt 为止」的
  `vm_run`。循环的无限执行由存在量化的 `n` 吸收：语义推导有限，故
  所需步数有限。

## 证明结构

组合式（APPEND 式）不变式：对任意前后缀 `pre`/`rest`，存在 `n` 与边界
位置 `pc`，使语句的机器码把 ⟨pre.length, S, σ⟩ 恰好带到 ⟨pc, S, σ'⟩，
且 `pc = pre.length + (compS s).length`、栈内容守恒。对 `Eval` 推导
归纳；While 迭代情形用「循环自身」的归纳假设闭合回边，正是相对跳转
设计的收益所在。
-/

namespace MiniLang.Stage4

open MiniLang.Stage1 (Expr Env lookup putVar eval beval)
open MiniLang.Stage3 (Stmt Eval)

/-! ## 一、指令集体系结构 -/

/-- 二元运算：三个算术运算与三个按 0/1 编码解释的布尔运算。 -/
inductive BinOp : Type
  | iadd | isub | imul | ieq | iless | iand
  deriving Repr, DecidableEq

/-- 布尔在栈上的 0/1 编码。 -/
def b2i (b : Bool) : Int := if b then 1 else 0

/-- 栈上整数到布尔的解释：非零为真。 -/
def i2b (v : Int) : Bool := v != 0

/-- 0/1 编码的往返：`i2b ∘ b2i = id`。 -/
theorem i2b_b2i (b : Bool) : i2b (b2i b) = b := by
  cases b <;> simp [b2i, i2b]

/-- 二元运算的栈语义。 -/
def binopEval : BinOp → Int → Int → Int
  | .iadd, a, b => a + b
  | .isub, a, b => a - b
  | .imul, a, b => a * b
  | .ieq, a, b => b2i (a == b)
  | .iless, a, b => b2i (a < b)
  | .iand, a, b => b2i (i2b a && i2b b)

/-- 栈式虚拟机指令集。`jmp`/`jmpIfFalse` 为相对前跳，
`jmpBack` 为相对回跳（`pc := pc - (d + 1)`），`halt` 停机。 -/
inductive Instr : Type
  | push : Int → Instr
  | load : String → Instr
  | store : String → Instr
  | binop : BinOp → Instr
  | bnot : Instr
  | jmp : Nat → Instr
  | jmpIfFalse : Nat → Instr
  | jmpBack : Nat → Instr
  | halt
  deriving Repr, DecidableEq

/-- 虚拟机配置：程序计数器、操作数栈、变量环境。 -/
structure Cfg where
  pc : Nat
  stack : List Int
  env : Env
  deriving Repr

/-! ## 二、虚拟机执行语义 -/

/-- 单步执行：取指（越界即停机）并按指令解释栈与环境。 -/
def vm_step (code : List Instr) (c : Cfg) : Option Cfg :=
  match (code.drop c.pc).head? with
  | none => none
  | some .halt => none
  | some (.push v) => some ⟨c.pc + 1, v :: c.stack, c.env⟩
  | some (.load x) => some ⟨c.pc + 1, (lookup c.env x).getD 0 :: c.stack, c.env⟩
  | some (.store x) =>
    match c.stack with
    | v :: rest => some ⟨c.pc + 1, rest, putVar c.env x v⟩
    | [] => none
  | some (.binop op) =>
    match c.stack with
    | b :: a :: rest => some ⟨c.pc + 1, binopEval op a b :: rest, c.env⟩
    | _ => none
  | some .bnot =>
    match c.stack with
    | v :: rest => some ⟨c.pc + 1, b2i (!i2b v) :: rest, c.env⟩
    | [] => none
  | some (.jmp d) => some ⟨c.pc + 1 + d, c.stack, c.env⟩
  | some (.jmpIfFalse d) =>
    match c.stack with
    | v :: rest => some ⟨if i2b v then c.pc + 1 else c.pc + 1 + d, rest, c.env⟩
    | [] => none
  | some (.jmpBack d) => some ⟨c.pc - (d + 1), c.stack, c.env⟩

/-- 恰好执行 `n` 步（中途停机或步数不足则失败）。组合式正确性证明的
载体。 -/
def vm_runN : Nat → List Instr → Cfg → Option Cfg
  | 0, _, c => some c
  | n + 1, code, c =>
    match vm_step code c with
    | none => none
    | some c' => vm_runN n code c'

/-- 跑到停机为止（`halt`、越界或栈错误），`fuel` 防止无限循环。 -/
def vm_run : Nat → List Instr → Cfg → Option Cfg
  | 0, _, _ => none
  | n + 1, code, c =>
    match vm_step code c with
    | none => some c
    | some c' => vm_run n code c'

/-! ## 三、取指与步数的桥引理 -/

theorem drop_append_self {α : Type} (l1 l2 : List α) :
    (l1 ++ l2).drop l1.length = l2 := by
  rw [List.drop_append, List.drop_length]
  simp

theorem drop_add {α : Type} (l : List α) (m n : Nat) :
    l.drop (m + n) = (l.drop m).drop n := by
  induction m generalizing l with
  | zero => simp
  | succ m ih =>
    rw [Nat.succ_add]
    cases l with
    | nil => simp [List.drop]
    | cons x xs => exact ih xs

/-- 取指引理（首条指令）：`pre ++ instr :: mid` 从 `pre.length` 处
取指得到 `instr`。 -/
theorem fetch_cons (pre : List Instr) (instr : Instr) (mid : List Instr) :
    ((pre ++ (instr :: mid)).drop pre.length).head? = some instr := by
  simp

/-- 取指引理（边界处）：`pre ++ A ++ [instr] ++ mid` 在
`pre.length + A.length` 处取指得到 `instr`。 -/
theorem fetch_boundary (pre A : List Instr) (instr : Instr) (mid : List Instr) :
    (((pre ++ (A ++ [instr])) ++ mid).drop (pre.length + A.length)).head? = some instr := by
  simp only [List.append_assoc, drop_add, drop_append_self]
  simp

/-- 步数分解（三态桥）：`m` 步到 `c'`、再 `k` 步到 `c''`，则
`m + k` 步从 `c` 直达 `c''`。 -/
theorem vm_runN_trans (code : List Instr) (m k : Nat) (c c' c'' : Cfg)
    (h1 : vm_runN m code c = some c') (h2 : vm_runN k code c' = some c'') :
    vm_runN (m + k) code c = some c'' := by
  induction m generalizing c with
  | zero =>
    simp only [vm_runN] at h1
    injection h1 with h1'
    subst h1'
    rw [Nat.zero_add]
    exact h2
  | succ m ih =>
    simp only [vm_runN] at h1
    cases hstep : vm_step code c with
    | none => simp [hstep] at h1
    | some c₂ =>
      simp only [hstep] at h1
      rw [Nat.succ_add]
      show vm_runN (m + k + 1) code c = some c''
      simp only [vm_runN, hstep]
      exact ih c₂ h1

/-- 桥引理：恰好 `n` 步到达 `c'` 且 `c'` 处停机，则任意 `fuel ≥ n + 1`
的 `vm_run` 都以 `c'` 为终态。 -/
theorem vm_runN_run (code : List Instr) (n : Nat) (c c' : Cfg)
    (h1 : vm_runN n code c = some c') (h2 : vm_step code c' = none) :
    ∀ fuel, n + 1 ≤ fuel → vm_run fuel code c = some c' := by
  induction n generalizing c with
  | zero =>
    simp only [vm_runN] at h1
    injection h1 with h1'
    subst h1'
    intro fuel hfuel
    cases fuel with
    | zero => omega
    | succ f =>
      show vm_run (f + 1) code c = _
      simp only [vm_run, h2]
  | succ n ih =>
    simp only [vm_runN] at h1
    cases hstep : vm_step code c with
    | none => simp [hstep] at h1
    | some c₂ =>
      simp only [hstep] at h1
      intro fuel hfuel
      cases fuel with
      | zero => omega
      | succ f =>
        show vm_run (f + 1) code c = _
        simp only [vm_run, hstep]
        exact ih c₂ h1 f (by omega)

/-! ## 四、单步执行计算引理 -/

/-- push 的一步执行（语句边界 `pc = pre.length + A.length` 处）。 -/
theorem step_push_at (pre A mid : List Instr) (v : Int) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.push v])) ++ mid) ⟨pc, S, σ⟩
      = some ⟨pc + 1, v :: S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- load 的一步执行。 -/
theorem step_load_at (pre A mid : List Instr) (x : String) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.load x])) ++ mid) ⟨pc, S, σ⟩
      = some ⟨pc + 1, (lookup σ x).getD 0 :: S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- store 的一步执行。 -/
theorem step_store_at (pre A mid : List Instr) (x : String) (v : Int) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.store x])) ++ mid) ⟨pc, v :: S, σ⟩
      = some ⟨pc + 1, S, putVar σ x v⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- binop 的一步执行（栈顶为第二操作数）。 -/
theorem step_binop_at (pre A mid : List Instr) (op : BinOp) (x y : Int) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.binop op])) ++ mid) ⟨pc, y :: x :: S, σ⟩
      = some ⟨pc + 1, binopEval op x y :: S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- bnot 的一步执行。 -/
theorem step_bnot_at (pre A mid : List Instr) (v : Int) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.bnot])) ++ mid) ⟨pc, v :: S, σ⟩
      = some ⟨pc + 1, b2i (!i2b v) :: S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- jmpIfFalse 条件为真的一步执行（不跳转）。 -/
theorem step_jmpIfFalse_true_at (pre A mid : List Instr) (d : Nat) (v : Int)
    (S : List Int) (σ : Env) (pc : Nat) (hpc : pc = pre.length + A.length)
    (hv : i2b v = true) :
    vm_runN 1 ((pre ++ (A ++ [Instr.jmpIfFalse d])) ++ mid) ⟨pc, v :: S, σ⟩
      = some ⟨pc + 1, S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  simp [hv]

/-- jmpIfFalse 条件为假的一步执行（前跳 d）。 -/
theorem step_jmpIfFalse_false_at (pre A mid : List Instr) (d : Nat) (v : Int)
    (S : List Int) (σ : Env) (pc : Nat) (hpc : pc = pre.length + A.length)
    (hv : i2b v = false) :
    vm_runN 1 ((pre ++ (A ++ [Instr.jmpIfFalse d])) ++ mid) ⟨pc, v :: S, σ⟩
      = some ⟨pc + 1 + d, S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  simp [hv]

/-- jmp 的一步执行。 -/
theorem step_jmp_at (pre A mid : List Instr) (d : Nat) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.jmp d])) ++ mid) ⟨pc, S, σ⟩
      = some ⟨pc + 1 + d, S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-- jmpBack 的一步执行。 -/
theorem step_jmpBack_at (pre A mid : List Instr) (d : Nat) (S : List Int) (σ : Env)
    (pc : Nat) (hpc : pc = pre.length + A.length) :
    vm_runN 1 ((pre ++ (A ++ [Instr.jmpBack d])) ++ mid) ⟨pc, S, σ⟩
      = some ⟨pc - (d + 1), S, σ⟩ := by
  subst hpc
  simp only [vm_runN, vm_step, List.append_assoc, drop_add, drop_append_self]
  rfl

/-! ## 五、编译器：表达式与条件 -/

/-- 算术编译：栈顶结果恰为 `eval e σ`。布尔节点落在 `eval` 的
未定义域（0），故编译为常量 0，与求值约定严格一致。 -/
def compE : Expr → List Instr
  | .const n => [.push n]
  | .bconst _ => [.push 0]
  | .var x => [.load x]
  | .add a b => compE a ++ compE b ++ [.binop .iadd]
  | .sub a b => compE a ++ compE b ++ [.binop .isub]
  | .mul a b => compE a ++ compE b ++ [.binop .imul]
  | .eq _ _ => [.push 0]
  | .less _ _ => [.push 0]
  | .and _ _ => [.push 0]
  | .not _ => [.push 0]

/-- **表达式编译正确性**（算术域）：对任意前后缀，存在步数与边界
位置，`compE e ++ rest` 从栈 `S` 出发恰好在栈顶留下 `eval e σ`，
环境不变，栈高净增 1。对 `e` 结构归纳。 -/
theorem compE_correct : ∀ (e : Expr) (pre rest : List Instr) (S : List Int) (σ : Env),
    ∃ n pc, vm_runN n (pre ++ compE e ++ rest) ⟨pre.length, S, σ⟩
      = some ⟨pc, eval e σ :: S, σ⟩ ∧ pc = pre.length + (compE e).length := by
  intro e
  induction e with
  | const n =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest n S σ _ rfl, rfl⟩
  | bconst b =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | var x =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_load_at pre [] rest x S σ _ rfl, rfl⟩
  | add a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := iha pre (compE b ++ [Instr.binop BinOp.iadd] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := ihb (pre ++ compE a) ([Instr.binop BinOp.iadd] ++ rest)
      (eval a σ :: S) σ
    have hstep := step_binop_at pre (compE a ++ compE b) rest BinOp.iadd (eval a σ) (eval b σ)
      S σ pc₂ (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compE, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep ⊢
      rw [← hpc₁] at h₂
      exact vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
    · simp only [compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | sub a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := iha pre (compE b ++ [Instr.binop BinOp.isub] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := ihb (pre ++ compE a) ([Instr.binop BinOp.isub] ++ rest)
      (eval a σ :: S) σ
    have hstep := step_binop_at pre (compE a ++ compE b) rest BinOp.isub (eval a σ) (eval b σ)
      S σ pc₂ (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compE, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep ⊢
      rw [← hpc₁] at h₂
      exact vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
    · simp only [compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | mul a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := iha pre (compE b ++ [Instr.binop BinOp.imul] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := ihb (pre ++ compE a) ([Instr.binop BinOp.imul] ++ rest)
      (eval a σ :: S) σ
    have hstep := step_binop_at pre (compE a ++ compE b) rest BinOp.imul (eval a σ) (eval b σ)
      S σ pc₂ (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compE, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep ⊢
      rw [← hpc₁] at h₂
      exact vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
    · simp only [compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | eq a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | less a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | and a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | not a iha =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩

/-- 布尔编译：栈顶结果恰为 `b2i (beval e σ)`。比较运算按 `beval`
的定义编译（操作数走 `compE`）；逻辑运算递归用 `compB`；
算术节点落在 `beval` 的未定义域（false），编译为常量 0。 -/
def compB : Expr → List Instr
  | .const _ => [.push 0]
  | .bconst b => [.push (b2i b)]
  | .var _ => [.push 0]
  | .add _ _ => [.push 0]
  | .sub _ _ => [.push 0]
  | .mul _ _ => [.push 0]
  | .eq a b => compE a ++ compE b ++ [.binop .ieq]
  | .less a b => compE a ++ compE b ++ [.binop .iless]
  | .and a b => compB a ++ compB b ++ [.binop .iand]
  | .not a => compB a ++ [.bnot]

/-- **条件编译正确性**（布尔域）：对任意前后缀，`compB e ++ rest`
在栈顶留下 `b2i (beval e σ)`。对 `e` 结构归纳；`and`/`not` 用
`i2b_b2i` 完成 0/1 编码的往返。 -/
theorem compB_correct : ∀ (e : Expr) (pre rest : List Instr) (S : List Int) (σ : Env),
    ∃ n pc, vm_runN n (pre ++ compB e ++ rest) ⟨pre.length, S, σ⟩
      = some ⟨pc, b2i (beval e σ) :: S, σ⟩ ∧ pc = pre.length + (compB e).length := by
  intro e
  induction e with
  | const n =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | bconst b =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest (b2i b) S σ _ rfl, rfl⟩
  | var x =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | add a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | sub a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | mul a b iha ihb =>
    intro pre rest S σ
    exact ⟨1, pre.length + 1, step_push_at pre [] rest 0 S σ _ rfl, rfl⟩
  | eq a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compE_correct a pre (compE b ++ [Instr.binop BinOp.ieq] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := compE_correct b (pre ++ compE a) ([Instr.binop BinOp.ieq] ++ rest)
      (eval a σ :: S) σ
    have hstep := step_binop_at pre (compE a ++ compE b) rest BinOp.ieq (eval a σ) (eval b σ)
      S σ pc₂ (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compB, compE, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep ⊢
      rw [← hpc₁] at h₂
      exact vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
    · simp only [compB, compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | less a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compE_correct a pre (compE b ++ [Instr.binop BinOp.iless] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := compE_correct b (pre ++ compE a) ([Instr.binop BinOp.iless] ++ rest)
      (eval a σ :: S) σ
    have hstep := step_binop_at pre (compE a ++ compE b) rest BinOp.iless (eval a σ) (eval b σ)
      S σ pc₂ (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compB, compE, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep ⊢
      rw [← hpc₁] at h₂
      exact vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
    · simp only [compB, compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | and a b iha ihb =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := iha pre (compB b ++ [Instr.binop BinOp.iand] ++ rest) S σ
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := ihb (pre ++ compB a) ([Instr.binop BinOp.iand] ++ rest)
      (b2i (beval a σ) :: S) σ
    have hstep := step_binop_at pre (compB a ++ compB b) rest BinOp.iand
      (b2i (beval a σ)) (b2i (beval b σ)) S σ pc₂
      (by simp only [List.length_append] at hpc₂ ⊢; omega)
    refine ⟨n₁ + (n₂ + 1), pc₂ + 1, ?_, ?_⟩
    · simp only [compB, List.append_assoc, List.cons_append, List.length_append]
        at h₁ h₂ hstep
      rw [← hpc₁] at h₂
      have hfin := vm_runN_trans _ n₁ (n₂ + 1) _ _ _ h₁ (vm_runN_trans _ n₂ 1 _ _ _ h₂ hstep)
      simp only [binopEval, i2b_b2i] at hfin
      simp only [compB, List.append_assoc, List.cons_append, beval] at hfin ⊢
      exact hfin
    · simp only [compB, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₂ ⊢
      omega
  | not a iha =>
    intro pre rest S σ
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := iha pre ([Instr.bnot] ++ rest) S σ
    have hstep := step_bnot_at pre (compB a) rest (b2i (beval a σ)) S σ pc₁ (by rw [hpc₁])
    refine ⟨n₁ + 1, pc₁ + 1, ?_, ?_⟩
    · simp only [compB, List.append_assoc, List.cons_append] at h₁ hstep
      have hfin := vm_runN_trans _ n₁ 1 _ _ _ h₁ hstep
      simp only [i2b_b2i] at hfin
      simp only [compB, List.append_assoc, List.cons_append, beval] at hfin ⊢
      exact hfin
    · simp only [compB, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₁ ⊢
      omega

/-! ## 六、编译器：语句 -/

/-- 语句编译：赋值右部用 `compE`，条件用 `compB`，控制流用相对跳转。
`ite` 的两个跳转都是前跳；`whl` 的出口是前跳、回边是 `jmpBack`
（跳回条件代码的起点）。 -/
def compS : Stmt → List Instr
  | .skip => []
  | .assign x e => compE e ++ [.store x]
  | .seq a b => compS a ++ compS b
  | .ite c a b =>
    compB c ++ [.jmpIfFalse ((compS a).length + 1)] ++ compS a
      ++ [.jmp ((compS b).length)] ++ compS b
  | .whl c b =>
    compB c ++ [.jmpIfFalse ((compS b).length + 1)] ++ compS b
      ++ [.jmpBack ((compB c).length + (compS b).length)]

/-- **组合式编译不变式（阶段四核心）**：对任意前后缀，存在步数 `n` 与
边界位置 `pc`，语句的机器码把 ⟨pre.length, S, σ⟩ 恰好带到
⟨pc, S, σ'⟩，且 `pc = pre.length + (compS s).length`，栈内容守恒。
对 `Eval` 推导归纳；While 迭代情形由循环自身的归纳假设闭合回边。 -/
theorem compS_correct : ∀ (s : Stmt) (σ σ' : Env), Eval s σ σ' →
    ∀ (pre rest : List Instr) (S : List Int),
    ∃ n pc, vm_runN n (pre ++ compS s ++ rest) ⟨pre.length, S, σ⟩ = some ⟨pc, S, σ'⟩
      ∧ pc = pre.length + (compS s).length := by
  intro s σ σ' h
  induction h with
  | eSkip σ =>
    intro pre rest S
    exact ⟨0, pre.length, rfl, rfl⟩
  | eAssign x e σ =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compE_correct e pre ([Instr.store x] ++ rest) S σ
    have hstep := step_store_at pre (compE e) rest x (eval e σ) S σ pc₁ (by rw [hpc₁])
    refine ⟨n₁ + 1, pc₁ + 1, ?_, ?_⟩
    · simp only [compS, compE, List.append_assoc, List.cons_append, List.nil_append] at h₁ hstep ⊢
      exact vm_runN_trans _ n₁ 1 _ _ _ h₁ hstep
    · simp only [compS, compE, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₁ ⊢
      omega
  | eSeq a b σ σ₁ σ₂ _ _ ihA ihB =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := ihA pre (compS b ++ rest) S
    obtain ⟨n₂, pc₂, h₂, hpc₂⟩ := ihB (pre ++ compS a) rest S
    simp only [compS, List.append_assoc, List.cons_append, List.nil_append, List.length_append] at h₁ h₂ ⊢
    simp only [List.length_append] at hpc₁ hpc₂
    rw [← hpc₁] at h₂
    refine ⟨n₁ + n₂, pc₂, ?_, ?_⟩
    · exact vm_runN_trans _ n₁ n₂ _ _ _ h₁ h₂
    · omega
  | eIfTrue c a b σ σ' hbc _ ihA =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compB_correct c pre
      ([Instr.jmpIfFalse ((compS a).length + 1)] ++ compS a
        ++ [Instr.jmp ((compS b).length)] ++ compS b ++ rest) S σ
    have hstep := step_jmpIfFalse_true_at pre (compB c)
      (compS a ++ [Instr.jmp ((compS b).length)] ++ compS b ++ rest)
      ((compS a).length + 1) (b2i (beval c σ)) S σ pc₁ (by rw [hpc₁])
      (by rw [i2b_b2i]; exact hbc)
    obtain ⟨n₃, pc₃, h₃, hpc₃⟩ := ihA
      (pre ++ compB c ++ [Instr.jmpIfFalse ((compS a).length + 1)])
      ([Instr.jmp ((compS b).length)] ++ compS b ++ rest) S
    have hstep₂ := step_jmp_at
      (pre ++ compB c ++ [Instr.jmpIfFalse ((compS a).length + 1)])
      (compS a) (compS b ++ rest) ((compS b).length) S σ' pc₃ (by exact hpc₃)
    have hstart : (pre ++ compB c ++ [Instr.jmpIfFalse ((compS a).length + 1)]).length
        = pc₁ + 1 := by
      simp only [List.append_assoc, List.length_append, List.length_cons, List.length_nil]
        at hpc₁ ⊢
      omega
    rw [hstart] at h₃
    refine ⟨n₁ + (1 + (n₃ + 1)), pc₃ + 1 + (compS b).length, ?_, ?_⟩
    · simp only [compS, compB, List.append_assoc, List.cons_append, List.nil_append] at h₁ hstep h₃ hstep₂ ⊢
      exact vm_runN_trans _ n₁ (1 + (n₃ + 1)) _ _ _ h₁
        (vm_runN_trans _ 1 (n₃ + 1) _ _ _ hstep (vm_runN_trans _ n₃ 1 _ _ _ h₃ hstep₂))
    · simp only [compS, compB, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₃ ⊢
      omega
  | eIfFalse c a b σ σ' hbc _ ihB =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compB_correct c pre
      ([Instr.jmpIfFalse ((compS a).length + 1)] ++ compS a
        ++ [Instr.jmp ((compS b).length)] ++ compS b ++ rest) S σ
    have hstep := step_jmpIfFalse_false_at pre (compB c)
      (compS a ++ [Instr.jmp ((compS b).length)] ++ compS b ++ rest)
      ((compS a).length + 1) (b2i (beval c σ)) S σ pc₁ (by rw [hpc₁])
      (by rw [i2b_b2i]; exact hbc)
    obtain ⟨n₃, pc₃, h₃, hpc₃⟩ := ihB
      (pre ++ compB c ++ [Instr.jmpIfFalse ((compS a).length + 1)] ++ compS a
        ++ [Instr.jmp ((compS b).length)]) rest S
    have hstart : (pre ++ compB c ++ [Instr.jmpIfFalse ((compS a).length + 1)] ++ compS a
        ++ [Instr.jmp ((compS b).length)]).length = pc₁ + 1 + ((compS a).length + 1) := by
      simp only [List.append_assoc, List.length_append, List.length_cons, List.length_nil]
        at hpc₁ ⊢
      omega
    rw [hstart] at h₃
    refine ⟨n₁ + (1 + n₃), pc₃, ?_, ?_⟩
    · simp only [compS, compB, List.append_assoc, List.cons_append, List.nil_append] at h₁ hstep h₃ ⊢
      exact vm_runN_trans _ n₁ (1 + n₃) _ _ _ h₁ (vm_runN_trans _ 1 n₃ _ _ _ hstep h₃)
    · simp only [compS, compB, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₃ ⊢
      omega
  | eWhileEnd c b σ hbc =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compB_correct c pre
      ([Instr.jmpIfFalse ((compS b).length + 1)] ++ compS b
        ++ [Instr.jmpBack ((compB c).length + (compS b).length)] ++ rest) S σ
    have hstep := step_jmpIfFalse_false_at pre (compB c)
      (compS b ++ [Instr.jmpBack ((compB c).length + (compS b).length)] ++ rest)
      ((compS b).length + 1) (b2i (beval c σ)) S σ pc₁ (by rw [hpc₁])
      (by rw [i2b_b2i]; exact hbc)
    refine ⟨n₁ + 1, pc₁ + 1 + ((compS b).length + 1), ?_, ?_⟩
    · simp only [compS, compB, List.append_assoc, List.cons_append, List.nil_append] at h₁ hstep ⊢
      exact vm_runN_trans _ n₁ 1 _ _ _ h₁ hstep
    · simp only [compS, compB, List.append_assoc, List.length_append, List.length_cons,
        List.length_nil] at hpc₁ ⊢
      omega
  | eWhileIter c b σ σ₁ σ₂ hbc _ _ ihB ihW =>
    intro pre rest S
    obtain ⟨n₁, pc₁, h₁, hpc₁⟩ := compB_correct c pre
      ([Instr.jmpIfFalse ((compS b).length + 1)] ++ compS b
        ++ [Instr.jmpBack ((compB c).length + (compS b).length)] ++ rest) S σ
    have hstep := step_jmpIfFalse_true_at pre (compB c)
      (compS b ++ [Instr.jmpBack ((compB c).length + (compS b).length)] ++ rest)
      ((compS b).length + 1) (b2i (beval c σ)) S σ pc₁ (by rw [hpc₁])
      (by rw [i2b_b2i]; exact hbc)
    obtain ⟨n₃, pc₃, h₃, hpc₃⟩ := ihB
      (pre ++ compB c ++ [Instr.jmpIfFalse ((compS b).length + 1)])
      ([Instr.jmpBack ((compB c).length + (compS b).length)] ++ rest) S
    have hstep₂ := step_jmpBack_at
      (pre ++ compB c ++ [Instr.jmpIfFalse ((compS b).length + 1)])
      (compS b) rest ((compB c).length + (compS b).length) S σ₁ pc₃ (by exact hpc₃)
    have hstart : (pre ++ compB c ++ [Instr.jmpIfFalse ((compS b).length + 1)]).length
        = pc₁ + 1 := by
      simp only [List.append_assoc, List.length_append, List.length_cons, List.length_nil]
        at hpc₁ ⊢
      omega
    rw [hstart] at h₃
    have hback : pc₃ - ((compB c).length + (compS b).length + 1) = pre.length := by
      simp only [List.append_assoc, List.length_append, List.length_cons, List.length_nil]
        at hpc₃
      omega
    rw [hback] at hstep₂
    obtain ⟨n₄, pc₄, h₄, hpc₄⟩ := ihW pre rest S
    refine ⟨n₁ + (1 + (n₃ + (1 + n₄))), pc₄, ?_, ?_⟩
    · simp only [compS, compB, List.append_assoc, List.cons_append, List.nil_append] at h₁ hstep h₃ hstep₂ h₄ ⊢
      exact vm_runN_trans _ n₁ (1 + (n₃ + (1 + n₄))) _ _ _ h₁
        (vm_runN_trans _ 1 (n₃ + (1 + n₄)) _ _ _ hstep
          (vm_runN_trans _ n₃ (1 + n₄) _ _ _ h₃
            (vm_runN_trans _ 1 n₄ _ _ _ hstep₂ h₄)))
    · exact hpc₄

/-! ## 七、终极定理：编译正确性 -/

/-- **编译正确性（里程碑 2，任务书终极验证）**：凡大步语义能推导
`s : σ ⟶ σ'`，生成的机器码 `compS s ++ [halt]` 从空栈、环境 `σ`
出发运行，最终停在环境 `σ'`（栈为空）——**最终内存状态与源程序的
操作语义严格一致**。

证明：以 `rest := [halt]`、`pre := []` 实例化组合式不变式得到 `n₀`
步到达语句边界；边界处下一条指令恰为 `halt`（取指引理），执行即
停机；再由桥引理 `vm_runN_run` 过渡到 `vm_run`。 -/
theorem compile_correct : ∀ (s : Stmt) (σ σ' : Env), Eval s σ σ' →
    ∃ n, vm_run (n + 1) (compS s ++ [Instr.halt]) ⟨0, [], σ⟩ =
      some ⟨(compS s).length, [], σ'⟩ := by
  intro s σ σ' h
  obtain ⟨n₀, pc₀, h₀, hpc₀⟩ := compS_correct s σ σ' h [] [Instr.halt] []
  simp only [List.nil_append, List.length_nil, Nat.zero_add] at h₀ hpc₀
  subst hpc₀
  refine ⟨n₀, ?_⟩
  have hstep : vm_step (compS s ++ [Instr.halt]) ⟨(compS s).length, [], σ'⟩ = none := by
    simp [vm_step, drop_append_self]
  rw [vm_runN_run (compS s ++ [Instr.halt]) n₀ _ _ h₀ hstep (n₀ + 1) (by omega)]

/-! ## 八、冒烟验证 -/

/-- 示例程序：`i := 0; while i < 3 do i := i + 1`（与阶段三的
`loop3` 同构）。 -/
def prog : Stmt :=
  .seq (.assign "i" (.const 0))
    (.whl (.less (.var "i") (.const 3)) (.assign "i" (.add (.var "i") (.const 1))))

#eval (compS prog).length   -- 机器码长度

/-- 示例程序的大步语义推导：循环 3 次后 `i = 3`。 -/
theorem eval_prog : Eval prog [] [("i", 3)] :=
  Eval.eSeq (.assign "i" (.const 0))
    (.whl (.less (.var "i") (.const 3)) (.assign "i" (.add (.var "i") (.const 1))))
    [] [("i", 0)] [("i", 3)]
    (Eval.eAssign "i" (.const 0) [])
    (Eval.eWhileIter (.less (.var "i") (.const 3))
      (.assign "i" (.add (.var "i") (.const 1))) [("i", 0)] [("i", 1)] [("i", 3)] rfl
      (Eval.eAssign "i" (.add (.var "i") (.const 1)) [("i", 0)])
      (Eval.eWhileIter (.less (.var "i") (.const 3))
        (.assign "i" (.add (.var "i") (.const 1))) [("i", 1)] [("i", 2)] [("i", 3)] rfl
        (Eval.eAssign "i" (.add (.var "i") (.const 1)) [("i", 1)])
        (Eval.eWhileIter (.less (.var "i") (.const 3))
          (.assign "i" (.add (.var "i") (.const 1))) [("i", 2)] [("i", 3)] [("i", 3)] rfl
          (Eval.eAssign "i" (.add (.var "i") (.const 1)) [("i", 2)])
          (Eval.eWhileEnd (.less (.var "i") (.const 3))
            (.assign "i" (.add (.var "i") (.const 1))) [("i", 3)] rfl))))

/-- 编译正确性的机器可检验实例：VM 运行编译产物确实停在 `i = 3`。 -/
theorem vm_prog : ∃ n, vm_run (n + 1) (compS prog ++ [Instr.halt]) ⟨0, [], []⟩
    = some ⟨(compS prog).length, [], [("i", 3)]⟩ :=
  compile_correct _ _ _ eval_prog

end MiniLang.Stage4

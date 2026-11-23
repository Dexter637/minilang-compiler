import MiniLang.Stage1.Arith

/-!
# 阶段二：编译器优化与语义等价性证明（里程碑 1）

本模块对应课程任务书阶段二：

1. 编写 `optimize : Expr → Expr`，实现常量折叠（如
   `Add (Const 1) (Const 2)` 在编译期折叠为 `Const 3`）与代数化简
   （如消除 `Add e (Const 0)`）；
2. 用结构归纳法严格证明任务书要求的核心定理

     `optimize_sound : ∀ (env : Env) (e : Expr), eval (optimize e) env = eval e env`

3. 演练 `simp` / `rw` / `exact` 等证明策略。

## 证明结构

直接对 `optimize` 的嵌套匹配做归纳，会在「优化后子式是什么形状」上产生大量
分支。本模块采用两步走：

- 先把每个二元构造子的重写规则提取为**构造器辅助函数** `mkAdd`/`mkSub`/
  `mkMul`/`mkEq`/`mkLess`/`mkAnd`/`mkNot`（输入为已优化的子式）；
- 对每个辅助函数证明**对任意操作数成立**的声音性引理——这些引理不依赖
  归纳假设，本身只用 `unfold` + `split` + `simp` 完成；
- 主定理 `optimize_sound` 按表达式结构归纳：叶子情形 `rfl`；二元情形
  `show`（定义展开）→ `rw [辅助引理, 归纳假设]`。

## 范围说明（布尔折叠的边界）

阶段一的求值约定是：`eval` 把布尔节点映射为 0，`beval` 把算术节点映射为
false（未定型内核 AST 上的全函数）。据此：

- 算术重写规则（含 `Add e (Const 0) → e` 这类「上提子式」的化简）保持
  `eval` 语义，这是任务书要求并已全称证明的定理；
- 布尔折叠规则（`mkEq`/`mkLess`/`mkAnd`/`mkNot`）被限定为**只产出布尔
  形状的节点**（`bconst` 或布尔构造子），因此同样全称保持 `eval`
  （布尔节点的 `eval` 恒为 0），并全称保持 `beval`（见各 `_bsound` 引理）；
- 「算术代数化简保持 beval」在无类型内核上**不成立**（例如把布尔子式
  从 `Add` 的位置上提后，其 `beval` 值从 false 变为真实布尔值），其根源
  是输入表达式未定型。工程实现（`minilang/sema.py`）的类型检查保证
  运行期只会遇到良形表达式，良形片段上两类语义同时保持；良形性的
  形式化（typed AST）列为后续展望。
-/

namespace MiniLang.Stage2

open MiniLang.Stage1

/-! ## 一、构造器辅助函数（重写规则的承载者） -/

/-- 加法节点的构造规则：两常量折叠；任一侧为 0 则消去加法。 -/
def mkAdd (a b : Expr) : Expr :=
  if a = .const 0 then b
  else if b = .const 0 then a
  else match a, b with
    | .const x, .const y => .const (x + y)
    | _, _ => .add a b

/-- 减法节点的构造规则：两常量折叠；右侧为 0 则消去减法。 -/
def mkSub (a b : Expr) : Expr :=
  if b = .const 0 then a
  else match a, b with
    | .const x, .const y => .const (x - y)
    | _, _ => .sub a b

/-- 乘法节点的构造规则：两常量折叠；任一侧为 0 得 0；
任一侧为 1 则消去乘法。 -/
def mkMul (a b : Expr) : Expr :=
  if a = .const 0 then .const 0
  else if b = .const 0 then .const 0
  else if a = .const 1 then b
  else if b = .const 1 then a
  else match a, b with
    | .const x, .const y => .const (x * y)
    | _, _ => .mul a b

/-- 相等比较的构造规则：两常量折叠为布尔常量。 -/
def mkEq (a b : Expr) : Expr :=
  match a, b with
  | .const x, .const y => .bconst (x == y)
  | _, _ => .eq a b

/-- 小于比较的构造规则：两常量折叠为布尔常量。 -/
def mkLess (a b : Expr) : Expr :=
  match a, b with
  | .const x, .const y => .bconst (x < y)
  | _, _ => .less a b

/-- 逻辑与的构造规则：只做确定结果的常量折叠（零元吸收），
不把子式直接上提，以保持求值域约定。 -/
def mkAnd (a b : Expr) : Expr :=
  match a, b with
  | .bconst false, _ => .bconst false
  | _, .bconst false => .bconst false
  | .bconst true, .bconst true => .bconst true
  | a', b' => .and a' b'

/-- 逻辑非的构造规则：布尔常量直接取反。 -/
def mkNot (a : Expr) : Expr :=
  match a with
  | .bconst b => .bconst (!b)
  | a' => .not a'

/-! ## 二、辅助函数的声音性引理（对任意操作数成立） -/

theorem mkAdd_sound (env : Env) (a b : Expr) :
    eval (mkAdd a b) env = eval a env + eval b env := by
  unfold mkAdd
  split
  · next h => rw [h]; simp [eval]
  · split
    · next h => rw [h]; simp [eval]
    · split
      · simp [eval]
      · simp [eval]

theorem mkSub_sound (env : Env) (a b : Expr) :
    eval (mkSub a b) env = eval a env - eval b env := by
  unfold mkSub
  split
  · next h => rw [h]; simp [eval]
  · split
    · simp [eval]
    · simp [eval]

theorem mkMul_sound (env : Env) (a b : Expr) :
    eval (mkMul a b) env = eval a env * eval b env := by
  unfold mkMul
  split
  · next h => rw [h]; simp [eval]
  · split
    · next h => rw [h]; simp [eval]
    · split
      · next h => rw [h]; simp [eval]
      · split
        · next h => rw [h]; simp [eval]
        · split
          · simp [eval]
          · simp [eval]

/-- 布尔折叠不触碰算术求值域：`eval` 对所有布尔形状节点取 0。 -/
theorem mkEq_eval0 (env : Env) (a b : Expr) : eval (mkEq a b) env = 0 := by
  unfold mkEq
  split <;> simp [eval]

theorem mkLess_eval0 (env : Env) (a b : Expr) : eval (mkLess a b) env = 0 := by
  unfold mkLess
  split <;> simp [eval]

theorem mkAnd_eval0 (env : Env) (a b : Expr) : eval (mkAnd a b) env = 0 := by
  unfold mkAnd
  split <;> simp [eval]

theorem mkNot_eval0 (env : Env) (a : Expr) : eval (mkNot a) env = 0 := by
  unfold mkNot
  split <;> simp [eval]

theorem mkEq_bsound (env : Env) (a b : Expr) :
    beval (mkEq a b) env = (eval a env == eval b env) := by
  unfold mkEq
  split
  · simp [beval, eval]
  · simp [beval]

theorem mkLess_bsound (env : Env) (a b : Expr) :
    beval (mkLess a b) env = (eval a env < eval b env) := by
  unfold mkLess
  split
  · simp [beval, eval]
  · simp [beval]

theorem mkAnd_bsound (env : Env) (a b : Expr) :
    beval (mkAnd a b) env = (beval a env && beval b env) := by
  unfold mkAnd
  split <;> simp [beval]

theorem mkNot_bsound (env : Env) (a : Expr) :
    beval (mkNot a) env = !(beval a env) := by
  unfold mkNot
  split
  · simp [beval]
  · simp [beval]

/-! ## 三、优化通道 -/

/-- 对表达式做一轮递归优化：常量折叠 + 代数化简。
子式先递归优化，再交由 `mk*` 辅助函数重组。 -/
def optimize : Expr → Expr
  | .const n => .const n
  | .bconst b => .bconst b
  | .var x => .var x
  | .add a b => mkAdd (optimize a) (optimize b)
  | .sub a b => mkSub (optimize a) (optimize b)
  | .mul a b => mkMul (optimize a) (optimize b)
  | .eq a b => mkEq (optimize a) (optimize b)
  | .less a b => mkLess (optimize a) (optimize b)
  | .and a b => mkAnd (optimize a) (optimize b)
  | .not a => mkNot (optimize a)

/-! ## 四、主定理：结构归纳证明优化不改变算术语义 -/

/-- **核心定理（任务书要求）**：对任意环境与表达式，
优化后的算术求值结果与原表达式严格一致。

证明：对 `e` 做结构归纳。叶子情形 `optimize` 恒等（`rfl`）；
算术二元情形由定义展开为 `mk* (optimize a) (optimize b)`，
套用辅助引理后改写归纳假设即得；布尔二元情形两侧的 `eval`
都是布尔域上的 0，由 `_eval0` 引理收尾。 -/
theorem optimize_sound : ∀ (env : Env) (e : Expr), eval (optimize e) env = eval e env := by
  intro env e
  induction e with
  | const n => rfl
  | bconst b => rfl
  | var x => rfl
  | add a b iha ihb =>
      show eval (mkAdd (optimize a) (optimize b)) env = eval a env + eval b env
      rw [mkAdd_sound, iha, ihb]
  | sub a b iha ihb =>
      show eval (mkSub (optimize a) (optimize b)) env = eval a env - eval b env
      rw [mkSub_sound, iha, ihb]
  | mul a b iha ihb =>
      show eval (mkMul (optimize a) (optimize b)) env = eval a env * eval b env
      rw [mkMul_sound, iha, ihb]
  | eq a b iha ihb =>
      show eval (mkEq (optimize a) (optimize b)) env = 0
      rw [mkEq_eval0]
  | less a b iha ihb =>
      show eval (mkLess (optimize a) (optimize b)) env = 0
      rw [mkLess_eval0]
  | and a b iha ihb =>
      show eval (mkAnd (optimize a) (optimize b)) env = 0
      rw [mkAnd_eval0]
  | not a iha =>
      show eval (mkNot (optimize a)) env = 0
      rw [mkNot_eval0]

/-! ## 五、冒烟验证 -/

-- 常量折叠：Add (Const 1) (Const 2) ⟶ Const 3（任务书示例）
#eval optimize (.add (.const 1) (.const 2))       -- Expr.const 3

-- 代数化简：Add e (Const 0) ⟶ e（任务书示例）
#eval optimize (.add (.var "x") (.const 0))       -- Expr.var "x"
#eval optimize (.add (.const 0) (.var "y"))       -- Expr.var "y"

-- 嵌套优化：常量子树先折叠，再参与父节点化简
#eval optimize (.mul (.add (.const 2) (.const 3)) (.var "n"))
                                                  -- Expr.mul (Expr.const 5) (Expr.var "n")
#eval optimize (.sub (.mul (.const 1) (.var "k")) (.const 0))
                                                  -- Expr.var "k"（乘 1 与减 0 双重化简）

-- 布尔折叠
#eval optimize (.eq (.const 2) (.const 2))        -- Expr.bconst true
#eval optimize (.not (.bconst false))             -- Expr.bconst true

-- 具体化简结果的类型级断言（编译期检查）
example : optimize (.add (.const 1) (.const 2)) = .const 3 := rfl
example : optimize (.add (.var "x") (.const 0)) = .var "x" := rfl
example : optimize (.sub (.mul (.const 1) (.var "k")) (.const 0)) = .var "k" := rfl

-- 等价性定理的实例演示：在环境 x=5 下，
-- optimize (x*0 + 3) 与原式求值一致（optimize_sound 的具体体现）
#eval eval (optimize (.add (.mul (.var "x") (.const 0)) (.const 3))) [("x", 5)]  -- 3
#eval eval (.add (.mul (.var "x") (.const 0)) (.const 3)) [("x", 5)]             -- 3

end MiniLang.Stage2

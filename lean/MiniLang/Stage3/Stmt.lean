import MiniLang.Stage1.Arith

/-!
# 阶段三：控制流抽象与大步操作语义

本模块对应课程任务书阶段三：

1. 定义包含赋值（Assign）、顺序执行（Seq）、条件分支（If-Then-Else）和
   循环（While）的语句 AST `Stmt`；
2. 使用状态单子与异常单子重构解释器：状态单子 `M α := Env → Except String
   (α × Env)` 是「异常单子 `Except String` 之上的状态单子」（与 core 的
   `StateT Env (Except String)` 同构），以纯函数方式管理程序副作用与内存
   状态流转；
3. 用归纳命题（Inductive Propositions）精确定义 While 语言的**大步操作
   语义** `Eval : Stmt → Env → Env → Prop`，并证明解释器与语义的
   **双向一致性**：

   - `interpreter_sound`（可靠性，任务书要求的方向）：
     `Eval s σ σ' → ∃ n, runF n s σ = .ok ((), σ')`
   - `runF_complete`（完备性）：`runF n s σ = .ok ((), σ') → Eval s σ σ'`

   合起来即 `eval_iff_runF : Eval s σ σ' ↔ ∃ n, runF n s σ = .ok ((), σ')`。

## 为什么解释器要带燃料

While 循环可以无限执行，因此「直接对语句结构递归」的解释器在 Lean 中
无法停机。本模块的解释器 `runF : Nat → Stmt → M Unit` 以燃料（剩余步数）
为递归结构：每进入一层递归消耗 1，燃料耗尽返回异常。这不影响结论——

- 可靠性方向：只要语义推导存在，就**存在**足够燃料使解释器给出同样的
  终态（引理 `runF_mono` 保证燃料可以向上取整）；
- 完备性方向：解释器若在某个燃料量下正常返回，其轨迹恰好构造出语义
  推导。

两方向合成后，燃料只是实现细节，语义等价是精确的。
-/

namespace MiniLang.Stage3

open MiniLang.Stage1

/-! ## 一、语句 AST -/

/-- While 语言语句：空语句、赋值、顺序、条件、循环。
赋值右部与循环/分支条件复用阶段一的表达式 AST。 -/
inductive Stmt : Type
  /-- 空语句 `skip`，同时充当循环出口。 -/
  | skip : Stmt
  /-- 赋值 `x := e`。 -/
  | assign (x : String) (e : Expr) : Stmt
  /-- 顺序执行 `a; b`。 -/
  | seq (a b : Stmt) : Stmt
  /-- 条件分支 `if c then a else b`。 -/
  | ite (c : Expr) (a b : Stmt) : Stmt
  /-- 循环 `while c do body`。 -/
  | whl (c : Expr) (body : Stmt) : Stmt
  deriving Repr, DecidableEq

/-! ## 二、状态单子 × 异常单子 -/

/-- 状态单子 `M`：把「当前环境」作为线程状态，把「运行时错误」作为
异常通道。展开后 `M α = Env → Except String (α × Env)`，
即异常单子 `Except String` 上的状态单子（同构于 core 的
`StateT Env (Except String)`，此处自带十行定义以便证明直接展开）。 -/
def M (α : Type) := Env → Except String (α × Env)

/-- 单子 `pure`（返回）：不读不改状态，直接返回值。 -/
def mpure (a : α) : M α := fun σ => .ok (a, σ)

/-- 单子 `bind`（顺序组合）：先跑 `mx` 得到新状态，再把值交给 `f`。 -/
def mbind (mx : M α) (f : α → M β) : M β := fun σ =>
  match mx σ with
  | .ok (a, σ') => f a σ'
  | .error e => .error e

/-- 单子 `get`（读状态）。 -/
def Mget : M Env := fun σ => .ok (σ, σ)

/-- 单子 `modify`（改状态）。 -/
def Mmodify (f : Env → Env) : M Unit := fun σ => .ok ((), f σ)

/-- 单子 `throw`（抛异常）：终止执行。 -/
def Mthrow (msg : String) : M α := fun _ => .error msg

/-- `M` 的 Monad 实例（map/seq 由 pure/bind 的默认实现自动导出）。 -/
instance : Monad M where
  pure := mpure
  bind := mbind

/-- 单子左单位律：`pure a >>= f = f a`（定义即成立）。 -/
theorem M.pure_bind (a : α) (f : α → M β) : mbind (mpure a) f = f a := rfl

/-- 单子结合律：`(x >>= f) >>= g = x >>= (fun a => f a >>= g)`。 -/
theorem M.bind_assoc (x : M α) (f : α → M β) (g : β → M γ) :
    mbind (mbind x f) g = mbind x fun a => mbind (f a) g := by
  funext σ
  cases hx : x σ with
  | error e => simp [mbind, hx]
  | ok p =>
    obtain ⟨a, σ₁⟩ := p
    simp only [mbind, hx]

/-- 单子右单位律：`x >>= pure = x`。 -/
theorem M.bind_pure (x : M α) : mbind x mpure = x := by
  funext σ
  cases hx : x σ with
  | error e => simp [mbind, hx]
  | ok p =>
    obtain ⟨a, σ₁⟩ := p
    simp [mbind, hx, mpure]

/-- bind 的正向计算规则：若 `mx σ = ok (a, σ')`，则 `mbind mx f σ = f a σ'`。
它是所有复合步骤重写的桥梁。 -/
theorem mbind_ok (mx : M α) (f : α → M β) (a : α) (σ σ' : Env)
    (hx : mx σ = Except.ok (a, σ')) : mbind mx f σ = f a σ' := by
  show (match mx σ with
    | .ok (v, s) => f v s
    | .error e => .error e) = _
  rw [hx]

/-- `get` 的 bind 计算规则：`Mget σ = ok (σ, σ)` 是定义，故
`mbind Mget f σ = f σ σ` 定义即成立。 -/
theorem mbind_Mget (f : Env → M α) (σ : Env) : mbind Mget f σ = f σ σ := rfl

/-! ## 三、燃料制解释器 -/

/-- 燃料制解释器：每层递归消耗 1 个燃料，燃料耗尽抛异常。
`mbind`/`mpure`/`Mget`/`Mmodify` 即单子的 `>>=`/`pure`/`get`/`modify`。 -/
def runF : Nat → Stmt → M Unit
  | 0, _ => Mthrow "燃料耗尽"
  | n + 1, .skip => mpure ()
  | n + 1, .assign x e => Mmodify fun σ => putVar σ x (eval e σ)
  | n + 1, .seq a b => mbind (runF n a) fun _ => runF n b
  | n + 1, .ite c a b =>
      mbind Mget fun σ =>
        match beval c σ with
        | true => runF n a
        | false => runF n b
  | n + 1, .whl c b =>
      mbind Mget fun σ =>
        match beval c σ with
        | true => mbind (runF n b) fun _ => runF n (.whl c b)
        | false => mpure ()

/-- **燃料单调性**：解释器若以燃料 `n` 正常终止，则以任意 `m ≥ n`
也正常终止且终态相同。按 `n` 归纳、对语句与状态全称化证明；
While 情形中循环自身的 IH 恰好覆盖「回到循环开头」的递归调用。 -/
theorem runF_mono : ∀ (n : Nat) (s : Stmt) (σ σ' : Env),
    runF n s σ = Except.ok ((), σ') →
    ∀ (m : Nat), n ≤ m → runF m s σ = Except.ok ((), σ') := by
  intro n
  induction n with
  | zero =>
    intro s σ σ' h m _
    simp [runF, Mthrow] at h
  | succ n ih =>
    intro s σ σ' h m hm
    cases m with
    | zero => exfalso; omega
    | succ m' =>
      have hm' : n ≤ m' := by omega
      cases s with
      | skip =>
        simp [runF, mpure] at h
        simp only [runF, mpure]
        rw [h]
      | assign x e =>
        simp [runF, Mmodify] at h
        simp only [runF, Mmodify]
        rw [h]
      | seq a b =>
        simp only [runF, mbind] at h
        cases hrun : runF n a σ with
        | error e => rw [hrun] at h; simp at h
        | ok p =>
          obtain ⟨a₀, σ₁⟩ := p
          rw [hrun] at h
          cases a₀
          have h₁ : runF m' a σ = Except.ok ((), σ₁) := ih a σ σ₁ hrun _ hm'
          have h₂ : runF m' b σ₁ = Except.ok ((), σ') := ih b σ₁ σ' h _ hm'
          show mbind (runF m' a) (fun _ => runF m' b) σ = _
          rw [mbind_ok _ _ () σ σ₁ h₁]
          rw [h₂]
      | ite c a b =>
        simp only [runF, mbind, Mget] at h
        cases hbc : beval c σ with
        | true =>
          rw [hbc] at h
          have h₁ : runF m' a σ = Except.ok ((), σ') := ih a σ σ' h _ hm'
          show mbind Mget
            (fun s => match beval c s with
              | true => runF m' a | false => runF m' b) σ = _
          simp only [mbind_Mget, hbc, h₁]
        | false =>
          rw [hbc] at h
          have h₁ : runF m' b σ = Except.ok ((), σ') := ih b σ σ' h _ hm'
          show mbind Mget
            (fun s => match beval c s with
              | true => runF m' a | false => runF m' b) σ = _
          simp only [mbind_Mget, hbc, h₁]
      | whl c b =>
        simp only [runF, mbind, Mget] at h
        cases hbc : beval c σ with
        | true =>
          rw [hbc] at h
          simp only [mbind] at h
          cases hrun : runF n b σ with
          | error e => rw [hrun] at h; simp at h
          | ok p =>
            obtain ⟨a₀, σ₁⟩ := p
            rw [hrun] at h
            cases a₀
            have h₁ : runF m' b σ = Except.ok ((), σ₁) := ih b σ σ₁ hrun _ hm'
            have h₂ : runF m' (.whl c b) σ₁ = Except.ok ((), σ') :=
              ih (.whl c b) σ₁ σ' h _ hm'
            show mbind Mget
              (fun s => match beval c s with
                | true => mbind (runF m' b) fun _ => runF m' (.whl c b)
                | false => mpure ()) σ = _
            simp only [mbind_Mget, hbc]
            simp only [mbind_ok (runF m' b) (fun _ => runF m' (.whl c b)) () σ σ₁ h₁, h₂]
        | false =>
          rw [hbc] at h
          show mbind Mget
            (fun s => match beval c s with
              | true => mbind (runF m' b) fun _ => runF m' (.whl c b)
              | false => mpure ()) σ = _
          simp only [mbind_Mget]
          rw [hbc, h]

/-! ## 四、大步操作语义（归纳命题） -/

/-- 大步操作语义 `Eval s σ σ'`：语句 `s` 从状态 `σ` 出发，
一步（大步）推导到终止状态 `σ'`。七条规则：
skip、赋值、顺序（一条复合规则）、条件真/假两条、循环结束/迭代两条。 -/
inductive Eval : Stmt → Env → Env → Prop
  /-- skip 不改变状态。 -/
  | eSkip (σ : Env) : Eval .skip σ σ
  /-- 赋值：右部先在旧状态求值，再覆盖写入。 -/
  | eAssign (x : String) (e : Expr) (σ : Env) :
      Eval (.assign x e) σ (putVar σ x (eval e σ))
  /-- 顺序：先 `a` 后 `b`，状态经中间态 `σ₁` 传递。 -/
  | eSeq (a b : Stmt) (σ σ₁ σ₂ : Env) :
      Eval a σ σ₁ → Eval b σ₁ σ₂ → Eval (.seq a b) σ σ₂
  /-- 条件为真时走 then 支。 -/
  | eIfTrue (c : Expr) (a b : Stmt) (σ σ' : Env) :
      beval c σ = true → Eval a σ σ' → Eval (.ite c a b) σ σ'
  /-- 条件为假时走 else 支。 -/
  | eIfFalse (c : Expr) (a b : Stmt) (σ σ' : Env) :
      beval c σ = false → Eval b σ σ' → Eval (.ite c a b) σ σ'
  /-- 循环条件为假：一步退出，状态不变。 -/
  | eWhileEnd (c : Expr) (body : Stmt) (σ : Env) :
      beval c σ = false → Eval (.whl c body) σ σ
  /-- 循环条件为真：执行一遍循环体后回到循环自身。 -/
  | eWhileIter (c : Expr) (body : Stmt) (σ σ₁ σ₂ : Env) :
      beval c σ = true → Eval body σ σ₁ →
      Eval (.whl c body) σ₁ σ₂ → Eval (.whl c body) σ σ₂

/-! ## 五、可靠性：语义推导 ⇒ 解释器终态 -/

/-- **解释器可靠性**：凡大步语义能推导 `s : σ ⟶ σ'`，
就存在燃料 `n` 使解释器从 `σ` 出发正常终止于 `σ'`。

对 `Eval` 推导做归纳。While 迭代情形中，循环体与「循环自身」的
归纳假设分别给出体执行与剩余循环所需的燃料，用 `runF_mono`
统一到同一个 `max n₁ n₂` 后复合。 -/
theorem interpreter_sound : ∀ (s : Stmt) (σ σ' : Env),
    Eval s σ σ' → ∃ n, runF n s σ = Except.ok ((), σ') := by
  intro s σ σ' h
  induction h with
  | eSkip σ => exact ⟨1, rfl⟩
  | eAssign x e σ => exact ⟨1, rfl⟩
  | eSeq a b σ σ₁ σ₂ _ _ ihA ihB =>
      obtain ⟨n₁, h₁⟩ := ihA
      obtain ⟨n₂, h₂⟩ := ihB
      refine ⟨max n₁ n₂ + 1, ?_⟩
      have h₁' : runF (max n₁ n₂) a σ = Except.ok ((), σ₁) :=
        runF_mono n₁ a σ σ₁ h₁ _ (by omega)
      have h₂' : runF (max n₁ n₂) b σ₁ = Except.ok ((), σ₂) :=
        runF_mono n₂ b σ₁ σ₂ h₂ _ (by omega)
      show mbind (runF (max n₁ n₂) a) (fun _ => runF (max n₁ n₂) b) σ = _
      rw [mbind_ok _ _ () σ σ₁ h₁']
      rw [h₂']
  | eIfTrue c a b σ σ' hbc _ ihA =>
      obtain ⟨n, hn⟩ := ihA
      refine ⟨n + 1, ?_⟩
      show mbind Mget (fun s => match beval c s with
        | true => runF n a | false => runF n b) σ = _
      simp only [mbind_Mget]
      simp only [hbc, hn]
  | eIfFalse c a b σ σ' hbc _ ihB =>
      obtain ⟨n, hn⟩ := ihB
      refine ⟨n + 1, ?_⟩
      show mbind Mget (fun s => match beval c s with
        | true => runF n a | false => runF n b) σ = _
      simp only [mbind_Mget]
      simp only [hbc, hn]
  | eWhileEnd c b σ hbc =>
      refine ⟨1, ?_⟩
      show mbind Mget (fun s => match beval c s with
        | true => mbind (runF 0 b) fun _ => runF 0 (.whl c b)
        | false => mpure ()) σ = _
      simp only [mbind_Mget]
      simp only [hbc]
      rfl
  | eWhileIter c b σ σ₁ σ₂ hbc _ _ ihB ihW =>
      obtain ⟨n₁, h₁⟩ := ihB
      obtain ⟨n₂, h₂⟩ := ihW
      refine ⟨max n₁ n₂ + 1, ?_⟩
      have h₁' : runF (max n₁ n₂) b σ = Except.ok ((), σ₁) :=
        runF_mono n₁ b σ σ₁ h₁ _ (by omega)
      have h₂' : runF (max n₁ n₂) (.whl c b) σ₁ = Except.ok ((), σ₂) :=
        runF_mono n₂ (.whl c b) σ₁ σ₂ h₂ _ (by omega)
      show mbind Mget (fun s => match beval c s with
        | true => mbind (runF (max n₁ n₂) b) fun _ => runF (max n₁ n₂) (.whl c b)
        | false => mpure ()) σ = _
      simp only [mbind_Mget, hbc]
      simp only [mbind_ok (runF (max n₁ n₂) b) (fun _ => runF (max n₁ n₂) (.whl c b)) () σ σ₁ h₁', h₂']

/-! ## 六、完备性：解释器终态 ⇒ 语义推导 -/

/-- **解释器完备性**：解释器若以任意燃料正常终止于 `σ'`，
则大步语义可推导 `s : σ ⟶ σ'`。对燃料 `n` 归纳（对语句与状态
全称化）：While 迭代情形把「体执行」与「剩余循环」两段推导用
`eWhileIter` 拼接。 -/
theorem runF_complete : ∀ (n : Nat) (s : Stmt) (σ σ' : Env),
    runF n s σ = Except.ok ((), σ') → Eval s σ σ' := by
  intro n
  induction n with
  | zero =>
    intro s σ σ' h
    simp [runF, Mthrow] at h
  | succ n ih =>
    intro s σ σ' h
    cases s with
    | skip =>
      simp [runF, mpure] at h
      rw [h]
      exact Eval.eSkip _
    | assign x e =>
      simp [runF, Mmodify] at h
      rw [← h]
      exact Eval.eAssign x e σ
    | seq a b =>
      simp only [runF, mbind] at h
      cases hrun : runF n a σ with
      | error e => rw [hrun] at h; simp at h
      | ok p =>
        obtain ⟨a₀, σ₁⟩ := p
        rw [hrun] at h
        cases a₀
        exact Eval.eSeq a b σ σ₁ σ' (ih a σ σ₁ hrun) (ih b σ₁ σ' h)
    | ite c a b =>
      simp only [runF, mbind, Mget] at h
      cases hbc : beval c σ with
      | true =>
        rw [hbc] at h
        exact Eval.eIfTrue c a b σ σ' hbc (ih a σ σ' h)
      | false =>
        rw [hbc] at h
        exact Eval.eIfFalse c a b σ σ' hbc (ih b σ σ' h)
    | whl c b =>
      simp only [runF, mbind, Mget] at h
      cases hbc : beval c σ with
      | true =>
        rw [hbc] at h
        simp only [mbind] at h
        cases hrun : runF n b σ with
        | error e => rw [hrun] at h; simp at h
        | ok p =>
          obtain ⟨a₀, σ₁⟩ := p
          rw [hrun] at h
          cases a₀
          exact Eval.eWhileIter c b σ σ₁ σ' hbc (ih b σ σ₁ hrun)
            (ih (.whl c b) σ₁ σ' h)
      | false =>
        rw [hbc] at h
        simp [mpure] at h
        subst h
        exact Eval.eWhileEnd _ _ _ hbc

/-- **双向一致性**：大步语义可推导 ⟺ 存在燃料使解释器终止于同一终态。 -/
theorem eval_iff_runF (s : Stmt) (σ σ' : Env) :
    Eval s σ σ' ↔ ∃ n, runF n s σ = Except.ok ((), σ') :=
  ⟨interpreter_sound s σ σ', fun ⟨n, hn⟩ => runF_complete n s σ σ' hn⟩

/-! ## 七、冒烟验证 -/

-- 示例程序：x := 2; y := x * 3; if y == 6 then skip else y := 0
def demo : Stmt :=
  .seq (.assign "x" (.const 2)) (.seq
    (.assign "y" (.mul (.var "x") (.const 3)))
    (.ite (.eq (.var "y") (.const 6)) .skip (.assign "y" (.const 0))))

-- 燃料充足：y 终值为 6
#eval match runF 20 demo [] with
  | .ok (_, env) => repr env | .error msg => s!"error: {msg}"
  -- [("y", 6), ("x", 2)]

-- 燃料不足：抛异常
#eval match runF 1 demo [] with
  | .ok (_, env) => repr env | .error msg => s!"error: {msg}"
  -- error: 燃料耗尽

-- 循环程序：i := 0; while i < 3 do i := i + 1（对应 s4_while_sum 的循环骨架）
def loop3 : Stmt :=
  .seq (.assign "i" (.const 0))
    (.whl (.less (.var "i") (.const 3)) (.assign "i" (.add (.var "i") (.const 1))))

#eval match runF 100 loop3 [] with
  | .ok (_, env) => repr env | .error msg => s!"error: {msg}"
  -- [("i", 3)]

-- 大步语义推导树与解释器一致（eval_iff_runF 的具体体现）：
-- 程序 i := 0; i := i + 1 的推导由 eSeq/eAssign 显式构造
def two : Stmt := .seq (.assign "i" (.const 0)) (.assign "i" (.add (.var "i") (.const 1)))

example : Eval two [] [("i", 1)] :=
  Eval.eSeq (.assign "i" (.const 0)) (.assign "i" (.add (.var "i") (.const 1)))
    [] [("i", 0)] [("i", 1)]
    (Eval.eAssign "i" (.const 0) [])
    (Eval.eAssign "i" (.add (.var "i") (.const 1)) [("i", 0)])

example : ∃ n, runF n two [] = .ok ((), [("i", 1)]) :=
  interpreter_sound _ _ _ (by
    exact Eval.eSeq (.assign "i" (.const 0)) (.assign "i" (.add (.var "i") (.const 1)))
      [] [("i", 0)] [("i", 1)]
      (Eval.eAssign "i" (.const 0) [])
      (Eval.eAssign "i" (.add (.var "i") (.const 1)) [("i", 0)]))

end MiniLang.Stage3

/-!
# 阶段一：纯函数式表达式求值引擎

本模块对应课程任务书阶段一的三项核心内容：

1. 用 `inductive` 定义算术表达式（`Add`/`Sub`/`Mul`/`Const`）与布尔表达式
   （`Eq`/`Less`/`And`/`Not`）的抽象语法树（AST）；
2. 定义变量环境 `Env`，实现从变量名到数值的映射与查找机制；
3. 编写纯函数 `eval : Expr → Env → Int`，实现表达式的求值逻辑；
   并配套 `beval : Expr → Env → Bool` 承担布尔表达式的求值。

## 设计决策

- 任务书把两类构造子列在同一个 AST 里。本模块保持「单一代数数据类型」的
  形态：一个 `inductive Expr` 同时容纳算术与布尔构造子，并给出如下约定——
  `eval` 只对算术节点有意义（布尔节点落在其未定义域，返回 0）；
  `beval` 只对布尔节点有意义（算术节点落在其未定义域，返回 false）。
  良形性（算术节点只能出现在算术位置、布尔节点只能出现在布尔位置）由前端
  静态检查保证，对应仓库 Python 实现 `sema.py` 的类型系统（`E_CONDITION_TYPE`
  等诊断在编译期拒绝形态错误的表达式）。
- 为表达 `true` / `false` 字面量并支持阶段二的布尔常量折叠，AST 额外引入
  `bconst : Bool` 构造子，与 MiniLang 语言中的布尔字面量一一对应。
- 数值采用 Lean 的数学整数 `Int`（无溢出）；与 Python 工程有符号 64 位
  回绕语义的差异在每份阶段报告的「工程对照」小节显式声明。
- 环境用关联列表实现：`lookup` 查找返回 `Option Int`，未绑定变量在求值时
  按默认值 0 处理（`.getD 0`）；`putVar` 原地覆盖同名绑定，保证环境规模
  不随赋值次数增长。
-/

namespace MiniLang.Stage1

/-! ## 一、抽象语法树 -/

/-- MiniLang 内核表达式 AST：前四个构造子为字面量与变量，
其后为算术运算（算术求值域），最后为布尔运算（布尔求值域）。 -/
inductive Expr : Type
  /-- 整数字面量，对应源语言中的十进制常量。 -/
  | const (n : Int) : Expr
  /-- 布尔字面量 `true` / `false`。 -/
  | bconst (b : Bool) : Expr
  /-- 变量引用，对应源语言中的标识符。 -/
  | var (x : String) : Expr
  /-- 加法 `a + b`。 -/
  | add (a b : Expr) : Expr
  /-- 减法 `a - b`。 -/
  | sub (a b : Expr) : Expr
  /-- 乘法 `a * b`。 -/
  | mul (a b : Expr) : Expr
  /-- 相等比较 `a == b`，结果为布尔。 -/
  | eq (a b : Expr) : Expr
  /-- 小于比较 `a < b`，结果为布尔。 -/
  | less (a b : Expr) : Expr
  /-- 逻辑与 `a && b`。 -/
  | and (a b : Expr) : Expr
  /-- 逻辑非 `!a`。 -/
  | not (a : Expr) : Expr
  deriving Repr, BEq, DecidableEq

/-! ## 二、变量环境 -/

/-- 变量环境：变量名到数学整数的映射，用关联列表实现。 -/
def Env := List (String × Int)

instance : Repr Env := inferInstanceAs (Repr (List (String × Int)))

/-- 在环境中查找变量。同名绑定取最近一次写入（关联列表头部优先）；
未绑定的变量返回 `none`。 -/
def lookup : Env → String → Option Int
  | [], _ => none
  | (y, v) :: rest, x => if y == x then some v else lookup rest x

/-- 向环境写入变量：已有同名绑定则原地覆盖，否则追加到末尾。
原地覆盖保证环境规模不随赋值次数增长。 -/
def putVar : Env → String → Int → Env
  | [], x, v => [(x, v)]
  | (y, w) :: rest, x, v =>
      if y == x then (x, v) :: rest else (y, w) :: putVar rest x v

/-! ## 三、环境机制的基本引理 -/

/-- 覆盖写入后，按同名查找必然读到刚写入的值。 -/
theorem lookup_putVar_same (env : Env) (x : String) (v : Int) :
    lookup (putVar env x v) x = some v := by
  induction env with
  | nil => simp [putVar, lookup]
  | cons p rest ih =>
    obtain ⟨y, w⟩ := p
    by_cases h : y = x
    · subst h; simp [putVar, lookup]
    · simp [putVar, lookup, h, ih]

/-- 覆盖写入不影响其他变量的查找结果。 -/
theorem lookup_putVar_other (env : Env) (x y : String) (v : Int) (hne : y ≠ x) :
    lookup (putVar env x v) y = lookup env y := by
  induction env with
  | nil => simp [putVar, lookup, Ne.symm hne]
  | cons p rest ih =>
    obtain ⟨z, w⟩ := p
    by_cases hzx : z = x
    · have hxy : x ≠ y := Ne.symm hne
      simp [putVar, lookup, hzx, hxy]
    · by_cases hzy : z = y
      · simp [putVar, lookup, hzy, hne]
      · simp [putVar, lookup, hzx, hzy, ih]

/-! ## 四、求值引擎 -/

/-- 算术求值 `eval : Expr → Env → Int`（任务书要求的核心签名）。
布尔构造子不在算术求值域内，统一返回 0（良形性由前端保证）。 -/
def eval : Expr → Env → Int
  | .const n, _ => n
  | .var x, env => (lookup env x).getD 0
  | .add a b, env => eval a env + eval b env
  | .sub a b, env => eval a env - eval b env
  | .mul a b, env => eval a env * eval b env
  | _, _ => 0

/-- 布尔求值 `beval : Expr → Env → Bool`，与 `eval` 互为补函数。
算术构造子不在布尔求值域内，统一返回 false。 -/
def beval : Expr → Env → Bool
  | .bconst b, _ => b
  | .eq a b, env => eval a env == eval b env
  | .less a b, env => eval a env < eval b env
  | .and a b, env => beval a env && beval b env
  | .not a, env => !beval a env
  | _, _ => false

/-- 求值器满足的复合等式（`rfl` 可证，作为解释器与语法结构一致性的冒烟检查）。 -/
theorem eval_add (a b : Expr) (env : Env) :
    eval (.add a b) env = eval a env + eval b env := rfl

theorem beval_and (a b : Expr) (env : Env) :
    beval (.and a b) env = (beval a env && beval b env) := rfl

/-! ## 五、冒烟验证

以下 `#eval` 在 `lake build` 时执行，输出即构建日志中的 info 消息，
用于验证求值引擎与预期一致（对应 Python 侧 `s2_precedence.ml` 等用例）。
-/

-- 空环境下求值 (1 + 2) * 3 = 9
#eval eval (.mul (.add (.const 1) (.const 2)) (.const 3)) []            -- 9

-- 变量环境：x = 3, y = 4 时求值 x * y + 1 = 13
#eval eval (.add (.mul (.var "x") (.var "y")) (.const 1))
    [("x", 3), ("y", 4)]                                                -- 13

-- 未绑定变量按 0 处理
#eval eval (.var "zzz") []                                              -- 0

-- 覆盖写入后读到新值
#eval lookup (putVar [("x", 1)] "x" 42) "x"                             -- some 42

-- 布尔求值：1 + 2 == 3 且 !(4 < 2)
#eval beval (.and (.eq (.add (.const 1) (.const 2)) (.const 3))
                   (.not (.less (.const 4) (.const 2)))) []             -- true

-- 优先级对照：2 + 3 * 4 的 AST 编码（乘法先结合）
#eval eval (.add (.const 2) (.mul (.const 3) (.const 4))) []            -- 14

end MiniLang.Stage1

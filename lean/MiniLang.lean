import MiniLang.Stage1.Arith
import MiniLang.Stage2.Optimize
import MiniLang.Stage3.Stmt
import MiniLang.Stage4.Instr

/-!
# MiniLang — 四阶段 Lean 4 形式化内核

与仓库内 Python 实现（`minilang/`）同语义的双载体项目：
Python 侧为完整工程实现，Lean 侧为四阶段任务的形式化核心与证明。

各阶段模块：
- 阶段一 `MiniLang.Stage1.Arith`   ：inductive Expr / Env / eval / beval（已完成）
- 阶段二 `MiniLang.Stage2.Optimize`：optimize + optimize_sound 等价性定理（里程碑 1）
- 阶段三 `MiniLang.Stage3.Stmt`    ：While 语言 / StateM+Except 解释器 / 大步操作语义
- 阶段四 `MiniLang.Stage4.Instr`   ：栈式 VM / compile / compile_correct（里程碑 2）
- 验收   `MiniLang.Tests`          ：各阶段 #eval 冒烟用例
-/

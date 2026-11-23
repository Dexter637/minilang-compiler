# -*- coding: utf-8 -*-
"""把 Lean 4 形式化内核（四阶段）的内容更新进主实验报告。

用法（仓库根目录）：
    python docs/update_main_report.py

改动（最小侵入）：
1. 1.1 实验背景与目的 末尾追加一段双载体背景；
2. 在原“第六章 实验总结”之前插入新的“第六章 Lean 4 形式化内核：四阶段形式化验证”，
   原 第六章→第七章、6.1/6.2/6.3→7.1/7.2/7.3；
3. 附录 A 末尾补充 lean/ 与 docs/ 的文件清单；
4. 目录域与 PDF 由 docs/export_main_report_pdf.ps1 更新导出。
"""
import io
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parent.parent
DOCX = ROOT / "编译原理实验报告-MiniLang-刘澎.docx"


def set_font(run, *, size=Pt(12), font="宋体", mono=False, bold=False):
    run.font.size = size
    run.font.bold = bold
    name = "Consolas" if mono else font
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def para_before(anchor, text, *, size=Pt(12), mono=False, bold=False, indent=True,
                style=None):
    p = anchor.insert_paragraph_before()
    if style is not None:
        p.style = anchor.part.document.styles[style]
    run = p.add_run(text)
    set_font(run, size=size, mono=mono, bold=bold)
    if indent and style is None:
        p.paragraph_format.first_line_indent = Cm(0.74)
    p.paragraph_format.space_after = Pt(6)
    return p


def heading_before(anchor, text, level):
    p = anchor.insert_paragraph_before(style=anchor.part.document.styles["Heading %d" % level])
    run = p.add_run(text)
    set_font(run, size=Pt(15 if level == 1 else 13), font="黑体", bold=True)
    return p


def move_table_before(doc, anchor, headers, rows, widths):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    layout = t._tbl.tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"})
    t._tbl.tblPr.append(layout)
    for j, h in enumerate(headers):
        cell = t.rows[0].cells[j]
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cell.paragraphs[0].add_run(h)
        set_font(run, size=Pt(10.5), bold=True)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            run = t.rows[i + 1].cells[j].paragraphs[0].add_run(str(val))
            set_font(run, size=Pt(10.5))
    total = sum(widths)
    widths = [w * 15.6 / total for w in widths]
    for j, w in enumerate(widths):
        for row in t.rows:
            row.cells[j].width = Cm(w)
    for row in t.rows:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(tr_pr.makeelement(qn("w:cantSplit"), {}))
    anchor._p.addprevious(t._tbl)
    return t


def code_before(anchor, text):
    for line in text.rstrip().splitlines():
        p = anchor.insert_paragraph_before()
        run = p.add_run(line if line else " ")
        set_font(run, size=Pt(9), mono=True)
        p.paragraph_format.left_indent = Cm(0.4)
        p.paragraph_format.space_after = Pt(0)
    tail = anchor.insert_paragraph_before()
    tail.paragraph_format.space_after = Pt(2)


def main():
    doc = Document(str(DOCX))
    from docx.oxml.ns import qn as _qn
    from docx.text.paragraph import Paragraph
    paras = [Paragraph(c, doc) for c in doc.element.body.iterchildren() if c.tag == _qn("w:p")]

    # 定位锚点
    idx_12 = next(i for i, p in enumerate(paras) if p.text.strip().startswith("1.2"))
    idx_ch6 = next(i for i, p in enumerate(paras) if p.text.strip() == "第六章 实验总结")
    idx_appendix_b = next(i for i, p in enumerate(paras) if p.text.strip().startswith("附录 B"))

    # --- 1. 1.1 末尾追加双载体背景段 ---
    anchor_12 = paras[idx_12]
    para_before(anchor_12,
                "在上述 Python 工程之外，本实验还以最小破坏性方式完成了 Lean 4 形式化内核扩展"
                "（见第六章）：以 inductive 定义表达式与语句 AST、纯函数求值器、优化通道的语义"
                "等价性定理、While 语言的大步操作语义，以及编译到栈式虚拟机的端到端正确性证明，"
                "形成「工程实现 + 形式化证明」的双载体结构。Python 侧以抽样测试验证行为，Lean 侧"
                "以全称定理验证语义，两者共用同一套 MiniLang 语言设计，改造全程 Python 工程零修改、"
                "89 项回归测试保持通过。")

    # --- 2. 原第六章更名，6.x → 7.x ---
    paras[idx_ch6].runs[0].text = "第七章 实验总结"
    for i, p in enumerate(paras):
        t = p.text.strip()
        if t == "6.1 实验成果":
            p.runs[0].text = "7.1 实验成果"
        elif t == "6.2 遇到的问题与解决方法":
            p.runs[0].text = "7.2 遇到的问题与解决方法"
        elif t == "6.3 收获与后续改进":
            p.runs[0].text = "7.3 收获与后续改进"

    # --- 3. 在原第六章（现第七章）之前插入新第六章 ---
    anchor = paras[idx_ch6]
    heading_before(anchor, "第六章 Lean 4 形式化内核：四阶段形式化验证", 1)

    heading_before(anchor, "6.1 形式化内核概览与双载体定位", 2)
    para_before(anchor,
                "本阶段在仓库 lean/ 目录新增一个与 Python 工程同语义的 Lean 4 形式化内核，"
                "覆盖课程任务书的四个阶段：表达式求值引擎、优化通道的语义等价性证明（里程碑 1）、"
                "While 语言的大步操作语义、栈式虚拟机的代码生成与端到端编译正确性证明（里程碑 2）。"
                "内核共四个模块（Stage1.Arith / Stage2.Optimize / Stage3.Stmt / Stage4.Instr），"
                "全部定理不含 sorry/admit，由 Lean 4.33.1 内核完整校验。")
    move_table_before(doc, anchor, ["载体", "实现语言", "验证手段", "角色"], [
        ["Python 工程（minilang/）", "Python 3.12（仅标准库）",
         "89 项回归测试 + 21 个带期望结果的端到端用例 + 双模式差分测试",
         "实现载体：完整流水线与工作台，抽样验证行为"],
        ["Lean 内核（lean/MiniLang/）", "Lean 4.33.1（仅 core，不引 Mathlib）",
         "全称定理（优化等价、解释器与语义双向一致、编译正确性）",
         "证明载体：对任意程序/任意环境成立的形式化保证"],
    ], [4.6, 4.2, 5.4, 4.4])
    para_before(anchor,
                "运行环境：Windows 11 ×64；Lean 4.33.1（leanprover/lean4:v4.33.1，经 Elan 安装）"
                "与 Lake 5.0.0。改造遵守最小破坏性原则：minilang/、web/、examples/、testcases/ 及全部"
                "工程文档零修改；双门禁贯穿始终——Gate A（Python 回归 89/89）与 Gate B（lake build 零错误），"
                "任何阶段变红即回退排查。数值语义的已声明差异：内核采用数学整数 Int（证明干净），"
                "工程为有符号 64 位回绕；i64 回绕的形式化列为展望。")

    heading_before(anchor, "6.2 阶段一：纯函数式表达式求值引擎", 2)
    para_before(anchor,
                "以 inductive Expr 定义算术与布尔表达式的单一代数数据类型（Const/BConst/Var/Add/Sub/"
                "Mul/Eq/Less/And/Not 十类构造子），定义关联列表环境 Env 与查找/覆盖写入机制"
                "（lookup/putVar），并按任务书字面签名实现纯函数 eval : Expr → Env → Int，配套 "
                "beval : Expr → Env → Bool。求值域约定：eval 只对算术节点有意义（布尔节点返回 0），"
                "beval 只对布尔节点有意义（算术节点返回 false），良形性由前端类型检查（sema.py）"
                "保证。环境机制的合法性（覆盖写入读到新值、不影响其他变量）以两条结构归纳引理证明。")
    code_before(anchor, """inductive Expr : Type
  | const (n : Int) | bconst (b : Bool) | var (x : String)
  | add (a b : Expr) | sub (a b : Expr) | mul (a b : Expr)
  | eq (a b : Expr) | less (a b : Expr) | and (a b : Expr) | not (a : Expr)

def eval : Expr → Env → Int
  | .const n, _ => n
  | .var x, env => (lookup env x).getD 0
  | .add a b, env => eval a env + eval b env
  | .sub a b, env => eval a env - eval b env
  | .mul a b, env => eval a env * eval b env
  | _, _ => 0   -- 布尔节点在算术域外，良形性由前端保证""")
    para_before(anchor,
                "构建期 #eval 冒烟全部符合预期：算术复合求值 9、变量环境查找 13、未绑定变量 0、"
                "覆盖写入读到 some 42、布尔复合求值 true、优先级对照 14。")

    heading_before(anchor, "6.3 阶段二：优化通道与语义等价性证明（里程碑 1）", 2)
    para_before(anchor,
                "实现 optimize : Expr → Expr：常量折叠（Add (Const 1) (Const 2) 在编译期折叠为 "
                "Const 3）与代数化简（Add e (Const 0) → e、Sub e (Const 0) → e、乘 0/乘 1 消去、"
                "布尔常量折叠）。证明采用「构造器辅助函数两步走」结构：先把每个二元构造子的重写"
                "规则提取为 mk* 辅助函数，对每个辅助函数证明对任意操作数成立的声音性引理，"
                "主定理再按表达式结构归纳——叶子情形 rfl，二元情形定义展开后改写归纳假设即得。")
    code_before(anchor, """theorem optimize_sound : ∀ (env : Env) (e : Expr), eval (optimize e) env = eval e env
  -- 结构归纳：叶子 rfl；add 情形：
  | add a b iha ihb =>
      show eval (mkAdd (optimize a) (optimize b)) env = eval a env + eval b env
      rw [mkAdd_sound, iha, ihb]""")
    para_before(anchor,
                "任务书两个示例由构建期 #eval 与编译期断言双重验证：optimize (.add (.const 1) "
                "(.const 2)) 求值为 Expr.const 3、optimize (.add (.var \"x\") (.const 0)) 求值为 "
                "Expr.var \"x\"，且 example … := rfl 将结果固化为类型级事实。范围说明：布尔折叠规则"
                "限定为只产出布尔形状节点，从而全称保持 eval 与 beval；「算术代数化简保持 beval」"
                "在无类型内核上不成立，其根源是输入未定型——工程侧类型检查保证运行期只遇到良形"
                "表达式，良形片段上两类语义同时保持。")

    heading_before(anchor, "6.4 阶段三：控制流抽象与大步操作语义", 2)
    para_before(anchor,
                "语句层定义 skip/Assign/Seq/If-Then-Else/While 五类构造子；解释器以状态单子 "
                "M α := Env → Except String (α × Env)（与 core 的 StateT Env (Except String) 同构，"
                "自带十行实现并证明单子三律）重构，管理状态流转与异常；解释器 runF 采用燃料制"
                "（每层递归消耗 1 步，燃料耗尽抛异常），解决 While 无限执行在 Lean 中的停机问题——"
                "与工程 VM 的步数上限（默认 10,000,000）同一思想。大步操作语义以归纳命题 Eval : "
                "Stmt → Env → Env → Prop 精确定义，共七条规则（skip、赋值、顺序、条件真/假、"
                "循环结束/迭代）。")
    code_before(anchor, """-- 可靠性（任务书要求方向）：语义推导 ⇒ 存在燃料使解释器终止于同一终态
theorem interpreter_sound : ∀ (s : Stmt) (σ σ' : Env), Eval s σ σ' →
    ∃ n, runF n s σ = Except.ok ((), σ')
-- 完备性：解释器正常返回 ⇒ 语义推导成立
theorem runF_complete : ∀ (n : Nat) (s : Stmt) (σ σ' : Env),
    runF n s σ = Except.ok ((), σ') → Eval s σ σ'
-- 双向一致性
theorem eval_iff_runF (s : Stmt) (σ σ' : Env) :
    Eval s σ σ' ↔ ∃ n, runF n s σ = Except.ok ((), σ')""")
    para_before(anchor,
                "证明要点：燃料单调性引理 runF_mono 按 n 归纳、对语句与状态全称化，While 情形中"
                "循环自身的归纳假设恰好覆盖「回到循环开头」的递归；interpreter_sound 对 Eval 推导"
                "归纳，While 迭代情形用 runF_mono 把体执行与剩余循环的燃料统一到 max n₁ n₂；"
                "runF_complete 对燃料归纳，把两段推导用 eWhileIter 拼接。构建期验证：复合程序 "
                "x := 2; y := x*3; if y == 6 … 终态 [(\"x\", 2), (\"y\", 6)]、燃料不足抛出"
                "「燃料耗尽」异常、while i < 3 循环后 i = 3。")

    heading_before(anchor, "6.5 阶段四：目标机代码生成与端到端编译正确性（里程碑 2）", 2)
    para_before(anchor,
                "定义栈式虚拟机 ISA（push/load/store/binop/bnot/jmp/jmpIfFalse/jmpBack/halt，"
                "与任务书 Push/Load/Store/BinOp/Jmp/JmpIfFalse 逐一对应）与执行语义"
                "vm_step/vm_runN/vm_run；编译器 compS : Stmt → List Instr 把赋值右部走 compE"
                "（栈顶恰为 eval e σ）、条件走 compB（栈顶恰为 b2i (beval e σ)），控制流用相对"
                "跳转与自然数 pc。证明采用组合式（APPEND 式）不变式：对任意前后缀，语句的机器码把"
                "⟨pre.length, S, σ⟩ 恰好带到 ⟨pc, S, σ'⟩ 且栈内容守恒，对 Eval 推导归纳，While 迭代"
                "情形由循环自身的归纳假设闭合回边。")
    code_before(anchor, """-- 终极定理：运行编译产物的最终内存状态与源程序操作语义严格一致
theorem compile_correct : ∀ (s : Stmt) (σ σ' : Env), Eval s σ σ' →
    ∃ n, vm_run (n + 1) (compS s ++ [Instr.halt]) ⟨0, [], σ⟩
         = some ⟨(compS s).length, [], σ'⟩
-- 机器可检验实例（示例程序 i := 0; while i < 3 do i := i + 1）：
theorem vm_prog : ∃ n, vm_run (n + 1) (compS prog ++ [Instr.halt]) ⟨0, [], []⟩
    = some ⟨(compS prog).length, [], [("i", 3)]⟩ := compile_correct _ _ _ eval_prog""")
    para_before(anchor,
                "示例程序的编译产物为 11 条指令（含 1 条 jmpBack 回边）；其大步语义推导树由 "
                "eSeq/eWhileIter/eAssign/eWhileEnd 显式构造（循环条件 0<3、1<3、2<3 为真、3<3 为假"
                "均由 rfl 判定），vm_prog 由 compile_correct 直接实例化——「运行编译产物所得最终"
                "内存状态与源程序操作语义推导的状态严格一致」在具体程序上被 Lean 内核完整校验。")

    heading_before(anchor, "6.6 交付物与双门禁", 2)
    para_before(anchor,
                "形式化内核交付 lean/MiniLang/ 四个阶段模块；docs/ 目录交付四份阶段实验报告"
                "（每份含任务描述、设计决策、核心代码、证明思路与关键引理、运行验证、工程对照）。"
                "双门禁终态：")
    move_table_before(doc, anchor, ["门禁", "命令", "结果", "状态"], [
        ["Gate A（Python 安全网）", "python -m unittest discover -s minilang/tests -q",
         "Ran 89 tests · OK", "通过"],
        ["Gate B（Lean 构建）", "lake build（lean/ 目录）",
         "Build completed successfully (7 jobs)", "通过"],
    ], [4.2, 6.4, 3.8, 1.6])

    # --- 4. 附录 A 末尾补充 lean/ 与 docs/ 清单 ---
    anchor_b = paras[idx_appendix_b]
    para_before(anchor_b,
                "Lean 形式化内核与阶段报告（第六章）：lean/MiniLang/Stage1/Arith.lean（表达式 "
                "AST、环境、eval/beval 与环境引理）、lean/MiniLang/Stage2/Optimize.lean（优化通道"
                "与 optimize_sound）、lean/MiniLang/Stage3/Stmt.lean（状态/异常单子解释器、大步"
                "语义与双向一致性）、lean/MiniLang/Stage4/Instr.lean（栈式 VM、编译器与 "
                "compile_correct）；docs/ 目录为四份阶段实验报告及其生成脚本"
                "（build_stage_reports.py / export_stage_pdf.ps1）。")

    doc.save(str(DOCX))
    print("main report updated:", DOCX)


if __name__ == "__main__":
    main()

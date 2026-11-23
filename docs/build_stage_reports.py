# -*- coding: utf-8 -*-
"""生成四份阶段实验报告 DOCX（编译原理课程·Lean 4 形式化内核）。

用法（仓库根目录）：
    python docs/build_stage_reports.py

输出：docs/编译原理阶段报告-阶段一-表达式求值引擎-刘澎.docx 等 4 份。
随后运行 docs/export_stage_pdf.ps1 用 Word COM 更新目录并导出 PDF。
全部数据取自仓库实际代码与实际运行结果（lean/build 日志、Gate A 89/89）。
"""
import io
import os
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
LOGO = OUT / "assets" / "image1.jpeg"

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
MONO_FONT = "Consolas"
BODY_PT = Pt(12)      # 小四
CODE_PT = Pt(9)       # 小五
TABLE_PT = Pt(10.5)   # 五号

SECTIONS = {
    "Stage1": ("lean/MiniLang/Stage1/Arith.lean", "MiniLang/Stage1/Arith.lean"),
    "Stage2": ("lean/MiniLang/Stage2/Optimize.lean", "MiniLang/Stage2/Optimize.lean"),
    "Stage3": ("lean/MiniLang/Stage3/Stmt.lean", "MiniLang/Stage3/Stmt.lean"),
    "Stage4": ("lean/MiniLang/Stage4/Instr.lean", "MiniLang/Stage4/Instr.lean"),
}


def lean_sections(stage):
    """读取 Lean 文件并按 `/-! ##` 小节标题切分，返回 {标题: 代码文本}。"""
    path = ROOT / SECTIONS[stage][0]
    text = io.open(path, encoding="utf-8").read()
    parts = re.split(r"/-! ## (.*?) -/\n", text)
    # parts[0] 是文件头注释，之后成对出现（标题, 内容）
    out = {"文件头": parts[0]}
    for i in range(1, len(parts), 2):
        out[parts[i].strip()] = parts[i + 1]
    return out


def set_font(run, *, size=BODY_PT, font=BODY_FONT, mono=False, bold=False):
    run.font.size = size
    run.font.bold = bold
    if mono:
        run.font.name = MONO_FONT
        run._element.rPr.rFonts.set(qn("w:eastAsia"), MONO_FONT)
    else:
        run.font.name = font
        run._element.rPr.rFonts.set(qn("w:eastAsia"), font)


def para(doc, text, *, size=BODY_PT, font=BODY_FONT, mono=False, bold=False,
         align=None, space_after=6, indent=False, color=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    run = p.add_run(text)
    set_font(run, size=size, font=font, mono=mono, bold=bold)
    if color:
        run.font.color.rgb = color
    return p


def heading(doc, text, level=1):
    sizes = {1: Pt(15), 2: Pt(13), 3: Pt(12)}
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    set_font(run, size=sizes[level], font=HEAD_FONT, bold=True)
    if level == 1:
        p.style = doc.styles["Heading 1"]
        run = p.runs[0]
        set_font(run, size=sizes[1], font=HEAD_FONT, bold=True)
        p.paragraph_format.space_before = Pt(14)
    elif level == 2:
        p.style = doc.styles["Heading 2"]
        run = p.runs[0]
        set_font(run, size=sizes[2], font=HEAD_FONT, bold=True)
    else:
        p.style = doc.styles["Heading 3"]
        run = p.runs[0]
        set_font(run, size=sizes[3], font=HEAD_FONT, bold=True)
    return p


def code_block(doc, text):
    for line in text.rstrip().splitlines():
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Cm(0.4)
        run = p.add_run(line if line else " ")
        set_font(run, size=CODE_PT, mono=True)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tbl_pr = t._tbl.tblPr
    layout = tbl_pr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"})
    tbl_pr.append(layout)
    for j, h in enumerate(headers):
        cell = t.rows[0].cells[j]
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cell.paragraphs[0].add_run(h)
        set_font(run, size=TABLE_PT, bold=True)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.rows[i + 1].cells[j]
            run = cell.paragraphs[0].add_run(str(val))
            set_font(run, size=TABLE_PT, mono=False)
    if widths:
        total = sum(widths)
        scale = 15.6 / total
        widths = [w * scale for w in widths]
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(w)
    for row in t.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant = tr_pr.makeelement(qn("w:cantSplit"), {})
        tr_pr.append(cant)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def cover(doc, stage_no, subtitle):
    para(doc, "2026—2027 学年第 1 学期", size=Pt(14), bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    para(doc, "编译原理课程", size=Pt(14), bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    para(doc, "阶段实验报告（阶段%s）" % stage_no, size=Pt(16), bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(LOGO), width=Cm(4.5))
    para(doc, "—— %s ——" % subtitle, size=Pt(13), bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    for label, value in (
        ("学        院", "软件学院"),
        ("学        号", "2411310217"),
        ("专 业 班 级", "软件工程  软件 z2402"),
        ("姓        名", "刘澎"),
        ("指 导 教 师", "苑炜弢"),
        ("完 成 日 期", "2026 年 11 月"),
    ):
        para(doc, "%s：  %s" % (label, value), size=Pt(13), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)
    doc.add_page_break()
    # 目录页
    para(doc, "目  录", size=Pt(14), bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    p = doc.add_paragraph()
    fld = p.add_run()
    fld._element.append(_parse_xml_toc())
    doc.add_page_break()


def _parse_xml_toc():
    from docx.oxml import OxmlElement
    el = OxmlElement("w:fldSimple")
    el.set(qn("w:instr"), r'TOC \o "1-2" \h \z \u')
    hint = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "（在 Word 中按 F9 或“更新域”生成目录）"
    hint.append(t)
    el.append(hint)
    return el


def gate_table(doc):
    table(doc, ["门禁", "命令", "结果", "状态"], [
        ["Gate A（Python 安全网）", "python -m unittest discover -s minilang/tests -q",
         "Ran 89 tests · OK", "通过"],
        ["Gate B（Lean 构建）", "lake build（lean/ 目录）",
         "Build completed successfully (7 jobs)", "通过"],
    ], widths=[4.2, 6.4, 3.8, 1.6])


def env_para(doc):
    para(doc, "运行环境：Windows 11（10.0.26200）×64；Lean 4.33.1（leanprover/lean4:v4.33.1，"
              "经 Elan 安装于 C:\\Users\\ASUS\\.elan\\bin）；Lake 5.0.0；Python 3.12.4。"
         "不引入 Mathlib，仅依赖 Lean core（simp/rw/exact/omega/induction 均为 core 自带）。",
         indent=True)


def eval_table(doc, rows):
    table(doc, ["#eval 表达式（冒烟验证）", "构建日志输出", "说明"], rows,
          widths=[8.0, 4.2, 3.8])


# --------------------------------------------------------------------------- #
# 阶段一
# --------------------------------------------------------------------------- #
def build_stage1():
    doc = Document()
    sec = lean_sections("Stage1")
    cover(doc, "一", "MiniLang 形式化内核：纯函数式表达式求值引擎")

    heading(doc, "第一章 任务描述与目标", 1)
    para(doc, "本章任务对应课程任务书阶段一：完成 Lean 4、Elan 与 Lake 构建系统的配置；"
              "使用 inductive 关键字定义算术表达式（Add、Sub、Mul、Const）与布尔表达式"
              "（Eq、Less、And、Not）的抽象语法树；定义变量环境（Environment），实现从变量名"
              "到数值的映射及查找机制；编写纯函数 eval : Expr → Env → Int，实现表达式的求值逻辑。",
         indent=True)
    env_para(doc)
    para(doc, "本阶段是全部后续工作的地基：阶段二的优化器作用于同一 AST，阶段三的语句"
              "层复用其求值器，阶段四的编译器以其求值语义为编译正确性的参照。因此除任务书"
              "要求的求值器之外，本章还建立了环境机制的合法性引理，为后续归纳证明铺路。",
         indent=True)

    heading(doc, "第二章 总体设计与设计决策", 1)
    heading(doc, "2.1 模块划分", 2)
    table(doc, ["模块（lean/ 下）", "内容", "任务书对应点"], [
        ["MiniLang/Stage1/Arith.lean", "Expr AST、Env、lookup/putVar、eval/beval、环境引理",
         "AST 定义 / 状态环境 / 解释器"],
        ["MiniLang.lean", "包根模块，按阶段逐步启用 import", "工程组织"],
        ["lakefile.toml + lean-toolchain", "lean_lib MiniLang；leanprover/lean4:v4.33.1",
         "构建系统配置"],
    ], widths=[5.6, 7.0, 4.4])
    heading(doc, "2.2 关键设计决策", 2)
    para(doc, "（1）单一代数数据类型 + 双求值函数。任务书把算术与布尔构造子列在同一个 AST 中，"
              "本内核保持该形态：一个 inductive Expr 同时容纳十类构造子，并给出 eval : Expr → Env → Int"
              "与 beval : Expr → Env → Bool 两个全函数，贴合任务书字面签名。", indent=True)
    para(doc, "（2）求值域约定。eval 只对算术节点有意义（布尔节点返回 0），beval 只对布尔节点"
              "有意义（算术节点返回 false）。良形性——算术节点只出现在算术位置、布尔节点只出现在"
              "布尔位置——由前端静态检查保证，对应仓库 Python 实现 sema.py 的类型系统"
              "（E_CONDITION_TYPE、E_OPERAND_TYPE 等诊断在编译期拒绝形态错误的表达式）。", indent=True)
    para(doc, "（3）布尔字面量扩展。为表达 true/false 并支持阶段二的布尔常量折叠，AST 引入"
              "bconst : Bool 构造子，与 MiniLang 语言的布尔字面量一一对应。", indent=True)
    para(doc, "（4）数学整数。数值采用 Lean 的 Int（无溢出）；Python 工程为有符号 64 位回绕语义。"
              "该差异是已确认的决策：形式化侧取数学整数使证明干净，i64 回绕的形式化列为展望，"
              "每份报告的对照章节均显式声明。", indent=True)
    para(doc, "（5）环境用关联列表。lookup 返回 Option Int，未绑定变量在求值时按默认值 0 处理"
              "（getD 0）；putVar 原地覆盖同名绑定，保证环境规模不随赋值次数增长。", indent=True)

    heading(doc, "第三章 核心实现", 1)
    heading(doc, "3.1 抽象语法树", 2)
    code_block(doc, sec["一、抽象语法树"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.2 变量环境", 2)
    code_block(doc, sec["二、变量环境"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.3 求值引擎", 2)
    code_block(doc, sec["四、求值引擎"].split("/-!", 1)[0].rstrip())

    heading(doc, "第四章 形式化验证", 1)
    para(doc, "本章证明两条环境机制合法性引理：覆盖写入后按同名查找必然读到刚写入的值"
              "（lookup_putVar_same），且覆盖写入不影响其他变量的查找结果（lookup_putVar_other）。"
              "两者均对环境做结构归纳，by_cases 分支处理表头键与目标名是否相等。", indent=True)
    code_block(doc, sec["三、环境机制的基本引理"].split("/-!", 1)[0].rstrip())
    para(doc, "此外以 rfl 级别的复合等式（eval_add、beval_and）确认解释器与语法结构一致："
              "eval (.add a b) env = eval a env + eval b env 由定义直接成立。", indent=True)

    heading(doc, "第五章 运行验证", 1)
    para(doc, "lake build 在构建时执行文件内的 #eval 冒烟用例，输出直接进入构建日志。"
              "本阶段全部输出与预期一致：", indent=True)
    eval_table(doc, [
        ["eval ((1+2)*3) []", "9", "算术复合求值"],
        ["eval (x*y+1) [x↦3, y↦4]", "13", "变量环境查找"],
        ["eval (var zzz) []", "0", "未绑定变量按 0 处理"],
        ["lookup (putVar [x↦1] x 42) x", "some 42", "覆盖写入读到新值"],
        ["beval ((1+2==3) && !(4<2)) []", "true", "布尔复合求值"],
        ["eval (2+3*4) []", "14", "优先级（乘法先结合）"],
    ])
    para(doc, "双门禁状态（本阶段改造全程保持绿色，Python 工程 0 修改）：", indent=True)
    gate_table(doc)

    heading(doc, "第六章 与现有工程实现的对照", 1)
    table(doc, ["工程实现（minilang/）", "形式化内核（lean/）", "关系"], [
        ["ast_nodes.py：dataclass 冻结节点（IntLiteral/BoolLiteral/BinaryExpr…）",
         "inductive Expr 十类构造子", "同构：同一语法成分的两种载体"],
        ["sema.py：类型检查、确定赋值、槽位分配",
         "求值域约定（eval/beval 的未定义域）", "工程侧静态保证内核假设的良形性"],
        ["symbols.py：Symbol(id, slot) 槽位表", "Env 关联列表 + lookup/putVar",
         "工程用槽位索引，内核用名字寻址，语义一致"],
        ["vm.py 的解释执行（工程侧以字节码为载体）",
         "eval/beval 直接解释 AST", "阶段四将证明编译保持该语义"],
        ["整数：i64 溢出按 2^64 回绕", "数学整数 Int（无溢出）",
         "已声明差异；c2_int64_bounds 用例覆盖工程行为"],
    ], widths=[6.0, 5.6, 5.4])

    heading(doc, "第七章 阶段小结", 1)
    para(doc, "本阶段完成了 Lean 4 工具链与 Lake 构建配置，以 168 行 Lean 代码建立了四阶段"
              "共用的表达式内核：单一代数数据类型、关联列表环境、双求值函数，并以两条环境"
              "引理与 rfl 级复合等式完成初步形式化验证。全程未修改 Python 工程任何文件，"
              "89 项回归测试保持通过。阶段二将在此基础上引入优化通道与结构归纳证明。",
         indent=True)

    out = OUT / "编译原理阶段报告-阶段一-表达式求值引擎-刘澎.docx"
    doc.save(str(out))
    return out


# --------------------------------------------------------------------------- #
# 阶段二
# --------------------------------------------------------------------------- #
def build_stage2():
    doc = Document()
    sec = lean_sections("Stage2")
    cover(doc, "二", "编译器优化策略与语义等价性证明（里程碑 1）")

    heading(doc, "第一章 任务描述与目标", 1)
    para(doc, "本章任务对应课程任务书阶段二（里程碑 1）：编写 optimize : Expr → Expr，实现常量"
              "折叠（例如将 Add (Const 1) (Const 2) 在编译期折叠为 Const 3）与代数化简"
              "（如消除 Add e (Const 0)）；使用结构归纳法在 Lean 4 中严格证明 ∀ (env : Env) (e : Expr), "
              "eval env (optimize e) = eval env e；并熟练掌握 simp、rw、exact 等证明策略的工程化应用。",
         indent=True)
    env_para(doc)

    heading(doc, "第二章 总体设计与设计决策", 1)
    heading(doc, "2.1 证明结构：构造器辅助函数两步走", 2)
    para(doc, "若直接对 optimize 的嵌套匹配做归纳，证明会在「优化后子式是什么形状」上产生大量"
              "分支。本内核把每个二元构造子的重写规则提取为构造器辅助函数 mkAdd/mkSub/mkMul/"
              "mkEq/mkLess/mkAnd/mkNot（输入为已优化的子式），先对每个辅助函数证明**对任意操作数"
              "成立**的声音性引理——这些引理不依赖归纳假设，只用 unfold + split + simp 完成；"
              "主定理再按表达式结构归纳：叶子情形 rfl，二元情形 show（定义展开）后 rw [辅助引理, "
              "归纳假设] 即得。新增代数规则只需更新对应辅助函数及其引理，主定理证明完全复用。",
         indent=True)
    heading(doc, "2.2 重写规则清单", 2)
    table(doc, ["构造子", "规则（输入已优化）", "对应任务书要求"], [
        ["Add", "两常量 → Const (x+y)；任一侧 Const 0 → 消去加法",
         "常量折叠 / 代数化简（Add e (Const 0) → e）"],
        ["Sub", "两常量 → Const (x−y)；右侧 Const 0 → 消去减法", "常量折叠 / 代数化简"],
        ["Mul", "两常量 → Const (x*y)；任一侧 Const 0 → Const 0；任一侧 Const 1 → 消去乘法",
         "常量折叠 / 代数化简"],
        ["Eq / Less", "两常量 → BConst (x==y) / BConst (x<y)", "常量折叠（布尔域）"],
        ["And", "零元吸收：任一侧 BConst false → BConst false；双 true → BConst true",
         "布尔常量折叠"],
        ["Not", "BConst b → BConst (!b)", "布尔常量折叠"],
    ], widths=[2.6, 9.2, 5.2])
    heading(doc, "2.3 范围说明（布尔折叠的边界）", 2)
    para(doc, "阶段一的求值约定是 eval 把布尔节点映射为 0、beval 把算术节点映射为 false"
              "（未定型内核 AST 上的全函数）。据此：算术重写规则（含 Add e (Const 0) → e 这类"
              "「上提子式」的化简）保持 eval 语义——这是任务书要求并已全称证明的定理；布尔折叠"
              "规则被限定为只产出布尔形状的节点，因此同样全称保持 eval 并全称保持 beval"
              "（mkEq_bsound 等引理）。「算术代数化简保持 beval」在无类型内核上不成立——例如把布尔"
              "子式从 Add 的位置上提后，其 beval 值从 false 变为真实布尔值；根源是输入表达式未定型。"
              "工程实现（minilang/sema.py）的类型检查保证运行期只会遇到良形表达式，良形片段上"
              "两类语义同时保持；良形性的形式化（typed AST）列为后续展望。", indent=True)

    heading(doc, "第三章 核心实现", 1)
    heading(doc, "3.1 构造器辅助函数", 2)
    code_block(doc, sec["一、构造器辅助函数（重写规则的承载者）"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.2 优化通道", 2)
    code_block(doc, sec["三、优化通道"].split("/-!", 1)[0].rstrip())

    heading(doc, "第四章 形式化验证", 1)
    heading(doc, "4.1 辅助引理（对任意操作数成立）", 2)
    para(doc, "以 mkAdd 为例，其余六个辅助函数同型：unfold 展开定义后用 split 沿 if/match 分支"
              "逐情形化简，每个分支最终由 eval 的定义方程与 Int 算术引理（zero_add、add_zero、"
              "zero_mul、mul_one 等）闭题。布尔折叠另证 _eval0 引理（eval 对所有布尔形状节点取 0）"
              "与 _bsound 引理（beval 语义保持）。", indent=True)
    code_block(doc, sec["二、辅助函数的声音性引理（对任意操作数成立）"].split("/-!", 1)[0].rstrip())
    heading(doc, "4.2 主定理：结构归纳", 2)
    code_block(doc, sec["四、主定理：结构归纳证明优化不改变算术语义"].split("/-!", 1)[0].rstrip())
    para(doc, "证明要点：叶子情形 optimize 恒等，rfl 成立；算术二元情形由定义展开为 "
              "mk* (optimize a) (optimize b)，套用辅助引理后改写归纳假设 iha/ihb 即得；布尔二元"
              "情形两侧的 eval 都是布尔域上的 0，由 _eval0 引理收尾。全定理不含任何 sorry 或 "
              "admit，Lean 内核完整校验通过。", indent=True)

    heading(doc, "第五章 运行验证", 1)
    eval_table(doc, [
        ["optimize (.add (.const 1) (.const 2))", "Expr.const 3",
         "任务书示例：Add (Const 1) (Const 2) ⟶ Const 3"],
        ["optimize (.add (.var \"x\") (.const 0))", "Expr.var \"x\"",
         "任务书示例：Add e (Const 0) ⟶ e"],
        ["optimize (.add (.const 0) (.var \"y\"))", "Expr.var \"y\"", "左零元同样消去"],
        ["optimize (.mul (.add (.const 2) (.const 3)) (.var \"n\"))",
         "Expr.mul (Expr.const 5) (Expr.var \"n\")", "嵌套：子树先折叠再参与父节点化简"],
        ["optimize (.sub (.mul (.const 1) (.var \"k\")) (.const 0))", "Expr.var \"k\"",
         "乘 1 与减 0 双重化简"],
        ["optimize (.eq (.const 2) (.const 2))", "Expr.bconst true", "比较的常量折叠"],
    ])
    para(doc, "另有三条编译期断言（example … := rfl）将化简结果固定为类型级事实，任何回归"
              "都会直接导致构建失败：optimize (.add (.const 1) (.const 2)) = .const 3、"
              "optimize (.add (.var \"x\") (.const 0)) = .var \"x\"、"
              "optimize (.sub (.mul (.const 1) (.var \"k\")) (.const 0)) = .var \"k\"。", indent=True)
    para(doc, "双门禁状态（全程绿色）：", indent=True)
    gate_table(doc)

    heading(doc, "第六章 与现有工程实现的对照", 1)
    table(doc, ["工程实现（minilang/optimize.py）", "形式化内核（lean/Stage2）", "关系"], [
        ["常量传播（worklist 数据流）+ 常量折叠 + 块内 CSE + DCE + 分支剪枝",
         "递归代数重写（常量折叠 + 恒元/零元消去）",
         "工程优化器更强（跨语句数据流），内核聚焦任务书要求的表达式级重写"],
        ["验证手段：优化/未优化双模式差分测试（输出与退出码逐字一致）+ 89 项回归",
         "验证手段：全称定理 optimize_sound（∀ env e，语义严格相等）",
         "抽样测试 vs 全称证明，互补成双载体"],
        ["除法/取模不被折叠为编译错误（保留运行时陷阱）",
         "内核表达式层无除法（无陷阱），折叠无此顾虑",
         "差异源于任务书 AST 不含 Div/Mod"],
        ["i64 回绕语义下的折叠（wrap_i64）", "数学整数折叠（无回绕）",
         "已声明差异；i64 形式化列为展望"],
    ], widths=[6.2, 5.8, 5.0])
    para(doc, "里程碑 1 达成：优化通道的语义保持性由 Lean 内核完整校验的全称定理保证。", indent=True)

    heading(doc, "第七章 阶段小结", 1)
    para(doc, "本阶段实现了任务书要求的常量折叠与代数化简，并以「构造器辅助函数 + 任意操作数"
              "声音性引理 + 结构归纳」的三层结构完成 optimize_sound 的全称证明，同步给出布尔折叠"
              "的 eval/beval 保持性引理与无类型内核的范围说明。simp/rw/exact/split/induction 等"
              "策略在真实证明中的工程化用法得到完整演练。", indent=True)

    out = OUT / "编译原理阶段报告-阶段二-优化与等价性证明-刘澎.docx"
    doc.save(str(out))
    return out


# --------------------------------------------------------------------------- #
# 阶段三
# --------------------------------------------------------------------------- #
def build_stage3():
    doc = Document()
    sec = lean_sections("Stage3")
    cover(doc, "三", "控制流抽象与大步操作语义")

    heading(doc, "第一章 任务描述与目标", 1)
    para(doc, "本章任务对应课程任务书阶段三：定义包含赋值（Assign）、顺序执行（Seq）、条件分支"
              "（If-Then-Else）和循环（While）的语句 AST；使用状态单子（StateM）与异常单子"
              "（ExceptM）重构解释器，管理复杂的程序副作用与内存状态流转；使用 Lean 4 的归纳命题"
              "（Inductive Propositions）精确定义 While 语言的大步操作语义（Big-step Operational "
              "Semantics）。", indent=True)
    env_para(doc)

    heading(doc, "第二章 总体设计与设计决策", 1)
    heading(doc, "2.1 状态单子 × 异常单子", 2)
    para(doc, "内核定义 M α := Env → Except String (α × Env)：把「当前环境」作为线程状态、"
              "「运行时错误」作为异常通道，即异常单子 Except String 之上的状态单子，与 core 的 "
              "StateT Env (Except String) 同构。为保证证明能直接按定义展开（不依赖 core 单子引理名），"
              "自带十行实现：mpure/mbind/Mget/Mmodify/Mthrow 与 Monad 实例，并证明单子三律"
              "（左单位律 rfl 即得、结合律、右单位律）。", indent=True)
    heading(doc, "2.2 燃料制解释器", 2)
    para(doc, "While 循环可以无限执行，「直接对语句结构递归」的解释器在 Lean 中无法停机。"
              "解释器 runF : Nat → Stmt → M Unit 以燃料（剩余步数）为递归结构：每进入一层递归"
              "消耗 1，燃料耗尽返回异常。这不影响结论——可靠性方向只要语义推导存在，就存在足够"
              "燃料使解释器给出同样的终态（燃料单调性引理保证燃料可向上取整）；完备性方向解释器"
              "若在某个燃料量下正常返回，其轨迹恰好构造出语义推导。两方向合成后燃料只是实现细节。"
              "这与工程实现的 VM 步数上限（step_limit，默认 10,000,000）异曲同工。", indent=True)
    heading(doc, "2.3 大步操作语义", 2)
    para(doc, "以归纳命题 Eval : Stmt → Env → Env → Prop 精确刻画「语句 s 从状态 σ 一步推导到"
              "终止状态 σ'」，共七条规则：skip、赋值（右部先在旧状态求值再覆盖写入）、顺序"
              "（一条复合规则）、条件真/假两条、循环结束/迭代两条。", indent=True)

    heading(doc, "第三章 核心实现", 1)
    heading(doc, "3.1 语句 AST 与状态单子", 2)
    code_block(doc, sec["一、语句 AST"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["二、状态单子 × 异常单子"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.2 燃料制解释器", 2)
    code_block(doc, sec["三、燃料制解释器"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.3 大步操作语义", 2)
    code_block(doc, sec["四、大步操作语义（归纳命题）"].split("/-!", 1)[0].rstrip())

    heading(doc, "第四章 形式化验证", 1)
    heading(doc, "4.1 燃料单调性引理", 2)
    para(doc, "runF_mono：解释器若以燃料 n 正常终止，则以任意 m ≥ n 也正常终止且终态相同。"
              "按 n 归纳、对语句与状态全称化证明；While 情形中循环自身的归纳假设恰好覆盖"
              "「回到循环开头」的递归调用，这是燃料法可证性的关键。", indent=True)
    heading(doc, "4.2 可靠性与完备性（双向一致性）", 2)
    code_block(doc, sec["五、可靠性：语义推导 ⇒ 解释器终态"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["六、完备性：解释器终态 ⇒ 语义推导"].split("/-!", 1)[0].rstrip())
    para(doc, "interpreter_sound（任务书要求的方向）对 Eval 推导归纳：While 迭代情形中，循环体与"
              "「循环自身」的归纳假设分别给出体执行与剩余循环所需燃料，用 runF_mono 统一到同一个 "
              "max n₁ n₂ 后复合。runF_complete（完备性）对燃料 n 归纳：While 迭代情形把「体执行」"
              "与「剩余循环」两段推导用 eWhileIter 拼接。两者合成 eval_iff_runF：大步语义可推导 "
              "⟺ 存在燃料使解释器终止于同一终态。", indent=True)

    heading(doc, "第五章 运行验证", 1)
    eval_table(doc, [
        ["runF 20 demo []（x := 2; y := x*3; if y==6 …）", "[(\"x\", 2), (\"y\", 6)]",
         "赋值/顺序/条件复合执行正确"],
        ["runF 1 demo []", "error: 燃料耗尽", "燃料耗尽走异常通道（Except）"],
        ["runF 100 loop3 []（while i < 3 do i := i+1）", "[(\"i\", 3)]",
         "循环 3 次后正常退出"],
        ["two 程序的语义推导树", "Eval two [] [(\"i\", 1)] 编译期成立",
         "eSeq/eAssign 显式构造推导树"],
    ])
    para(doc, "双门禁状态（全程绿色）：", indent=True)
    gate_table(doc)

    heading(doc, "第六章 与现有工程实现的对照", 1)
    table(doc, ["工程实现（minilang/）", "形式化内核（lean/Stage3）", "关系"], [
        ["vm.py：字节码解释执行 + 步数上限 10,000,000",
         "runF：AST 直接解释 + 燃料参数", "燃料 ↔ 步数上限，同一防挂死思想"],
        ["短路求值（&&/|| 不求值未用侧）", "beval 急切求值",
         "内核表达式层无副作用无陷阱，两种求值对纯表达式结果一致；工程层短路是可观察行为"],
        ["sema.py 确定赋值 + 槽位复用", "putVar 原地覆盖 + 关联列表",
         "状态流转语义一致（读前必写）"],
        ["运行时陷阱（除零/溢出）走 Except 通道返回诊断",
         "Mthrow 异常通道 + Except String", "异常单子与工程诊断同构"],
        ["测试：21 个带期望结果的端到端用例", "双向一致性定理 + 推导树实例",
         "抽样 vs 全称，双载体互补"],
    ], widths=[6.0, 5.8, 5.2])

    heading(doc, "第七章 阶段小结", 1)
    para(doc, "本阶段将解释器从表达式层升级为图灵完备的 While 语言层：状态单子与异常单子管理"
              "状态流转，燃料法解决循环停机问题，归纳命题给出大步操作语义的精确定义，并完成"
              "双向一致性定理——解释器与语义互为充要条件。阶段四将以此为源语义，证明编译到"
              "栈式虚拟机的正确性。", indent=True)

    out = OUT / "编译原理阶段报告-阶段三-控制流与大步语义-刘澎.docx"
    doc.save(str(out))
    return out


# --------------------------------------------------------------------------- #
# 阶段四
# --------------------------------------------------------------------------- #
def build_stage4():
    doc = Document()
    sec = lean_sections("Stage4")
    cover(doc, "四", "目标机代码生成与端到端编译正确性证明（里程碑 2）")

    heading(doc, "第一章 任务描述与目标", 1)
    para(doc, "本章任务对应课程任务书阶段四（里程碑 2）：定义栈式虚拟机的指令集体系结构（ISA），"
              "包括 Push、Load、Store、BinOp、Jmp、JmpIfFalse 等指令；编写编译器后端主函数 "
              "compile : Stmt → List Instr；定义虚拟机的执行语义模型，并证明运行生成的机器码序列"
              "所产生的最终内存状态，与源程序通过操作语义推导出的状态严格一致。", indent=True)
    env_para(doc)

    heading(doc, "第二章 总体设计与设计决策", 1)
    heading(doc, "2.1 栈上值的 0/1 编码", 2)
    para(doc, "栈统一存放 Int，布尔按 0/1 编码（b2i/i2b）。这与 PLFA 的处理一致，使栈形状"
              "不变式成为纯整数推理，大幅缩短证明；工程实现保持类型标签并由验证器静态检查，"
              "属已声明的建模差异。", indent=True)
    heading(doc, "2.2 布尔/算术双编译器", 2)
    para(doc, "阶段一的求值约定（eval 把布尔节点映射为 0、beval 把算术节点映射为 false）在"
              "未定型 AST 上是全函数。为使两个求值器都得到全称的编译正确性，本模块提供两个"
              "编译函数：compE e 的代码栈顶结果恰为 eval e σ（赋值右部使用）；compB e 的代码"
              "栈顶结果恰为 b2i (beval e σ)（语句条件使用）。比较运算按 beval 的定义编译"
              "（操作数走 compE），逻辑运算递归用 compB；错域节点编译为对应域上的常量"
              "（算术域 0、布尔域 false），与求值约定严格一致。", indent=True)
    heading(doc, "2.3 相对跳转与自然数 pc", 2)
    para(doc, "jmp d 前跳 d 条、jmpBack d 回跳 d+1 条，pc 与位移全部使用自然数，避免有符号"
              "地址运算；取指通过 (code.drop pc).head? 定义，配合 (l₁ ++ l₂).drop i 型列表引理，"
              "所有取指在证明中可逐步规约。工程实现使用绝对字节偏移并由字节码验证器校验"
              "分支边界，两者在「跳转只落在指令边界」的语义上等价。", indent=True)
    heading(doc, "2.4 步数精确的执行函数", 2)
    para(doc, "组合式不变式要求「恰好执行 n 步后到达语句边界」，因此核心证明使用 vm_runN"
              "（步数不足则失败）；compile_correct 通过桥引理 vm_runN_run 过渡到「跑到 halt 为止」"
              "的 vm_run。循环的无限执行由存在量化的 n 吸收：语义推导有限，故所需步数有限。",
         indent=True)
    heading(doc, "2.5 组合式（APPEND 式）不变式", 2)
    para(doc, "对任意前后缀 pre/rest，存在 n 与边界位置 pc，使语句的机器码把 "
              "⟨pre.length, S, σ⟩ 恰好带到 ⟨pc, S, σ'⟩，且 pc = pre.length + (compS s).length、"
              "栈内容守恒。对 Eval 推导归纳；While 迭代情形用「循环自身」的归纳假设闭合回边——"
              "这正是相对跳转设计的收益所在。", indent=True)

    heading(doc, "第三章 核心实现", 1)
    heading(doc, "3.1 指令集与虚拟机语义", 2)
    code_block(doc, sec["一、指令集体系结构"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["二、虚拟机执行语义"].split("/-!", 1)[0].rstrip())
    heading(doc, "3.2 编译器", 2)
    code_block(doc, sec["五、编译器：表达式与条件"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["六、编译器：语句"].split("/-!", 1)[0].rstrip())

    heading(doc, "第四章 形式化验证", 1)
    heading(doc, "4.1 取指与步数桥引理", 2)
    code_block(doc, sec["三、取指与步数的桥引理"].split("/-!", 1)[0].rstrip())
    heading(doc, "4.2 单步执行计算引理", 2)
    para(doc, "九类指令各给一条「一步执行」引理（step_push_at/step_load_at/step_store_at/"
              "step_binop_at/step_bnot_at/step_jmp_at/step_jmpIfFalse_true_at/"
              "step_jmpIfFalse_false_at/step_jmpBack_at）：给定边界 pc = pre.length + A.length 与"
              "栈形状，一步执行的结果由 vm_runN/vm_step 定义展开 + 取指引理直接计算。", indent=True)
    heading(doc, "4.3 表达式与条件编译正确性", 2)
    para(doc, "compE_correct / compB_correct：对 e 结构归纳。复合情形用三态桥引理 vm_runN_trans"
              "把「左子式 n₁ 步 → 右子式 n₂ 步 → 运算 1 步」串成总步数，边界 pc 以存在量化的"
              "形式携带并用 omega 完成长度算术；and/not 情形用 i2b_b2i 完成 0/1 编码往返。", indent=True)
    heading(doc, "4.4 组合式不变式与终极定理", 2)
    code_block(doc, sec["四、单步执行计算引理"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["六、编译器：语句"].split("/-!", 1)[0].rstrip())
    code_block(doc, sec["七、终极定理：编译正确性"].split("/-!", 1)[0].rstrip())
    para(doc, "compS_correct 的七个情形分别对应七条语义规则：赋值情形串「右部编译 + store 一步」；"
              "顺序情形串两段子推导；条件真/假情形按 beval c σ 的真假走不同跳转分支，跳转目标"
              "由编译期算出的相对位移精确命中 then/else/出口边界；While 结束情形一步跳到出口；"
              "While 迭代情形最关键——体执行后 jmpBack 回跳，其落点 pc₃ − (d+1) = pre.length 由"
              "位移算术的 omega 证明，随后「循环自身」的归纳假设（ihW）在同一段代码上继续执行，"
              "完成回边闭合。compile_correct 以 rest := [halt]、pre := [] 实例化组合式不变式，"
              "边界处下一条指令恰为 halt（取指引理），执行即停机，再由 vm_runN_run 过渡到 vm_run。",
         indent=True)

    heading(doc, "第五章 运行验证", 1)
    eval_table(doc, [
        ["(compS prog).length（i := 0; while i < 3 do i := i+1）", "11",
         "编译产物为 11 条指令，含 1 条 jmpBack 回边"],
        ["compile_correct _ _ _ eval_prog（vm_prog 定理）",
         "∃ n, vm_run … = some ⟨11, [], [(\"i\", 3)]⟩ 编译期成立",
         "任务书终极验证的机器可检验实例：VM 终态与语义推导严格一致"],
    ])
    para(doc, "其中 eval_prog 是示例程序的大步语义推导树（eSeq/eWhileIter/eAssign/eWhileEnd "
              "显式构造，循环条件 0<3、1<3、2<3 为真、3<3 为假均由 rfl 判定），vm_prog 由 "
              "compile_correct 直接实例化——即「运行编译产物所得最终内存状态与源程序操作语义"
              "推导的状态严格一致」在具体程序上被 Lean 内核完整校验。", indent=True)
    para(doc, "双门禁状态（全程绿色）：", indent=True)
    gate_table(doc)

    heading(doc, "第六章 与现有工程实现的对照", 1)
    table(doc, ["工程实现（minilang/）", "形式化内核（lean/Stage4）", "关系"], [
        ["Op 枚举：CONST/LOAD_LOCAL/STORE_LOCAL/ADD…/JUMP/JUMP_IF_FALSE/RETURN",
         "Instr：push/load/store/binop/jmp/jmpIfFalse/jmpBack/halt",
         "任务书 ISA 逐一对应；内核无 CALL/PRINT（任务书未要求，列展望）"],
        ["字节码分支为绝对字节偏移，验证器抽象解释校验边界",
         "相对位移 + Nat pc，跳转正确性由 compile_correct 全称保证",
         "寻址方式不同，语义等价"],
        ["栈式 VM：操作数栈 + 调用帧 + 递归", "栈式 VM：操作数栈 + Nat pc（无函数调用层）",
         "任务书范围为单函数语句层，函数调用列展望"],
        ["字节码验证器：抽象解释拒绝非法栈高/类型/分支",
         "栈形状守恒不变式内嵌于组合式定理", "验证器的一次性检查 vs 逐语句全称不变式"],
        ["差分测试：优化/未优化输出一致", "编译正确性定理：源语义 ⟺ 目标机终态",
         "里程碑 2 达成：端到端正确性由内核校验"],
    ], widths=[6.2, 5.8, 5.0])
    para(doc, "里程碑 2 达成：编译器安全性的终极验证完成——compile_correct 保证对任意程序与"
              "任意起始环境，编译产物的执行终态与源程序操作语义的推导终态严格一致。", indent=True)

    heading(doc, "第七章 阶段小结", 1)
    para(doc, "本阶段实现了栈式虚拟机的指令集、执行语义与编译器后端，并以组合式不变式完成"
              "端到端编译正确性证明。技术难点集中在三处：布尔/算术双编译器使未定型 AST 上的"
              "两个求值器都获得全称定理；相对跳转与自然数 pc 使取指规约摆脱有符号地址运算；"
              "步数精确执行 + 存量化 pc 使循环回边的归纳闭合成为纯句法推理。至此四阶段全部完成，"
              "Python 工程零修改、89 项回归全程绿色，双载体（工程实现 + 形式化内核）互补成型。",
         indent=True)

    out = OUT / "编译原理阶段报告-阶段四-代码生成与编译正确性-刘澎.docx"
    doc.save(str(out))
    return out


def main():
    os.chdir(str(ROOT))
    outs = [build_stage1(), build_stage2(), build_stage3(), build_stage4()]
    for o in outs:
        print("wrote", o)


if __name__ == "__main__":
    main()

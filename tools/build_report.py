"""Build the MiniLang experiment report from the course template.

The template document is copied first and then edited in place so that all of
the original styles, fonts, page setup, section breaks and footer numbering are
preserved. Template placeholders are located by position and verified by text;
the script aborts on any mismatch so a silent corruption is impossible.
"""
from __future__ import annotations

import copy
import io
import shutil
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TEMPLATE = Path(r"D:\APP\聊天记录\xwechat_files\wxid_fjn2svzm4qdr22_8b2c\msg\file\2026-11\编译原理实验报告.docx")
OUTPUT = Path("编译原理实验报告-MiniLang-刘澎.docx")

FIG = Path("tools/figures")
SHOTS = Path("tools/shots")

SONG = "宋体"
CONSOLAS = "Consolas"
BODY_PT = 12
TABLE_PT = 10.5
CODE_PT = 9

DOC = None  # set in main()


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def iter_blocks(doc):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def _el(obj):
    if isinstance(obj, Paragraph):
        return obj._p
    if isinstance(obj, Table):
        return obj._tbl
    if isinstance(obj, Table._tbl.__class__):
        return obj
    if hasattr(obj, "_p"):
        return obj._p
    if hasattr(obj, "_tbl"):
        return obj._tbl
    return obj


def set_run_font(run, size=BODY_PT, mono=False, bold=None, underline=None, italic=False):
    run.font.size = Pt(size)
    run.font.name = CONSOLAS if mono else SONG
    run.font.italic = italic
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = rPr.makeelement(qn("w:rFonts"), {})
        rPr.insert(0, rFonts)
    for attr in ("w:hint", "w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        value = "eastAsia" if attr == "w:hint" else (CONSOLAS if mono else SONG)
        if attr == "w:eastAsia":
            value = SONG
        rFonts.set(qn(attr), value)
    if bold is not None:
        run.font.bold = bold
    if underline is not None:
        run.font.underline = underline


def format_para(para, *, align=None, space_before=None, space_after=None,
                line_spacing=None, left_indent=None, first_line_chars=None):
    pf = para.paragraph_format
    if align is not None:
        para.alignment = align
    if space_before is not None:
        pf.space_before = Pt(space_before)
    if space_after is not None:
        pf.space_after = Pt(space_after)
    if line_spacing is not None:
        pf.line_spacing = line_spacing
    if left_indent is not None:
        pf.left_indent = Cm(left_indent)
    if first_line_chars is not None:
        pPr = para._p.get_or_add_pPr()
        ind = pPr.find(qn("w:ind"))
        if ind is None:
            ind = pPr.makeelement(qn("w:ind"), {})
            pPr.append(ind)
        ind.set(qn("w:firstLineChars"), str(int(first_line_chars * 100)))
        ind.set(qn("w:firstLine"), str(int(first_line_chars * BODY_PT * 20)))


def body_format(para):
    format_para(para, space_before=0, space_after=0, line_spacing=1.5)
    return para


def set_para_text(para, text, *, size=BODY_PT, mono=False, bold=None, underline=None):
    runs = para.runs
    if not runs:
        runs = [para.add_run()]
    first = runs[0]
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)
    first.text = text
    set_run_font(first, size=size, mono=mono, bold=bold, underline=underline)
    return para


def add_para_after(anchor, text="", *, template=None, style=None, size=BODY_PT,
                   mono=False, bold=None, align=None, space_before=None,
                   space_after=None, line_spacing=None, left_indent=None,
                   first_line_chars=None):
    """Insert a paragraph right after `anchor` and return it."""
    anchor_el = _el(anchor)
    if template is not None:
        new_p = copy.deepcopy(_el(template))
        for child in list(new_p):
            if child.tag in (qn("w:r"), qn("w:hyperlink"),
                             qn("w:bookmarkStart"), qn("w:bookmarkEnd")):
                new_p.remove(child)
        anchor_el.addnext(new_p)
        para = Paragraph(new_p, DOC)
        if style is not None:
            para.style = style
    else:
        para = DOC.add_paragraph(style=style)
        anchor_el.addnext(para._p)
    format_para(para, align=align, space_before=space_before, space_after=space_after,
                line_spacing=line_spacing, left_indent=left_indent,
                first_line_chars=first_line_chars)
    run = para.add_run(text)
    set_run_font(run, size=size, mono=mono, bold=bold)
    return para


def add_body_after(anchor, text):
    return add_para_after(anchor, text, space_before=0, space_after=0, line_spacing=1.5)


def add_code_block(anchor, lines, *, size=CODE_PT):
    """Insert a monospace code block, one paragraph per line; returns last paragraph."""
    last = anchor
    for line in lines:
        last = add_para_after(last, line, size=size, mono=True, space_before=0,
                              space_after=0, line_spacing=1.05, left_indent=0.4)
    return last


def add_caption(anchor, text):
    return add_para_after(anchor, text, size=TABLE_PT, align=WD_ALIGN_PARAGRAPH.CENTER,
                          space_before=4, space_after=8, line_spacing=1.0)


def add_image(anchor, path, width_cm, caption=None):
    para = add_para_after(anchor, "", align=WD_ALIGN_PARAGRAPH.CENTER,
                          space_before=6, space_after=3, line_spacing=1.0)
    para.add_run().add_picture(str(path), width=Cm(width_cm))
    return add_caption(para, caption) if caption else para


def delete_element(element):
    el = _el(element)
    el.getparent().remove(el)


def set_cell_frame(table, *, borders=True):
    if borders:
        table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER


def set_table_widths(table, widths_cm):
    table.autofit = False
    for column, width in zip(table.columns, widths_cm):
        column.width = Cm(width)
        for cell in column.cells:
            cell.width = Cm(width)


def repeat_header(table):
    tr = table.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    trPr.append(trPr.makeelement(qn("w:tblHeader"), {}))
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(trPr.makeelement(qn("w:cantSplit"), {}))


def clear_cell(cell):
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    first = cell.paragraphs[0]
    for run in list(first.runs):
        run._r.getparent().remove(run._r)
    return first


def add_cell_para(cell, anchor_el, text):
    para = cell.add_paragraph()
    anchor_el.addnext(para._p)
    para.add_run(text)
    return para


def fill_cell(cell, lines, *, size=TABLE_PT, mono=False, bold=False, align=None,
              line_spacing=1.0, space=0):
    if isinstance(lines, str):
        lines = [lines]
    first = clear_cell(cell)
    first.alignment = align if align is not None else WD_ALIGN_PARAGRAPH.LEFT
    format_para(first, space_before=space, space_after=space, line_spacing=line_spacing)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    run = first.add_run(lines[0] if lines else "")
    set_run_font(run, size=size, mono=mono, bold=bold)
    anchor_el = first._p
    for line in lines[1:]:
        para = add_cell_para(cell, anchor_el, line)
        para.alignment = first.alignment
        format_para(para, space_before=space, space_after=space, line_spacing=line_spacing)
        set_run_font(para.runs[0], size=size, mono=mono, bold=bold)
        anchor_el = para._p
    return cell


def fill_image_cell(cell, path, width_cm):
    first = clear_cell(cell)
    first.alignment = WD_ALIGN_PARAGRAPH.CENTER
    format_para(first, space_before=3, space_after=3, line_spacing=1.0)
    first.add_run().add_picture(str(path), width=Cm(width_cm))
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def add_table_row(table, values, *, size=CODE_PT, mono=False, bold=False):
    row = table.add_row()
    for cell, value in zip(row.cells, values):
        fill_cell(cell, value, size=size, mono=mono, bold=bold)
    return row


def new_table_after(anchor, rows, cols, widths_cm):
    table = DOC.add_table(rows=rows, cols=cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _el(anchor).addnext(table._tbl)
    set_table_widths(table, widths_cm)
    return table


def require(condition, message):
    if not condition:
        raise SystemExit("template mismatch: " + message)


# --------------------------------------------------------------------------- #
# document build
# --------------------------------------------------------------------------- #
def main():
    global DOC
    shutil.copyfile(TEMPLATE, OUTPUT)
    DOC = Document(OUTPUT)

    blocks = list(iter_blocks(DOC))
    print(f"template blocks: {len(blocks)}")
    require(len(blocks) == 84, f"expected 84 blocks, got {len(blocks)}")

    def para(index):
        block = blocks[index]
        require(isinstance(block, Paragraph), f"block {index} is not a paragraph")
        return block

    def table(index):
        block = blocks[index]
        require(isinstance(block, Table), f"block {index} is not a table")
        return block

    # sanity check a few anchors so that a different template cannot be edited silently
    require(para(13).text.startswith("第一章"), "第一章 heading moved")
    require(para(15).text.startswith("本实验以编译原理"), "1.1 intro moved")
    require(para(16).text.startswith("填写提示"), "1.1 hint moved")
    require(para(70).text.startswith("填写提示"), "5.4 hint moved")
    require(para(83).text.startswith("填写提示"), "appendix hint moved")

    p_cover_college = para(6)
    p_cover_major = para(7)
    p_cover_name = para(8)
    p_cover_teacher = para(9)
    p_cover_date = para(10)
    p_1_1_intro = para(15)
    p_1_1_hint = para(16)
    p_1_2_intro = para(18)
    t_scope = table(19)
    t_functional = table(23)
    p_2_2 = para(26)
    t_io = table(28)
    p_3_1 = para(32)
    t_arch = table(33)
    t_modules = table(36)
    p_3_3_hint = para(39)
    p_4_1 = para(42)
    t_lexer_code = table(43)
    p_4_2 = para(46)
    t_grammar = table(47)
    p_4_3 = para(50)
    p_4_4 = para(52)
    t_codegen = table(53)
    t_errors = table(56)
    p_5_1 = para(60)
    t_testcases = table(62)
    t_shot1 = table(65)
    t_shot2 = table(67)
    p_5_4 = para(70)
    p_6_1 = para(73)
    t_problems = table(75)
    p_6_3 = para(78)
    p_appendix = para(81)
    p_appendix_old = para(82)
    p_appendix_hint = para(83)

    # ================================================================== #
    # 封面
    # ================================================================== #
    set_para_text(p_cover_college, "学          院：")
    set_para_text(p_cover_major, "专 业 班 级：软件工程  软件 z2402")
    set_para_text(p_cover_name, "姓          名：刘  澎")
    set_para_text(p_cover_teacher, "指 导 教 师：")
    set_para_text(p_cover_date, "完 成 日 期：　 2026 年  11 月")
    student_no = add_para_after(p_cover_college, "", template=p_cover_college)
    set_para_text(student_no, "学          号：2411310217")

    # ================================================================== #
    # 1.1
    # ================================================================== #
    set_para_text(p_1_1_intro, (
        "本实验以编译原理课程的基本理论为基础，设计并实现了一门名为 MiniLang 的小型静态类型编程语言，"
        "以及与之配套的完整编译流水线：词法分析、语法分析、静态语义分析、三地址码中间表示与控制流图、"
        "数据流分析与优化、栈式字节码汇编、字节码验证器和虚拟机。MiniLang 采用类 C 的表面语法，"
        "支持 int / bool / string / void 四种类型、函数与递归、词法块与变量遮蔽、if/else、while、"
        "算术与比较运算、短路逻辑以及内建 print；编译产物是自定义的 MLBC 字节码容器，"
        "由项目自带的栈式虚拟机执行。"
    ))
    body_format(p_1_1_intro)
    set_para_text(p_1_1_hint, (
        "实验的总体目标是把“源程序文本 → 记号流 → 语法树 → 类型化程序 → 三地址码 / 控制流图 → 字节码 → "
        "运行结果”这条链路完整走通，并让每个阶段的输入输出契约清晰、产物可观察。具体目标包括四个方面。"
    ))
    body_format(p_1_1_hint)
    goals = [
        ("（1）完整实现编译流水线。",
         "从手写词法分析器开始，逐阶段实现语法分析、语义分析、中间表示、优化、字节码汇编、验证器与虚拟机，"
         "而不是借助解析器生成器或现成的中间表示库，从而把课堂上的文法分析、符号表、类型检查、"
         "数据流方程与栈式代码生成真正落到可运行的代码上。"),
        ("（2）把语言语义的边界定义清楚。",
         "MiniLang 不做隐式转换，条件表达式必须是 bool；局部变量读前必须已赋值（确定赋值分析）；"
         "非 void 函数的每条可达路径都必须返回；整数是有符号 64 位，溢出按 2^64 回绕，除法向零截断，"
         "除零与 INT64_MIN / -1 是运行时陷阱，而 INT64_MIN % -1 规定为 0。这些规则消除了 C 语言中的"
         "“未定义行为”，正是有了确定的语义，常量折叠、常量传播等优化才能与虚拟机执行结果严格对照。"),
        ("（3）让每个阶段的产物可观察、可测试。",
         "编译器提供 --dump-ast、--dump-ir、--dump-bytecode 三个转储开关，可以逐阶段查看语法树、"
         "TAC / CFG 与字节码十六进制；同时以“优化模式与 --no-opt 模式的输出和退出值逐字一致”作为"
         "优化器的核心验收手段（差分测试），并以 21 个带期望结果的用例、89 项 Python 回归测试和"
         "13 项前端测试固定行为。"),
        ("（4）提供本机图形工作台。",
         "在编译器之上实现一个只监听 127.0.0.1 的中文工作台：CodeMirror 编辑器、示例载入、检查与运行、"
         "诊断列表（带稳定错误码与行列位置、可点击跳转）、AST / IR / 字节码三个产物标签以及 .mlbc 下载，"
         "把编译器变成可交互的演示工具。"),
    ]
    anchor = p_1_1_hint
    for title, text in goals:
        anchor = add_body_after(anchor, title + text)
    add_body_after(anchor, (
        "实现语言为 Python 3.12（仅使用标准库），编译器与虚拟机核心代码约 2.2k 行（含命令行与 Web 服务约 2.6k 行）；"
        "仓库另有 21 个可直接执行的测试用例、89 项 Python 单元测试、13 项前端测试和两个示例程序。"
        "本报告的全部内容与数据均取自仓库中的实际实现和实际运行结果。"
    ))

    # ================================================================== #
    # 1.2
    # ================================================================== #
    set_para_text(p_1_2_intro, (
        "输入：符合 MiniLang v1 语法规则的源代码文件（.ml，UTF-8 编码）或编辑器中的文本。"
        "输出：带源码位置跨度的词法记号序列、抽象语法树、带稳定错误码的诊断信息、三地址码与控制流图、"
        "可写出为文件的 MLBC 字节码容器，以及程序的运行输出、运行时诊断和退出值（main 的返回值）。"
    ))
    body_format(p_1_2_intro)
    scope_rows = [
        ("开发语言",
         "Python 3.12.4：编译器、虚拟机、命令行与本机 HTTP 服务仅使用标准库；图形工作台前端为 "
         "TypeScript 5.9 + React 19 + Vite 7.3，构建产物随 Python 包发布，运行时不需要 Node.js。"),
        ("运行平台",
         "实测 Windows 11（10.0.26100）+ Python 3.12.4；纯标准库实现且服务只绑定回环地址，"
         "可移植到 Linux / macOS。"),
        ("开发工具",
         "命令行与编辑器；unittest（89 项）、Vitest + Testing Library（13 项）、批量用例执行器 "
         "testcases/run_cases.py（21 项）；Git 版本管理。无第三方 Python 运行时依赖。"),
        ("支持特性",
         "int / bool / string / void 四种类型；函数、递归、前向调用与互递归；词法块与变量遮蔽；"
         "if / else、while；算术、比较与短路逻辑运算；内建 print；确定赋值与返回路径检查；"
         "TAC / CFG、常量传播与常量折叠、块内 CSE、死代码消除、CFG 清理；字节码验证与栈式虚拟机。"),
        ("最终产出",
         "minilang/ 编译器源码约 2.6k 行；21 个测试用例与批量执行器；89 项 Python 回归测试与 "
         "13 项前端测试；2 个示例程序；本机图形工作台；技术规格与交接文档；本实验报告。"),
    ]
    for row, values in zip(t_scope.rows[1:], scope_rows):
        fill_cell(row.cells[0], values[0], bold=True)
        fill_cell(row.cells[1], values[1])
    set_table_widths(t_scope, [3.0, 13.4])
    repeat_header(t_scope)

    # ================================================================== #
    # 2.1
    # ================================================================== #
    functional_rows = [
        ("输入与预处理", "读取源文件；处理空白字符及注释",
         "已实现：源文件按 UTF-8 读入，空白与注释忽略；支持 // 行注释与 /* */ 块注释，"
         "未闭合块注释报 E_UNTERMINATED_COMMENT。"),
        ("词法分析", "识别标识符、关键字、常量及运算符",
         "已实现（lexer.py）：35 种记号、十进制 64 位整数字面量、字符串 5 种转义；非法转义、未闭合字符串、"
         "非法字符、非法 Unicode 标量与字面量越界均有稳定诊断。"),
        ("语法分析", "判断语句结构是否合法并构建语法表示",
         "已实现（parser.py）：声明与语句用递归下降、表达式用 Pratt 解析；构造不可变 AST；出错报 "
         "E_PARSE_EXPECTED，并在分号、右花括号或下一个顶层函数处恢复。"),
        ("语义分析", "进行符号表管理、类型 / 声明检查",
         "已实现（sema.py）：两遍分析、嵌套作用域与遮蔽、槽位分配、无隐式转换的类型检查、确定赋值、"
         "返回路径与常量可达性；共 17 个稳定诊断码。"),
        ("代码生成", "生成三地址码 / 目标代码",
         "已实现（lowering.py、optimize.py、bytecode.py）：TAC 与每函数 CFG、常量传播与折叠、块内 CSE、"
         "死代码消除、CFG 清理，最终汇编为栈式 MLBC v1 字节码。"),
        ("错误处理", "输出错误类别、位置及提示信息",
         "已实现（diagnostics.py）：Diagnostic(severity, code, message, span, filename)，CLI 输出 "
         "file:line:col: error: CODE: message；运行时诊断带函数名与字节码偏移。"),
    ]
    for row, values in zip(t_functional.rows[1:], functional_rows):
        fill_cell(row.cells[0], values[0], bold=True)
        fill_cell(row.cells[1], values[1])
        fill_cell(row.cells[2], values[2])
    set_table_widths(t_functional, [2.8, 5.6, 8.0])
    repeat_header(t_functional)

    # ================================================================== #
    # 2.2
    # ================================================================== #
    set_para_text(p_2_2, (
        "正确性：21 个测试用例在优化模式与 --no-opt 模式下的标准输出、退出值与运行时陷阱码必须逐字一致；"
        "89 项 Python 回归测试覆盖词法、语法、语义、数据流、优化、字节码序列化与验证、虚拟机、CLI 与 Web API，"
        "全部通过；语义边界（回绕、截断除法、余数符号、陷阱）在两种模式下表现一致。"
    ))
    body_format(p_2_2)
    nfr = [
        ("可维护性：",
         "每个阶段实现为纯函数，阶段之间只通过不可变的 dataclass 传递数据（语义阶段附加的信息放在只读侧表里），"
         "任何阶段都不直接打印，诊断与产物全部通过返回值传出；单个模块最大 675 行，职责边界清晰。"),
        ("可测试性与确定性：",
         "同一源码编译出的字节码是确定的（优化器使用稳定块序与有界固定点迭代，不收敛时显式报错而不是近似），"
         "因此可以做逐字节比较；文本转储格式固定，便于回归测试。"),
        ("性能与资源：",
         "编译与执行都是毫秒级；虚拟机默认指令步数上限为 1000 万步，超限返回结构化诊断 E_STEP_LIMIT，"
         "避免死循环拖挂宿主进程；常量池、函数表、参数、槽位与代码长度都有格式上限并在编码前检查，绝不截断。"),
        ("安全性：",
         "图形工作台的服务只监听 127.0.0.1，请求体上限 2 MiB，JSON 字段严格校验，静态资源路径做目录穿越防护；"
         "字节码在虚拟机执行前先经验证器做结构解码与类型化抽象解释，损坏的容器被拒绝而不是在 VM 里崩溃。"),
        ("易用性：",
         "命令行提供 check / compile / run / ui 四个子命令以及 --no-opt、--dump-ast、--dump-ir、"
         "--dump-bytecode 选项；诊断统一为“文件:行:列: 级别: 错误码: 说明”的形式，"
         "工作台里的诊断可以点击跳转到源码位置。"),
    ]
    anchor = p_2_2
    for title, text in nfr:
        anchor = add_body_after(anchor, title + text)

    # ================================================================== #
    # 2.3
    # ================================================================== #
    factorial_source = Path("examples/factorial.ml").read_text(encoding="utf-8").splitlines()
    fill_cell(t_io.rows[0].cells[0], [
        "源程序（examples/factorial.ml）：",
        *factorial_source,
        "",
        "命令行：python -m minilang.cli run examples/factorial.ml",
        "标准输出：720",
        "退出值：0（main 返回 0）",
    ], size=8.5, mono=True)
    set_table_widths(t_io, [15.8])

    # ================================================================== #
    # 3.1
    # ================================================================== #
    set_para_text(p_3_1, (
        "编译器采用分阶段的模块化结构，每个阶段都是纯函数：输入是不可变对象，输出是带诊断的新对象。"
        "源程序首先由词法分析器扫描为带位置跨度的 Token 序列；语法分析器用递归下降加 Pratt 解析构造不可变 AST；"
        "语义分析器分两遍处理——先收集全部函数签名（支持前向调用与互递归），再逐函数做作用域、类型、"
        "槽位分配、确定赋值与返回路径检查——产出带槽位类型表和只读符号侧表的 TypedProgram；"
        "降级阶段把类型化 AST 转成带类型虚拟寄存器的三地址码，并为每个函数构建显式控制流图；"
        "优化器在 CFG 上做常量传播、常量折叠、块内公共子表达式消除、死代码消除与不可达块清理；"
        "字节码汇编器把优化后的 ModuleIR 汇编为栈式字节码；验证器在执行前用抽象解释检查栈高度、精确类型、"
        "分支目标、槽位初始化与调用签名；最后由虚拟机逐条解释执行。"
    ))
    body_format(p_3_1)
    anchor = add_body_after(p_3_1, (
        "任一阶段出现 error 即中止后续阶段（已完成的产物保留在 CompilationResult 里，便于工具查看），"
        "warning 不阻断；诊断按源码顺序累积，并带有稳定错误码与行、列区间。整体结构如图 3-1 所示。"
    ))
    fill_image_cell(t_arch.rows[0].cells[0], FIG / "fig_pipeline.png", 14.4)
    set_table_widths(t_arch, [15.8])
    add_caption(t_arch, "图 3-1  MiniLang 编译器的总体架构与处理流程")

    # ================================================================== #
    # 3.2
    # ================================================================== #
    module_rows = [
        ("词法分析器", "源码字符串、文件名", "LexResult(tokens, diagnostics)"),
        ("语法分析器", "Token 元组", "ParseResult(Program | None, diagnostics)"),
        ("语义分析器", "Program、SourceMap", "SemanticResult(TypedProgram, diagnostics)"),
        ("TAC / CFG 降级", "TypedProgram", "ModuleIR（每函数一张 CFG）"),
        ("CFG 校验与转储", "ModuleIR", "校验异常 / 固定格式的文本转储"),
        ("优化器", "ModuleIR", "优化后的新 ModuleIR（输入不变）"),
        ("字节码汇编器", "ModuleIR", "BytecodeProgram（栈式 v1）"),
        ("序列化 / 反序列化", "BytecodeProgram / bytes", "MLBC 容器字节 / BytecodeProgram"),
        ("字节码验证器", "BytecodeProgram", "VerificationResult(valid, errors, max_stacks)"),
        ("虚拟机", "BytecodeProgram", "RunResult(exit_code, output, runtime_diagnostic)"),
        ("API / CLI / Web", "源程序、命令行参数、HTTP JSON", "CompilationResult / 退出码 / JSON DTO"),
    ]
    for _ in range(len(module_rows) - (len(t_modules.rows) - 1)):
        add_table_row(t_modules, ["", "", ""])
    for row, values in zip(t_modules.rows[1:], module_rows):
        fill_cell(row.cells[0], values[0], bold=True)
        fill_cell(row.cells[1], values[1], mono=True, size=9.5)
        fill_cell(row.cells[2], values[2], mono=True, size=9.5)
    set_table_widths(t_modules, [3.4, 4.6, 8.4])
    repeat_header(t_modules)

    # ================================================================== #
    # 3.3
    # ================================================================== #
    set_para_text(p_3_3_hint, (
        "各阶段之间只通过不可变数据类（frozen dataclass，带 slots）传递数据，语义阶段推断出的类型与符号绑定"
        "放在只读侧表（MappingProxyType）中，而不是回写语法树。主要数据结构如下。"
    ))
    body_format(p_3_3_hint)
    structs = [
        ("位置与诊断。",
         "Span(start_offset, end_offset, start_line, start_column, end_line, end_column)，offset 从 0 开始、"
         "行列从 1 开始，列按 Unicode 码点计数；Diagnostic(severity, code, message, span, notes, filename)，"
         "字符串形式为“文件:行:列: 级别: 错误码: 说明”。"),
        ("记号。",
         "TokenKind 共 35 种（含 EOF）；Token(kind, lexeme, value, span)，其中 lexeme 是原始文本，"
         "value 是整数 / 字符串 / 标识符名。关键字用 dict 查表，未命中的标识符统一为 IDENT。"),
        ("语法树。",
         "语句节点包括 Block、VarDecl、ExprStmt、IfStmt、WhileStmt、ReturnStmt、EmptyStmt；表达式节点包括 "
         "IntLiteral、BoolLiteral、StringLiteral、NameExpr、UnaryExpr、BinaryExpr、AssignExpr、CallExpr；"
         "Program 与 FunctionDecl 位于顶层。每个节点都带 span，IntLiteral 额外保留 parenthesized 标记，"
         "用于区分 -2^63 与 -(2^63)。"),
        ("符号与类型。",
         "Type 是 int / bool / string / void 的枚举；Symbol(id, name, type, kind, slot, span) 描述局部变量与参数；"
         "FunctionSymbol(name, param_types, return_type, function_index, span) 描述函数；"
         "TypedProgram(functions, function_table, source_map, expression_types, resolved_symbols) "
         "是语义分析的产物，后两项是以节点 id 为键的只读映射。"),
        ("中间表示。",
         "Instruction(op, dest, args, type, span) 与 Terminator(op, args, span) 组成 "
         "BasicBlock(id, instructions, terminator, predecessors, successors)；"
         "FunctionIR(function_index, name, return_type, param_types, slot_types, blocks, entry, exit, "
         "register_types)；ModuleIR(functions) 是优化与汇编的输入。"),
        ("字节码模型。",
         "Constant(type, value)、BytecodeFunction(name, return_type, param_types, local_slot_types, code, "
         "max_operand_stack)、BytecodeProgram(constants, functions, version=1)；内存模型与磁盘格式一一对应，"
         "序列化是纯转换。"),
        ("运行期。",
         "帧 _Frame(function, ip, base, locals)；RuntimeDiagnostic(code, message, function, offset, "
         "source_location, source_location_available)；RunResult(exit_code, output, runtime_diagnostic)。"),
    ]
    anchor = p_3_3_hint
    for title, text in structs:
        anchor = add_body_after(anchor, title + text)

    # ================================================================== #
    # 4.1
    # ================================================================== #
    set_para_text(p_4_1, (
        "词法分析器没有使用表驱动的自动机生成器，而是一个手写的逐字符扫描器：用 i、line、col 三个游标维护位置，"
        "advance() 每消费一个字符就同步更新行列（换行则行号加一、列号归位），所有记号都带从起点到当前位置的 Span。"
        "扫描采用“最长匹配、先长后短”的策略：先尝试两字符运算符（== != <= >= && ||），再尝试单字符运算符与分隔符；"
        "标识符按 [A-Za-z_][A-Za-z0-9_]* 扫描后查关键字表，只有真正不是关键字的才生成 IDENT。"
        "关键字为 int、bool、string、void、true、false、if、else、while、return 共 10 个保留字；"
        "print 不是关键字，它在语法上是普通调用，由语义阶段做特殊检查。"
    ))
    body_format(p_4_1)
    anchor = add_body_after(p_4_1, (
        "整数字面量只支持十进制。为避免把超长数字串转成大整数，扫描器先把前导零去掉，再把十进制字符串与"
        "“9223372036854775808”按长度和字典序比较来判定是否落在有符号 64 位正数范围内，越界时记 E_INT_RANGE "
        "并把值置 0 继续扫描；这样 2^63 这个候选字面量可以被词法层接受，交由语义层只在“一元负号的直接操作数”"
        "位置认可为 INT64_MIN。字符串字面量在双引号内逐字符读取，支持反斜杠、双引号、换行、回车、制表符五种转义，"
        "其余转义报 E_INVALID_ESCAPE；遇到换行或文件结束仍未闭合报 E_UNTERMINATED_STRING；"
        "内容若是孤立代理项（非 Unicode 标量）报 E_INVALID_STRING；其他无法识别的字符报 E_INVALID_CHAR。"
        "注释有 // 行注释与 /* */ 块注释两种，块注释不支持嵌套，未闭合报 E_UNTERMINATED_COMMENT。"
    ))
    delete_element(t_lexer_code)
    lexer_lines = [
        "# minilang/lexer.py —— 扫描主循环（节选）",
        "while i < n:",
        "    ch = source[i]",
        "    if ch.isspace(): advance(); continue",
        "    a, l, c = i, line, col",
        "    if source.startswith(\"//\", i):",
        "        while i < n and source[i] != \"\\n\": advance()",
        "        continue",
        "    if source.startswith(\"/*\", i):",
        "        advance(); advance()",
        "        while i < n and not source.startswith(\"*/\", i): advance()",
        "        if i == n: errors.append(Diagnostic(\"error\", \"E_UNTERMINATED_COMMENT\", ...))",
        "        else: advance(); advance()",
        "        continue",
        "    if ch.isascii() and (ch.isalpha() or ch == \"_\"):",
        "        advance()",
        "        while i < n and source[i].isascii() and (source[i].isalnum() or source[i] == \"_\"): advance()",
        "        text = source[a:i]",
        "        emit(KEYWORDS.get(text, K.IDENT), a, l, c, text if text not in KEYWORDS else None)",
        "        continue",
        "    if ch.isdigit() and ch.isascii():",
        "        advance()",
        "        while i < n and source[i].isdigit() and source[i].isascii(): advance()",
        "        digits = source[a:i].lstrip(\"0\") or \"0\"",
        "        limit = str(I64_LITERAL_MAX)            # \"9223372036854775808\"",
        "        if len(digits) > len(limit) or (len(digits) == len(limit) and digits > limit):",
        "            value = 0; errors.append(Diagnostic(\"error\", \"E_INT_RANGE\", ...))",
        "        else: value = int(digits)",
        "        emit(K.INT_LITERAL, a, l, c, value); continue",
        "    # ... 字符串字面量、两字符运算符、单字符运算符、非法字符",
    ]
    add_code_block(anchor, lexer_lines)

    # ================================================================== #
    # 4.2
    # ================================================================== #
    set_para_text(p_4_2, (
        "语法分析采用“递归下降 + Pratt 表达式解析”的组合：函数声明、块与语句用递归下降手写，因为语句的文法分支"
        "可以由当前记号直接确定（左花括号、分号、类型关键字、if、while、return、IDENT 后跟等号等）；表达式则交给 "
        "Pratt 解析，用绑定力（binding power）表统一处理优先级与结合性。实际使用的绑定力自低到高为："
        "|| 为 1、&& 为 2、== 与 != 为 3、< <= > >= 为 4、+ - 为 5、* / % 为 6，"
        "前缀运算（! - +）的操作数用 7 去解析（因而右结合），调用与字面量优先级最高。"
        "二元运算在循环中用“右侧以 bp+1 继续解析”实现左结合，因此 a - b - c 解析为 (a - b) - c。"
        "赋值不是表达式而是语句：statement() 在看到 IDENT 后紧跟等号时直接构造 AssignExpr 并包成 ExprStmt，"
        "所以 a = b = 1 在语法上就不可能成立。链式比较如 a < b < c 会按左结合正常解析，再由语义阶段报类型错误。"
    ))
    body_format(p_4_2)
    anchor = add_body_after(p_4_2, (
        "括号不产生独立的 AST 节点，解析器只把内部表达式节点的 span 扩展为含括号的整体范围；对于整数字面量"
        "还会额外置 parenthesized 标记，这一细节专门用于 INT64_MIN 的判定：只有减号直接作用于不带括号的 2^63 "
        "字面量才合法，-(2^63) 会被稳定地报为字面量越界。错误处理方面，expect() 在记号不匹配时抛出 ParseError，"
        "parse() 与 block() 捕获后记录一条 E_PARSE_EXPECTED 诊断并调用 synchronize() 恢复：跳过记号直到刚消费"
        "分号、遇到右花括号，或在顶层遇到下一个类型关键字，从而避免一个错误引发成串的级联报错。只要出现任何"
        "语法错误，解析结果就返回 None，后续阶段不再进行。核心文法与解析代码如下。"
    ))
    delete_element(t_grammar)
    ebnf_lines = [
        "program        = { function_decl }, EOF ;",
        "function_decl  = type, IDENT, \"(\", [ parameters ], \")\", block ;",
        "parameter      = type_nonvoid, IDENT ;",
        "type           = type_nonvoid | \"void\" ;",
        "type_nonvoid   = \"int\" | \"bool\" | \"string\" ;",
        "block          = \"{\", { statement }, \"}\" ;",
        "statement      = block",
        "               | type_nonvoid, IDENT, [ \"=\", expression ], \";\"",
        "               | IDENT, \"=\", expression, \";\"",
        "               | expression, \";\"",
        "               | \"if\", \"(\", expression, \")\", statement, [ \"else\", statement ]",
        "               | \"while\", \"(\", expression, \")\", statement",
        "               | \"return\", [ expression ], \";\"",
        "               | \";\" ;",
        "expression     = logical_or ;",
        "logical_or     = logical_and, { \"||\", logical_and } ;",
        "logical_and    = equality, { \"&&\", equality } ;",
        "equality       = comparison, { ( \"==\" | \"!=\" ), comparison } ;",
        "comparison     = additive, { ( \"<\" | \"<=\" | \">\" | \">=\" ), additive } ;",
        "additive       = multiplicative, { ( \"+\" | \"-\" ), multiplicative } ;",
        "multiplicative = unary, { ( \"*\" | \"/\" | \"%\" ), unary } ;",
        "unary          = ( \"!\" | \"-\" | \"+\" ), unary | primary ;",
        "primary        = INT_LITERAL | STRING_LITERAL | \"true\" | \"false\"",
        "               | IDENT, [ \"(\", [ arguments ], \")\" ]",
        "               | \"(\", expression, \")\" ;",
    ]
    pratt_lines = [
        "# minilang/parser.py —— Pratt 表达式解析（节选）",
        "INFIX = {K.OR_OR:(1,\"||\"), K.AND_AND:(2,\"&&\"), K.EQ:(3,\"==\"), K.NE:(3,\"!=\"),",
        "         K.LT:(4,\"<\"), K.LE:(4,\"<=\"), K.GT:(4,\">\"), K.GE:(4,\">=\"),",
        "         K.PLUS:(5,\"+\"), K.MINUS:(5,\"-\"), K.STAR:(6,\"*\"), K.SLASH:(6,\"/\"), K.PERCENT:(6,\"%\")}",
        "",
        "def expression(self, min_bp=1):",
        "    t = self.take()",
        "    if t.kind is K.INT_LITERAL:      left = A.IntLiteral(t.span, t.value)",
        "    elif t.kind is K.STRING_LITERAL: left = A.StringLiteral(t.span, t.value)",
        "    elif t.kind in (K.TRUE, K.FALSE): left = A.BoolLiteral(t.span, t.kind is K.TRUE)",
        "    elif t.kind is K.IDENT:",
        "        if self.match(K.LPAREN):        # 只有 IDENT(...) 形式的调用合法",
        "            args = []",
        "            if not self.at(K.RPAREN):",
        "                while True:",
        "                    args.append(self.expression())",
        "                    if not self.match(K.COMMA): break",
        "            end = self.expect(K.RPAREN)",
        "            left = A.CallExpr(self.join(t.span, end.span), t.value, tuple(args))",
        "        else: left = A.NameExpr(t.span, t.value)",
        "    elif t.kind is K.LPAREN:",
        "        left = self.expression(); end = self.expect(K.RPAREN)",
        "        span = self.join(t.span, end.span)",
        "        left = replace(left, span=span, parenthesized=True) \\",
        "               if isinstance(left, A.IntLiteral) else replace(left, span=span)",
        "    elif t.kind in (K.BANG, K.MINUS, K.PLUS):",
        "        op = {K.BANG:\"!\", K.MINUS:\"-\", K.PLUS:\"+\"}[t.kind]",
        "        operand = self.expression(7)     # 前缀运算右结合",
        "        left = A.UnaryExpr(self.join(t.span, operand.span), op, operand)",
        "    else: raise ParseError(\"expected expression\")",
        "",
        "    while self.current.kind in INFIX:",
        "        bp, op = INFIX[self.current.kind]",
        "        if bp < min_bp: break",
        "        self.take()",
        "        right = self.expression(bp + 1)  # 左结合",
        "        left = A.BinaryExpr(self.join(left.span, right.span), op, left, right)",
        "    return left",
    ]
    last = add_code_block(anchor, ebnf_lines)
    last = add_code_block(last, [""])
    add_code_block(last, pratt_lines)

    # ================================================================== #
    # 4.3
    # ================================================================== #
    set_para_text(p_4_3, (
        "语义分析分两遍。第一遍只处理顶层：按出现顺序为每个函数建立 FunctionSymbol（名字、参数类型元组、"
        "返回类型、函数表索引），重复的函数名报 E_DUP_FUNCTION，参数超过 255 个报 E_PARAM_LIMIT，"
        "函数总数超过 65535 报 E_FUNCTION_LIMIT；随后校验入口，要求有且仅有一个不带参数的 int main() 或 "
        "void main()，否则报 E_ENTRY_POINT。由于签名在不看函数体的前提下已全部收集，前向调用与互递归天然成立，"
        "不需要函数原型。第二遍逐个函数体分析：维护一个作用域栈（每个作用域是一个名字到 Symbol 的映射），"
        "函数参数与函数体最外层块共享同一个作用域，嵌套块压入新作用域、退出时弹出，因此同层重复声明报 "
        "E_DUP_VARIABLE，内层可以遮蔽外层。变量存储为每函数槽位，按声明顺序确定性分配，参数占据 0..n-1，"
        "被遮蔽的声明获得独立槽位，槽位在 v1 中永不复用；超过 65535 个槽报 E_SLOT_LIMIT。"
    ))
    body_format(p_4_3)
    anchor = add_body_after(p_4_3, (
        "确定赋值分析用“已赋值槽位集合”描述状态：声明处只有在带初始化器时才把槽位加入集合（初始化表达式本身"
        "先检查、后标记，因此 int x = x; 会报 E_UNINITIALIZED）；赋值语句在检查完右侧表达式之后才标记目标；"
        "if 语句分别用进入分支前的集合分析两个分支，汇合时取所有可达分支结果集合的交集，没有 else 分支时贡献"
        "进入前的集合；while 循环体可能执行零次，所以体内赋值不构成循环之后的初始化。不可达语句仍然会被解析和"
        "类型检查，但不改变状态，也不参与可达性推断。返回路径检查与确定赋值共用同一个“是否可达”标志：遇到 "
        "return 就把可达性置为假，if 的常量条件只让可达的一侧继续，while(true) 之后视为不可达，因此无限循环"
        "不需要额外的 return，而普通的非 void 函数只要末尾仍可达就报 E_MISSING_RETURN。"
    ))
    anchor = add_body_after(anchor, (
        "类型规则刻意保持“零隐式转换”：if 与 while 的条件必须是 bool（if (1) 报 E_CONDITION_TYPE）；"
        "算术与大小比较要求两个操作数都是 int，比较结果是 bool；== 与 != 要求两侧是同一个非 void 类型"
        "（int、bool、string 各自可比，混用或与 void 比较报 E_OPERAND_TYPE）；一元 ! 要求 bool，一元 - 与 + "
        "要求 int；string 只支持相等比较与输出，没有拼接和排序比较。函数调用检查实参个数（E_CALL_ARITY）与"
        "类型（E_CALL_TYPE），未解析的函数名报 E_UNRESOLVED_FUNCTION、未解析的变量报 E_UNRESOLVED_NAME；"
        "内建 print 在语义阶段被特殊处理：必须是恰好一个 int、bool 或 string 实参，返回 void。函数与变量属于"
        "两个命名空间，函数名不能当值使用，局部变量也不能被调用。"
    ))
    add_body_after(anchor, (
        "为了判断常量条件与常量表达式的可达性，语义层还实现了一个只对无副作用常量求值的小型解释器 "
        "constant_value()：它按虚拟机的规则处理 2^64 回绕、向零截断除法与余数符号，但绝不把“陷阱”折叠成"
        "编译错误——1/0 这类表达式求值失败时返回 None，保持原样留给运行时。INT64_MIN 的处理贯穿三层："
        "词法层允许 2^63 作为候选字面量，语法层用 parenthesized 标记记录括号，语义层只在一元负号直接作用于"
        "未加括号的 2^63 字面量时才认可为 INT64_MIN，其余形式统一报 E_INT_RANGE。所有诊断按源码顺序累积，"
        "任一 error 存在时 TypedProgram 为 None，不再生成后续产物。"
    ))

    # ================================================================== #
    # 4.4
    # ================================================================== #
    set_para_text(p_4_4, (
        "类型化 AST 先被降级为三地址码（TAC）。TAC 使用带类型的虚拟寄存器（v0、v1……）与显式基本块标签，"
        "指令形式为 Instruction(op, dest, args, type, span)：CONST、LOAD_SLOT、STORE_SLOT、MOVE、"
        "NEG / NOT / POS、ADD / SUB / MUL / DIV / MOD、EQ / NE / LT / LE / GT / GE、CALL（带函数索引与实参"
        "寄存器列表）、PRINT；终结指令是 JUMP、BRANCH、RETURN 与用于占位的 UNREACHABLE。源码变量始终读写"
        "已解析的槽位，表达式中间结果使用新的虚拟寄存器，两者互不混用。控制流按结构化方式降级：if 生成 then、"
        "else、join 三个块，while 生成条件块、循环体块与出口块，循环体末尾回跳到条件块；&& 与 || 降级为分支加"
        "一个布尔结果寄存器，短路分支在汇合处用 CONST / MOVE 写入结果，绝不用急求值的二元运算。"
        "每个函数额外合成一个出口块，所有 return 都带指向它的边。降级完成后 cfg.validate() 会校验块 id、"
        "终结指令的唯一性、跳转目标存在性以及前驱与后继的对称性。"
    ))
    body_format(p_4_4)
    anchor = add_body_after(p_4_4, (
        "优化器在 CFG 上迭代执行四类变换，直到不动点（最多 8 轮，超过则报不收敛）："
        "（1）常量传播——对寄存器和槽位做前向 must 分析，状态是“键 → 常量值”的映射，meet 只保留所有可达"
        "前驱共有的相同值，不可达前驱不参与；（2）常量折叠——对全常量操作数按虚拟机规则求值，包括 2^64 回绕、"
        "向零截断除法和 INT64_MIN % -1 = 0，而除零与 INT64_MIN / -1 不折叠、保留为运行时陷阱；"
        "（3）块内公共子表达式消除——以 (op, args, type) 为键，遇到 STORE_SLOT 或 CALL 时清空，寄存器被重定义"
        "时失效；（4）死代码消除——用寄存器活跃性分析反向扫描，删除结果未被使用且无副作用的纯计算，而调用、"
        "PRINT、STORE_SLOT 以及可能陷阱的 DIV / MOD 一律保留。最后做 CFG 清理：删除不可达块，把跳转到下一条"
        "指令的 JUMP 改写为 FALLTHROUGH，并重新编号、重算前驱后继。"
    ))
    anchor = add_body_after(anchor, (
        "以 examples/factorial.ml 为例，factorial 函数降级后的控制流图如图 4-1 所示：入口块比较 n 与 1，"
        "真分支直接返回 1，假分支计算 n-1 递归调用后相乘，两条返回边都指向合成的出口块。"
    ))
    anchor = add_image(anchor, FIG / "fig_cfg.png", 14.4,
                       "图 4-1  factorial 函数的三地址码控制流图")
    anchor = add_body_after(anchor, (
        "字节码汇编直接面向栈式虚拟机：TAC 的虚拟寄存器通常就是操作数栈上的值，汇编器用一个栈模拟遍历每个"
        "基本块，要求每个指令的操作数正好位于栈顶（否则说明该值被跨块或多次引用），必要时插入 DUP 复制栈顶；"
        "对于确实无法栈化的重复引用则退化为“类型化 spill 槽”方案——按活跃区间干涉图做确定性着色，复用类型"
        "相同的局部槽位。分支先填 0 占位，最后回填该块在函数内的绝对字节偏移；函数的 max_operand_stack 由"
        "验证器实测后写回，因此运行期不会出现栈溢出。字节码容器以魔数 MLBC 开头，依次是 u16 版本号、u16 标志、"
        "u32 函数数、u32 常量数，然后是常量池与函数记录。常量池条目带标签：INT = 1 + 有符号 i64、"
        "BOOL = 2 + u8、STRING = 3 + u32 字节长度 + UTF-8 字节；函数记录依次为：名字常量索引 u32、"
        "返回类型 u8、参数个数 u8、参数类型标签数组、局部槽个数 u16、槽类型标签数组、最大操作数栈 u16、"
        "代码长度 u32、代码字节。全部小端，分支目标是函数内绝对字节偏移，函数引用一律使用函数表索引而不是名字。"
    ))
    delete_element(t_codegen)
    add_code_block(anchor, [
        "# 反汇编输出（python tools/disasm.py factorial.mlbc，节选）",
        "function 0 factorial -> int  params(int)  slots(0:int)  max_stack=3",
        "  0000: LOAD_LOCAL     0                 ; v0 = LOAD_SLOT 0",
        "  0003: CONST          [2] = 1           ; v1 = CONST 1",
        "  0008: LE                               ; v2 = LE v0, v1",
        "  0009: JUMP_IF_FALSE  28                ; BRANCH v2 -> b2(真) / b3(假)",
        "  0014: JUMP           21",
        "  0019: RETURN         0                 ; 出口块占位（不可达）",
        "  0021: CONST          [2] = 1           ; v3 = CONST 1",
        "  0026: RETURN         1                 ; RETURN v3",
        "  0028: LOAD_LOCAL     0                 ; v4 = LOAD_SLOT 0",
        "  0031: LOAD_LOCAL     0                 ; v5 = LOAD_SLOT 0",
        "  0034: CONST          [2] = 1           ; v6 = CONST 1",
        "  0039: SUB                              ; v7 = SUB v5, v6",
        "  0040: CALL           factorial#0, argc=1  ; v8 = CALL 0, (v7)",
        "  0044: MUL                              ; v9 = MUL v4, v8",
        "  0045: RETURN         1                 ; RETURN v9",
        "",
        "function 1 main -> int  params(-)  slots(-)  max_stack=1",
        "  0000: CONST          [3] = 6           ; v0 = CONST 6",
        "  0005: CALL           factorial#0, argc=1  ; v1 = CALL 0, (v0)",
        "  0009: PRINT                            ; PRINT v1",
        "  0010: CONST          [4] = 0           ; v2 = CONST 0",
        "  0015: RETURN         1                 ; RETURN v2 -> 进程退出码 0",
        "  0017: RETURN         0                 ; 函数末尾哨兵",
        "",
        "常量池：[0]string 'factorial'  [1]string 'main'  [2]int 1  [3]int 6  [4]int 0",
    ])

    # ================================================================== #
    # 4.5
    # ================================================================== #
    error_rows = [
        ("词法错误",
         "非法字符（如 $、全角符号）；非法转义；未闭合字符串或块注释；十进制字面量超过 2^63；孤立代理项。",
         "记录带起止位置的 Span，报 E_INVALID_CHAR / E_INVALID_ESCAPE / E_UNTERMINATED_STRING / "
         "E_UNTERMINATED_COMMENT / E_INT_RANGE / E_INVALID_STRING，并继续扫描以发现更多错误。"),
        ("语法错误",
         "缺少分号或右括号；在块内声明函数；参数表使用 void；缺少表达式。",
         "expect() 抛出 ParseError，记录 E_PARSE_EXPECTED 并在分号、右花括号或下一个顶层类型关键字处同步恢复，"
         "避免级联报错；有语法错误时不产生 AST。"),
        ("语义错误",
         "使用未初始化的局部变量；条件不是 bool；重复声明或重复函数；未解析变量或函数；调用实参个数或类型不符；"
         "非 void 函数缺少返回；入口点无效；槽位或参数超限。",
         "按源码顺序累积诊断，每条都带稳定错误码与位置；只要存在 error 就停止代码生成，TypedProgram 置空，"
         "但仍保留已完成产物供工具查看。"),
        ("运行时错误",
         "除以零、对零取余；INT64_MIN / -1；指令步数超过上限；读取未初始化槽位（防御性检查）。",
         "虚拟机捕获并返回 RuntimeDiagnostic(E_DIV_ZERO / E_ARITH_OVERFLOW / E_STEP_LIMIT / E_RUNTIME)，"
         "包含函数名与字节码偏移，陷阱前已产生的输出全部保留；CLI 将其写到 stderr 并以退出码 1 结束。"),
        ("内部与容器错误",
         "TAC 结构非法（块目标缺失、前驱后继不对称）；字节码容器被截断或篡改；超过格式上限（函数、参数、槽、"
         "代码长度、操作数栈）。",
         "CFG 校验抛 CFGError，汇编阶段把畸形或超限转换为 E_BYTECODE_INTERNAL / E_BYTECODE_LIMIT 诊断；"
         "反序列化与验证器在解码、索引、类型、分支目标、栈汇合各层拒绝非法输入，绝不截断、绝不带病执行。"),
    ]
    for _ in range(len(error_rows) - (len(t_errors.rows) - 1)):
        add_table_row(t_errors, ["", "", ""])
    for row, values in zip(t_errors.rows[1:], error_rows):
        fill_cell(row.cells[0], values[0], bold=True)
        fill_cell(row.cells[1], values[1])
        fill_cell(row.cells[2], values[2])
    set_table_widths(t_errors, [2.8, 7.0, 6.6])
    repeat_header(t_errors)

    # ================================================================== #
    # 5.1
    # ================================================================== #
    set_para_text(p_5_1, (
        "运行环境：Windows 11（10.0.26100）+ Python 3.12.4，编译器、虚拟机、命令行与本机服务仅依赖 Python "
        "标准库；图形工作台的静态产物已随包发布（构建时使用 Node.js 24 与 Vite 7.3.8，正常使用不需要 Node.js）。"
        "测试流程为“输入样例 → 运行程序 → 查看输出 / 诊断 / 中间产物 → 与期望结果比对”。"
    ))
    body_format(p_5_1)
    steps = [
        ("安装与快速验证：",
         "在本目录执行 python -m pip install -e .，然后用 minilang check / run / compile 三个子命令分别做检查、"
         "执行与生成 .mlbc 文件；minilang 命令不可用时，等价使用 python -m minilang.cli。"),
        ("观察中间产物：",
         "在任意子命令上加 --dump-ast、--dump-ir、--dump-bytecode 可分别查看语法树、TAC/CFG 与字节码十六进制；"
         "加 --no-opt 关闭优化，用于与优化模式做差分对比。"),
        ("批量回归：",
         "python testcases/run_cases.py 用进程内 API 执行 21 个用例并自动比对编译结果、输出、退出值与双模式"
         "一致性；python -m unittest discover -s minilang/tests -q 运行 89 项单元测试。"),
        ("图形工作台：",
         "双击 web/start-workbench.bat（或执行 python -m minilang.web --port 8765），浏览器打开 "
         "http://127.0.0.1:8765/，可载入示例、编辑源码、点击“检查”查看诊断、“运行”查看输出，"
         "并在 AST / IR / 字节码标签查看产物、下载 program.mlbc。"),
    ]
    anchor = p_5_1
    for title, text in steps:
        anchor = add_body_after(anchor, title + text)

    # ================================================================== #
    # 5.2
    # ================================================================== #
    case_rows = [
        ("T01", "examples/factorial.ml：函数递归 + 内建 print", "输出 720，退出值 0", "输出 720，退出值 0", "通过"),
        ("T02", "testcases/s2_precedence.ml：优先级、括号、一元运算、截断除法与余数符号",
         "10 行输出：14 / 20 / 14 / 2 / -3 / -1 / 1 / 5 / 3 / true", "逐行一致，退出值 0", "通过"),
        ("T03", "testcases/s4_while_sum.ml：while 累加并返回结果", "输出 15，退出值 15", "输出 15，退出值 15", "通过"),
        ("T04", "testcases/m2_mutual_recursion.ml：前向引用与互递归", "true / false / false / true",
         "逐行一致，退出值 0", "通过"),
        ("T05", "testcases/m4_scope_shadow.ml：三层嵌套块与变量遮蔽", "1 / 2 / 3 / 2 / 1", "逐行一致", "通过"),
        ("T06", "testcases/c2_int64_bounds.ml：64 位边界、溢出回绕、除法与余数符号矩阵",
         "9 行输出，含 INT64_MIN、INT64_MAX 与 -3 / -1 / -3 / 1", "逐行一致，退出值 0", "通过"),
        ("T07", "testcases/c3_shortcircuit.ml：短路求值，被跳过的一侧含 1 / 0",
         "8 行输出且不出现除零陷阱", "输出一致且无陷阱，优化 / 非优化一致", "通过"),
        ("T08", "testcases/e1_use_before_init.ml：读取未初始化变量", "诊断 E_UNINITIALIZED，位置 4:11",
         "E_UNINITIALIZED @4:11，退出码 1", "通过"),
        ("T09", "testcases/e2、e4、e5：条件非 bool、缺少分号、同层重复声明",
         "分别报 E_CONDITION_TYPE、E_PARSE_EXPECTED、E_DUP_VARIABLE", "错误码与位置均一致", "通过"),
        ("T10", "testcases/t1_div_zero.ml：运行时除零陷阱",
         "stdout 保留 before trap，陷阱码 E_DIV_ZERO，退出码 1", "完全一致，已产生的输出被保留", "通过"),
        ("T11", "testcases/t2_int64_min_div.ml：INT64_MIN / -1 溢出陷阱", "陷阱码 E_ARITH_OVERFLOW，退出码 1",
         "完全一致", "通过"),
        ("T12", "testcases/run_cases.py 全量差分：21 个用例 × 优化 / --no-opt 两种模式",
         "21 个用例全部通过，双模式输出与退出值一致", "总计 21 个用例：通过 21，失败 0", "通过"),
        ("T13", "损坏的字节码容器与非法字节码（越界常量、非法分支目标、栈类型不符等）",
         "验证器在执行前拒绝并返回诊断", "单元测试全部拒绝，无一执行", "通过"),
        ("T14", "前端工作台：示例载入、检查、运行、产物标签、下载禁用、诊断跳转",
         "13 项 Vitest + Testing Library 测试通过", "2 个测试文件 13 项全部通过（2.10 s）", "通过"),
    ]
    for _ in range(len(case_rows) - (len(t_testcases.rows) - 1)):
        add_table_row(t_testcases, ["", "", "", "", ""])
    for row, values in zip(t_testcases.rows[1:], case_rows):
        for index, (cell, value) in enumerate(zip(row.cells, values)):
            fill_cell(cell, value, size=9.5, mono=index == 0, bold=index == 0)
    set_table_widths(t_testcases, [1.4, 4.9, 4.2, 4.3, 1.6])
    repeat_header(t_testcases)

    # ================================================================== #
    # 5.3
    # ================================================================== #
    fill_image_cell(t_shot1.rows[0].cells[0], SHOTS / "workbench_run.png", 14.4)
    set_table_widths(t_shot1, [15.8])
    caption1 = add_caption(t_shot1, "图 5-1  图形工作台运行 factorial 示例：输出 720，退出值 0")
    fill_image_cell(t_shot2.rows[0].cells[0], SHOTS / "workbench_error.png", 14.4)
    set_table_widths(t_shot2, [15.8])
    caption2 = add_caption(t_shot2, "图 5-2  图形工作台检查含未初始化变量的程序：诊断 E_UNINITIALIZED，位置 4:11")
    add_image(caption2, SHOTS / "workbench_bytecode.png", 14.4,
              "图 5-3  图形工作台的“字节码”标签：函数签名、槽位类型、最大栈深与代码字节")

    # ================================================================== #
    # 5.4
    # ================================================================== #
    set_para_text(p_5_4, (
        "统计结果：批量执行器 21 个用例全部通过（21 / 21），其中可运行用例在优化模式与 --no-opt 模式下的"
        "标准输出、退出值和陷阱码完全一致；89 项 Python 回归测试全部通过（耗时约 3.5 s）；13 项前端测试"
        "全部通过（2 个测试文件，耗时约 2.1 s）。本次实验没有未通过的用例，因此不存在需要归因的失败项。"
    ))
    body_format(p_5_4)
    analysis = [
        ("差分测试的价值。",
         "对 factorial 这类没有优化机会的函数，优化前后的 IR 完全相同；对 control_flow，唯一的差异是把"
         "“跳转到下一条指令的 JUMP”改写成了 FALLTHROUGH。对专门构造的常量折叠程序，优化后的 TAC 指令（不含终结指令）从 20 条"
         "减少到 9 条：2 + 3 * 4 被折叠成 14，x == 14 经常量传播后与 && true 合并为常量 true，随后分支被裁剪，"
         "不可达的 else 分支连同字符串常量 “wrong” 一起消失。两种模式的运行结果仍然逐字相同，"
         "说明优化在保持语义的前提下确实生效。"),
        ("语义边界的验证。",
         "c2_int64_bounds 用例同时覆盖了回绕（INT64_MAX + 1 得 INT64_MIN、INT64_MIN - 1 得 INT64_MAX）、"
         "向零截断除法（-7 / 2 = -3）、余数符号跟随被除数（-7 % 2 = -1、7 % -2 = 1）以及 INT64_MIN % -1 = 0 "
         "这条特例；t1、t2 用例验证除零与溢出是运行时陷阱而不是编译错误，并且陷阱前已经产生的输出必须保留；"
         "c3_shortcircuit 用例里被短路跳过的一侧包含 1 / 0，执行不产生陷阱，说明短路降级是真正的分支而不是"
         "急求值。"),
        ("已知边界与未覆盖部分。",
         "需要如实说明实现的边界：优化器没有做 SSA 转换，也没有循环不变量外提或函数内联；字节码容器不带调试"
         "映射，因此运行时诊断只提供函数名与字节码偏移，source_location_available 为 False（规格允许该字段"
         "缺省）；复杂非栈顶的重复寄存器引用会退化为类型化 spill 槽，这是正确但非最优的后端回退；"
         "前端测试是组件级 / DOM 级测试，真实浏览器流程由本报告的截图验证，尚未接入端到端自动化测试。"
         "语言层面 v1 不支持指针、数组、结构体、全局变量、break / continue、for 与字符串拼接。"),
    ]
    anchor = p_5_4
    for title, text in analysis:
        anchor = add_body_after(anchor, title + text)

    # ================================================================== #
    # 6.1
    # ================================================================== #
    set_para_text(p_6_1, (
        "本次实验完整实现了 MiniLang 编译器的九个阶段：词法分析、语法分析、静态语义分析、TAC 降级、CFG 构建"
        "与校验、数据流分析与优化、字节码汇编与容器序列化、字节码验证器与栈式虚拟机，并配套实现了命令行、"
        "Python API 与本机图形工作台。编译器能够对符合 v1 语法的源程序完成“文本 → 记号 → 语法树 → 类型化"
        "程序 → TAC / CFG → 优化 → 字节码 → 验证 → 执行”的完整处理，对非法程序给出带稳定错误码和精确行列"
        "区间的诊断。"
    ))
    body_format(p_6_1)
    add_body_after(p_6_1, (
        "通过测试验证了以下功能：函数、递归、前向调用与互递归；嵌套作用域与变量遮蔽；if/else 与 while 的"
        "控制流降级；短路求值的真实分支语义；算术、比较、相等与布尔运算的类型规则；确定赋值与返回路径分析；"
        "有符号 64 位整数的回绕、截断除法、余数符号与运行时陷阱；字符串相等与输出；字节码容器的往返序列化与"
        "损坏容器的拒绝；优化模式与未优化模式的差分一致性。最终交付了约 2.6k 行编译器源码、21 个带期望结果的"
        "测试用例、89 项 Python 回归测试、13 项前端测试、两个示例程序、本机图形工作台以及技术规格与交接文档。"
    ))

    # ================================================================== #
    # 6.2
    # ================================================================== #
    problem_rows = [
        ("活跃性分析漏掉终结指令对寄存器的使用",
         "IN / OUT 方程只统计了普通指令，BRANCH 与 RETURN 中的寄存器操作数没有被计入 USE，也没有从本块 DEF "
         "中扣除，导致死代码消除可能误删仍然活跃的计算。",
         "在 analyze_liveness 中显式把终结指令的操作数加入 USE（且仅当本块未定义该寄存器），并补充 loop 与 "
         "diamond 两种 CFG 形状的数据流回归测试，覆盖前向与后向求解器。"),
        ("常量传播在迭代上限耗尽时静默返回近似结果",
         "固定迭代次数的 worklist 在没有收敛时直接用当前状态继续改写，可能改写出与语义不符的代码，"
         "而且没有任何提示。",
         "改为显式抛出“constant propagation did not converge”，优化器外层再做最多 8 轮的结构收敛检查并检测"
         "循环；不收敛时报错而不是猜测，从而保证产物确定性。"),
        ("回退汇编路径把可达的 TRAP 终结指令编成成功返回",
         "TAC 的 TRAP 终结指令在 v1 字节码里没有对应操作码，spill 回退路径此前会为它发出 RETURN 0，"
         "等于把“应当陷阱”的程序变成正常结束。",
         "汇编器对可达基本块中的 TRAP 明确报错（E_BYTECODE_INTERNAL），只对不可达块发出结构占位，"
         "并补充可达 TRAP 的回归用例。"),
        ("Windows 上前端构建与编辑器行为问题",
         "Vite 首次构建在受限环境中因 Windows realpath 权限报 EPERM；CodeMirror 外部载入源码（切换示例）"
         "曾被误判为用户编辑，导致本地草稿被覆盖。",
         "构建改在授权环境执行并固定 npm 锁文件；编辑器改为只处理带 userEvent 注解的文档事务，"
         "并补充“切换示例后草稿不被覆盖”的回归测试。"),
        ("-2^63 与 -(2^63) 的语义分歧",
         "词法层允许 2^63 作为候选字面量，但如果没有括号信息，语义层无法区分合法的 INT64_MIN 与非法的括号形式。",
         "AST 的 IntLiteral 保留 parenthesized 标记；语义层只认可“一元负号直接作用于未加括号的 2^63 字面量”，"
         "其余形式稳定报 E_INT_RANGE，并补充对应回归测试。"),
    ]
    for _ in range(len(problem_rows) - (len(t_problems.rows) - 1)):
        add_table_row(t_problems, ["", "", ""])
    for row, values in zip(t_problems.rows[1:], problem_rows):
        fill_cell(row.cells[0], values[0], bold=True)
        fill_cell(row.cells[1], values[1])
        fill_cell(row.cells[2], values[2])
    set_table_widths(t_problems, [4.6, 5.8, 6.0])
    repeat_header(t_problems)

    # ================================================================== #
    # 6.3
    # ================================================================== #
    set_para_text(p_6_3, (
        "通过本实验，对编译阶段的划分有了具体的体感：词法层的“最长匹配”与位置维护决定了后面所有诊断能否定位；"
        "语法层的递归下降与 Pratt 解析让运算符优先级和结合性变成一张可调的绑定力表；语义层的确定赋值与返回"
        "路径分析说明“可达性”是贯穿静态检查与优化的同一个概念；降级到 TAC 与 CFG 之后，if/while 与短路求值"
        "都被化归为“基本块 + 终结指令”，数据流方程与优化才有统一的作用对象。印象最深的是验证器的价值："
        "在执行前用抽象解释检查栈高度与类型，把一大类本应在运行期崩溃的错误变成加载期就能拒绝的诊断。"
    ))
    body_format(p_6_3)
    improvements = [
        ("扩展语言特性。",
         "在 v1 语义不回退的前提下增加 break / continue 与 for 循环、数组与结构体、字符串拼接、模块与导入；"
         "每增加一项都需要同步更新语法、类型规则、AST、TAC、验证器、虚拟机与一致性测试。"),
        ("完善诊断与调试信息。",
         "在字节码容器中加入可选的源码映射（source map），让运行时陷阱能够定位到源码行；为诊断补充“指向声明处”"
         "的 note，改善重复声明、类型不匹配等错误的可读性。"),
        ("优化代码生成。",
         "引入 SSA 形式与更多的机器无关优化（循环不变量外提、跨块的公共子表达式消除、函数内联、常量分支后的块"
         "合并），并改进后端对非栈顶重复引用的处理，减少 spill 回退；同时补充编译时间与大程序规模的基准测试。"),
        ("完善工程化与测试。",
         "为图形工作台接入 Playwright 端到端测试，覆盖真实浏览器中的检查、运行、下载与窄屏布局；把 21 个用例"
         "接入持续集成，作为每次提交的差分回归基线。"),
    ]
    anchor = p_6_3
    for title, text in improvements:
        anchor = add_body_after(anchor, title + text)
    add_body_after(anchor, (
        "总的来说，这次实验把一个课程作业做成了一个“能被别人用起来”的小型编译器：它有明确的语义边界、"
        "可观察的中间产物、可重复的验收标准和图形界面，也留下了清晰的改进路线。"
    ))

    # ================================================================== #
    # 附录
    # ================================================================== #
    require(p_appendix.text.strip() == "附录（可选）", "appendix heading text changed")
    set_para_text(p_appendix, "附录")
    delete_element(p_appendix_old)
    delete_element(p_appendix_hint)

    files = [
        ("__init__.py", "9", "包入口，导出 lex / parse / analyze / lower / compile_source"),
        ("source.py", "17", "Span 与 SourceMap"),
        ("diagnostics.py", "21", "Diagnostic 数据类与文本格式化"),
        ("tokens.py", "25", "TokenKind 枚举与 Token 记录"),
        ("typesys.py", "11", "Type 枚举（int / bool / string / void）"),
        ("symbols.py", "22", "Symbol 与 FunctionSymbol"),
        ("ast_nodes.py", "46", "不可变 AST 节点定义"),
        ("lexer.py", "90", "手写词法分析器（注释、字面量、位置）"),
        ("parser.py", "136", "递归下降 + Pratt 语法分析器与错误恢复"),
        ("sema.py", "269", "两遍语义分析：作用域、类型、槽位、确定赋值、返回路径"),
        ("tac.py", "48", "TAC 指令、终结指令、基本块与 ModuleIR"),
        ("lowering.py", "117", "类型化 AST 到 TAC / CFG 的降级"),
        ("cfg.py", "55", "CFG 结构校验与固定格式文本转储"),
        ("dataflow.py", "83", "通用 worklist 数据流求解器与寄存器活跃性"),
        ("optimize.py", "190", "常量传播 / 折叠、块内 CSE、DCE、CFG 清理"),
        ("bytecode.py", "675", "字节码模型、MLBC 序列化、栈式汇编与 spill 回退"),
        ("verifier.py", "184", "结构解码与类型化抽象解释验证器"),
        ("vm.py", "132", "栈式虚拟机、调用帧、运行时陷阱与输出"),
        ("api.py", "49", "compile_source 公共 API 与 CompilationResult"),
        ("cli.py", "58", "check / compile / run / ui 命令行"),
        ("web.py", "335", "回环 HTTP 服务：示例、编译、运行与静态资源"),
    ]
    head_a = add_para_after(p_appendix, "附录 A  核心源代码文件说明", style="Heading 2")
    table_a = new_table_after(head_a, 1 + len(files), 3, [3.8, 1.4, 11.4])
    fill_cell(table_a.rows[0].cells[0], "文件（minilang/）", bold=True)
    fill_cell(table_a.rows[0].cells[1], "行数", bold=True)
    fill_cell(table_a.rows[0].cells[2], "职责", bold=True)
    for row, values in zip(table_a.rows[1:], files):
        fill_cell(row.cells[0], values[0], mono=True, size=9)
        fill_cell(row.cells[1], values[1], mono=True, size=9)
        fill_cell(row.cells[2], values[2], size=9)
    set_table_widths(table_a, [3.8, 1.4, 11.4])
    repeat_header(table_a)

    cases = [
        ("s1_hello.ml", "print 三种基础类型", "42 / true / false / hello, minilang，退出 0"),
        ("s2_precedence.ml", "优先级、括号、一元运算、截断除法与余数符号",
         "14 / 20 / 14 / 2 / -3 / -1 / 1 / 5 / 3 / true"),
        ("s3_if_else.ml", "if / else if 链与 bool 条件", "large / flag is true"),
        ("s4_while_sum.ml", "while 累加 1..5", "15，退出值 15"),
        ("s5_string_eq.ml", "字符串相等（空串、中文、转义）", "true / false / true / true / true / true"),
        ("m1_factorial.ml", "递归与循环阶乘对照", "3628800 / 3628800 / 1"),
        ("m2_mutual_recursion.ml", "互递归与前向引用", "true / false / false / true"),
        ("m3_gcd.ml", "欧几里得算法、循环内声明", "21 / 6 / 1"),
        ("m4_scope_shadow.ml", "三层变量遮蔽", "1 / 2 / 3 / 2 / 1"),
        ("m5_primes.ml", "嵌套 while、bool 函数、提前 return", "2 到 29 的质数与计数 10"),
        ("c1_collatz.ml", "考拉兹步数", "111 / 0 / 118"),
        ("c2_int64_bounds.ml", "64 位边界与除法余数符号矩阵", "9 行边界值输出"),
        ("c3_shortcircuit.ml", "短路求值（含被跳过的 1/0）", "8 行输出，无陷阱"),
        ("c4_tree_recursion.ml", "树形递归 fib 与 ackermann", "6765 / 0 / 9"),
        ("t1_div_zero.ml", "除零运行时陷阱", "before trap + E_DIV_ZERO"),
        ("t2_int64_min_div.ml", "INT64_MIN / -1 溢出陷阱", "before trap + E_ARITH_OVERFLOW"),
        ("e1_use_before_init.ml", "读取未初始化变量", "E_UNINITIALIZED @4:11"),
        ("e2_condition_not_bool.ml", "条件不是 bool", "E_CONDITION_TYPE @3:9"),
        ("e3_missing_return.ml", "非 void 函数存在未返回路径", "E_MISSING_RETURN @2:17"),
        ("e4_syntax_err.ml", "缺少分号", "E_PARSE_EXPECTED @4:5"),
        ("e5_dup_var.ml", "同作用域重复声明", "E_DUP_VARIABLE @4:5"),
    ]
    head_b = add_para_after(table_a, "附录 B  完整测试样例", style="Heading 2")
    table_b = new_table_after(head_b, 1 + len(cases), 3, [4.2, 6.4, 6.0])
    fill_cell(table_b.rows[0].cells[0], "用例文件（testcases/）", bold=True)
    fill_cell(table_b.rows[0].cells[1], "覆盖点", bold=True)
    fill_cell(table_b.rows[0].cells[2], "期望结果", bold=True)
    for row, values in zip(table_b.rows[1:], cases):
        fill_cell(row.cells[0], values[0], mono=True, size=9)
        fill_cell(row.cells[1], values[1], size=9)
        fill_cell(row.cells[2], values[2], size=9)
    set_table_widths(table_b, [4.2, 6.4, 6.0])
    repeat_header(table_b)

    head_c = add_para_after(table_b, "附录 C  参考资料", style="Heading 2")
    references = [
        "[1] Alfred V. Aho, Monica S. Lam, Ravi Sethi, Jeffrey D. Ullman. 编译原理（第 2 版）[M]. 北京: 机械工业出版社.",
        "[2] 课程讲义《编译原理》中关于词法分析、语法分析、语义分析、中间代码生成与代码优化的部分.",
        "[3] Vaughan R. Pratt. Top Down Operator Precedence[C]. Proceedings of the ACM Symposium on "
        "Principles of Programming Languages, 1973.",
        "[4] 项目文档：MiniLang-Compiler-Spec.md（技术规格）、LANGUAGE-REFERENCE.md（语言参考）、"
        "HANDOFF.md（交接与验收记录）、README.md.",
        "[5] Python 3.12 官方文档：https://docs.python.org/3.12/ .",
    ]
    anchor = head_c
    for reference in references:
        anchor = add_body_after(anchor, reference)

    # Empty heading paragraphs would produce blank table-of-contents entries.
    for block in iter_blocks(DOC):
        if isinstance(block, Paragraph) and block.style is not None \
                and block.style.name in ("Heading 1", "Heading 2") and not block.text.strip():
            block.style = DOC.styles["Normal"]

    DOC.save(OUTPUT)
    print("saved", OUTPUT)


if __name__ == "__main__":
    main()
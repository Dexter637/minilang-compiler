# -*- coding: utf-8 -*-
"""按方案 a 更新 IEEE 课程论文内容：新增“VI. MiniLang 内核的形式化验证”一章，
原 VI/VII/VIII 顺延为 VII/VIII/IX，并同步改写摘要、引言(5)、V 末段、原 VI 末段
与总结（新增(6)）。全部新段落克隆论文既有段落格式（10pt 正文 / 10pt 黑体·宋体
章标题 / 10pt 斜体节标题 / 8pt 表题与表体、三线表）。

用法（仓库根目录）：python docs/update_ieee_paper.py
"""
import copy
import io
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
DOCX = ROOT / "编译原理课程论文_IEEE.docx"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def para_text(p_el):
    return "".join(t.text or "" for t in p_el.findall(W + "r/" + W + "t"))


def clone_para(model_p_el, runs):
    """深拷贝 model_p_el（保留 pPr 格式），清空 run 后按 runs 重建。
    runs: [(text, donor_run_el_or_None)]，donor 的 rPr 被深拷贝。"""
    el = copy.deepcopy(model_p_el)
    for r in el.findall(W + "r"):
        el.remove(r)
    for text, donor in runs:
        r = el.makeelement(W + "r", {})
        if donor is not None:
            rPr = donor.find(W + "rPr")
            if rPr is not None:
                r.append(copy.deepcopy(rPr))
        t = el.makeelement(W + "t", {})
        t.text = text
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r.append(t)
        el.append(r)
    return el


def first_run_rPr(p_el):
    r = p_el.find(W + "r")
    if r is None:
        return None
    return r.find(W + "rPr")


def set_single_run_text(p_el, text):
    """把段落改为单 run（保留首 run 的 rPr 与段落 pPr）。"""
    rPr = first_run_rPr(p_el)
    for r in p_el.findall(W + "r"):
        el_r = r
        p_el.remove(el_r)
    r = p_el.makeelement(W + "r", {})
    if rPr is not None:
        r.append(copy.deepcopy(rPr))
    t = p_el.makeelement(W + "t", {})
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    p_el.append(r)


def find_para(doc, needle):
    for p in doc.paragraphs:
        if needle in p.text:
            return p._p
    raise SystemExit("anchor not found: " + needle)


def build_table4(model_tbl_el, rows_data):
    """深拷贝表 2 的 w:tbl（三线表 5040 dxa），改为 4 列 5 行并重写文本。
    rows_data: 5 行 × 4 列文本。"""
    tbl = copy.deepcopy(model_tbl_el)
    grid = tbl.find(W + "tblGrid")
    for g in list(grid):
        grid.remove(g)
    widths = [950, 1560, 1180, 1350]
    for w in widths:
        gc = grid.makeelement(W + "gridCol", {W + "w": str(w)})
        grid.append(gc)
    trs = tbl.findall(W + "tr")
    assert len(trs) == len(rows_data), (len(trs), len(rows_data))
    for tr, row in zip(trs, rows_data):
        tcs = tr.findall(W + "tc")
        while len(tcs) < len(widths):
            new_tc = copy.deepcopy(tcs[-1])
            tcs[-1].addnext(new_tc)
            tcs = tr.findall(W + "tc")
        for tc, text, w in zip(tcs, row, widths):
            tcW = tc.find(W + "tcPr/" + W + "tcW")
            if tcW is not None:
                tcW.set(W + "w", str(w))
            tc_p = tc.find(W + "p")
            set_single_run_text(tc_p, text)
    return tbl


def main():
    doc = Document(str(DOCX))

    # ---- 格式母版 ----
    p_h1 = find_para(doc, "VI. 局限与对 MiniLang 的启示")          # 章标题母版
    p_h2 = find_para(doc, "A. 中间表示与优化")                     # 节标题母版（斜体）
    p_body = find_para(doc, "按此四步推演")                        # 正文母版
    p_cap1 = find_para(doc, "表 2")                                # 表题行 1 母版
    p_cap2 = find_para(doc, "两个案例的语义假设与观察项对照")       # 表题行 2 母版
    tbl2 = doc.tables[1]._p if hasattr(doc.tables[1], "_p") else doc.tables[1]._tbl

    # ---- 1. 摘要末尾追加 ----
    p_abs = find_para(doc, "摘要—")
    abs_runs = p_abs.findall(W + "r")
    last = abs_runs[-1]
    r = p_abs.makeelement(W + "r", {})
    rPr = last.find(W + "rPr")
    if rPr is not None:
        r.append(copy.deepcopy(rPr))
    t = r.makeelement(W + "t", {})
    t.text = ("作为课程内的完整闭环，本文同期以 Lean 4 为 MiniLang 的内核子集建立了全称"
              "定理——表达式优化的语义等价、解释器与大步语义的双向一致、编译到栈式虚拟机的"
              "终态一致——把正文的手工推演升级为机器校验的证明。")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    last.addnext(r)

    # ---- 2. 引言（5）补半句 ----
    p5 = find_para(doc, "（5）如何用 MiniLang 的线性 TAC")
    done = False
    for r in reversed(p5.findall(W + "r")):
        t_el = r.find(W + "t")
        if t_el is not None and t_el.text and t_el.text.endswith("。"):
            t_el.text = t_el.text[:-1] + "；其中表达式级优化与编译路径已同期升级为 Lean 全称定理（见第 VI 章）。"
            done = True
            break
    assert done, "引言(5) 追加失败"

    # ---- 3. V 末段改写（保留前文，替换末句）----
    p_vend = find_para(doc, "两次推演只说明")
    old = para_text(p_vend)
    needle = "两次推演只说明相应案例在给定假设下保持可观察行为，不等于对 MiniLang 优化器的一般性证明。"
    assert needle in old, old[-90:]
    new_tail = ("两次推演只说明相应案例在给定假设下保持可观察行为，不构成一般性证明；其中常量"
                "折叠与代数化简的等价性已由本文同期的 Lean 形式化内核升级为全称定理（定理 1，"
                "见第 VI 章），而常量传播与路径合并仍为手工论证。")
    set_single_run_text(p_vend, old.replace(needle, new_tail))

    # ---- 4. 新增第六章（插入在原 VI 局限章标题之前）----
    anchor = p_h1  # 原 “VI. 局限…” 段元素

    def ins(el):
        anchor.addprevious(el)

    # 4.1 章标题
    ins(clone_para(p_h1, [("VI. MiniLang 内核的形式化验证", p_h1.findall(W + "r")[0])]))
    # 4.2 引言段
    ins(clone_para(p_body, [(
        "第 V 章的两个案例以手工推演说明语义保持条件。本文同期把这些关键环节升级为机器校验的"
        "证明：在课程项目的 lean/ 目录实现了一个与 MiniLang 同语义的 Lean 4 形式化内核（仅依赖"
        "核心库，不引入 Mathlib），按四阶段组织——表达式求值引擎、优化通道、大步操作语义与栈式"
        "虚拟机编译器。内核的求值域约定与第 II 章的观察模型一致：eval 只对算术节点有意义（布尔"
        "节点返回 0），beval 只对布尔节点有意义（算术节点返回 false），良形性由前端类型检查保证。"
        "本节陈述定理（定理 1–3），其与图 1 结论强度的对应及边界见 B 节与表 4。",
        first_run_rPr(p_body))]))
    # 4.3 A 节
    ins(clone_para(p_h2, [("A. 定理陈述", p_h2.findall(W + "r")[0])]))
    ins(clone_para(p_body, [(
        "定理 1（优化等价性）　对任意环境与表达式，优化后的求值结果与原表达式严格相等："
        "∀ env e, eval (optimize e) env = eval e env。optimize 实现常量折叠与代数化简"
        "（Add (Const 1) (Const 2) 折叠为 Const 3、Add e (Const 0) → e、乘 0/乘 1 消去等），"
        "是案例 A 中折叠与代数化简环节的全称版。证明按表达式结构归纳：重写规则提取为构造器"
        "辅助函数，先对每个辅助函数证明对任意操作数成立的声音性引理，主定理仅需改写归纳假设。",
        first_run_rPr(p_body))]))
    ins(clone_para(p_body, [(
        "定理 2（解释器一致性）　燃料制解释器与大步操作语义互为充要：凡语义能推导出终态 σ′，"
        "解释器必在某个燃料量下到达同一终态，反之亦然。大步操作语义以归纳命题给出七条规则"
        "（skip、赋值、顺序、条件真/假、循环结束/迭代）；燃料与工程虚拟机的步数上限"
        "（默认 10,000,000）同一思想。",
        first_run_rPr(p_body))]))
    ins(clone_para(p_body, [(
        "定理 3（编译正确性）　对任意语句与起始环境，若源程序由大步语义推导出终态 σ′，则其"
        "编译产物在栈式虚拟机上执行到停机时的最终内存状态恰为 σ′（栈为空、变量环境为 σ′）。"
        "证明采用组合式不变式：对任意前后缀，语句的机器码把程序计数器从边界起点恰好推进到边界"
        "终点且栈内容守恒，对语义推导归纳；While 循环的回边由循环自身的归纳假设闭合。",
        first_run_rPr(p_body))]))
    # 4.4 B 节
    ins(clone_para(p_h2, [("B. 与图 1 结论强度的对应及边界", p_h2.findall(W + "r")[0])]))
    ins(clone_para(p_body, [(
        "按图 1 的分级，表 4 给出各定理与结论强度的对应。定理 1 把案例 A 中折叠与代数化简环节"
        "的结论从手工推演升级为规则与分析验证级的全称版；定理 2 说明执行器与语义规格精确一致；"
        "定理 3 在内核子集上达到整编译器证明的层级——源语义、编译器与目标机被同一定理约束，"
        "对应 CompCert 在整个编译器上的定位[1]。",
        first_run_rPr(p_body))]))
    # 4.5 表 4 题注 + 表
    ins(clone_para(p_cap1, [("表 4", p_cap1.findall(W + "r")[0])]))
    ins(clone_para(p_cap2, [("内核定理与图 1 结论强度的对应（自绘）", p_cap2.findall(W + "r")[0])]))
    rows_data = [
        ["定理", "结论（摘要）", "对应图 1 层级", "覆盖边界"],
        ["optimize_sound", "优化后求值与原表达式严格相等", "规则与分析验证（全称版）",
         "仅表达式折叠与代数化简；不含数据流传播"],
        ["eval_iff_runF", "解释器与大步语义互为充要", "语义规格与执行器一致", "内核语句层"],
        ["compile_correct", "VM 终态与源语义终态一致", "整编译器证明（内核子集）",
         "内核 ISA；无函数调用；数学整数"],
        ["（未覆盖）", "常量传播、路径合并、CSE/DCE、i64 回绕", "—",
         "手工论证 / 差分测试 / 展望"],
    ]
    tbl2_el = doc.tables[1]._tbl
    ins(build_table4(tbl2_el, rows_data))
    ins(clone_para(p_body, [(
        "边界必须明确：证明对象是内核子集，不是 minilang/ 的 Python 优化器。案例 A 的常量传播"
        "（数据流事实的增量推导）与案例 B 的 OVERDEFINED 合并仍未形式化；内核无函数调用、采用"
        "数学整数（无 i64 回绕）；CSE 与死代码删除未纳入定理。Python 优化器的整体正确性仍以"
        "双模式差分测试与回归测试作工程验证。",
        first_run_rPr(p_body))]))

    # ---- 5. 原章号顺延 VI→VII、VII→VIII、VIII→IX ----
    for old, new in (
        ("VI. 局限与对 MiniLang 的启示", "VII. 局限与对 MiniLang 的启示"),
        ("VII. 课程指定材料背景：语音分离研究概述", "VIII. 课程指定材料背景：语音分离研究概述"),
        ("VIII. 总结", "IX. 总结"),
    ):
        set_single_run_text(find_para(doc, old), new)

    # ---- 6. 原 VI 末段改写（第一步已完成）----
    p_first = find_para(doc, "对 MiniLang 而言，可借鉴的第一步")
    set_single_run_text(p_first,
        "对 MiniLang 而言，第 VI 章描述的第一步已经完成：本文作者同期以 Lean 4 实现了形式化"
        "内核，把每条指令的输入输出与副作用写进机器校验的定义，并为表达式优化、解释器与编译器"
        "建立了全称定理（定理 1–3）。沿第 IV 章的评估口径，其证据边界同样清晰：证明对象是内核"
        "子集——数据流传播、OVERDEFINED 合并、CSE/DCE 与 i64 回绕仍未形式化，Python 优化器的"
        "整体正确性仍以差分测试与回归测试验证。下一步是把语句级数据流分析（第 V 章案例 B）与 "
        "i64 回绕语义纳入同一证明框架。")

    # ---- 7. 总结新增（6） ----
    p_wrap = find_para(doc, "综合来看，这类工作")
    ins_el = clone_para(p_body, [(
        "（6）作为课程内的完整闭环，本文作者同期以 Lean 4 为 MiniLang 的内核子集建立了全称"
        "定理：表达式优化等价（定理 1）、解释器与大步语义双向一致（定理 2）、编译到栈式虚拟机的"
        "终态一致（定理 3）。证明对象限于内核子集——数据流传播、路径合并、CSE/DCE 与 i64 回绕"
        "仍按第 VII 章的边界处理；这把第 V 章的手工推演升级为机器校验的证明，同时（1）—（4）的"
        "结论保持不变。",
        first_run_rPr(p_body))])
    p_wrap.addprevious(ins_el)

    doc.save(str(DOCX))
    print("paper content updated:", DOCX)


if __name__ == "__main__":
    main()

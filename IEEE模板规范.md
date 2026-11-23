# IEEE Transactions / 期刊论文模板规范（2022 版）

> 依据教师提供的官方模板文件 `Transactions-template-and-instructions-on-how-to-create-your-article-formatted (4) 2.docx` 逐项提取，所有数值均来自模板内部定义（Word 单位 twips：1 twip = 1/20 pt，1 inch = 1440 twips）。
>
> 本文件用于指导中文课程论文按 IEEE Transactions 格式排版。

---

## 1. 概述

该模板是 IEEE 面向 **Transactions、Journals 与 Letters** 的投稿用 Word 模板（2022 版）。需要明确三点性质：

1. **它是投稿模板，不是最终出版模板。** IEEE 声明会做最终排版，因此作者提供的版式与正式发表版可能不同。
2. **它是英文期刊格式。** 正文默认 Times New Roman，标题、摘要、参考文献均按英文期刊惯例。中文论文套用该模板时，需保留版式而替换语言标记（见第 13 节）。
3. **它没有封面。** 期刊论文格式为「标题 → 作者 → 摘要 → 关键词 → 正文」，不设学号/姓名/专业/班级封面页。

模板文件结构：共 229 段、0 张表格、2 个节（Section）。

---

## 2. 页面与分栏

### 2.1 纸张与边距

| 项 | 值（twips） | 换算 |
|---|---:|---|
| 纸张宽度 `w:pgSz w:w` | 12240 | 8.5 in = **21.59 cm** |
| 纸张高度 `w:pgSz w:h` | 15840 | 11 in = **27.94 cm** |
| 上边距 `w:top` | 1008 | 0.70 in = **1.78 cm** |
| 下边距 `w:bottom` | 1008 | 0.70 in = **1.78 cm** |
| 左边距 `w:left` | 936 | 0.65 in = **1.65 cm** |
| 右边距 `w:right` | 936 | 0.65 in = **1.65 cm** |
| 页眉距边界 `w:header` | 432 | 0.30 in = 0.76 cm |
| 页脚距边界 `w:footer` | 432 | 0.30 in = 0.76 cm |
| 装订线 `w:gutter` | 0 | — |

> 纸张为 **US Letter（21.59 × 27.94 cm）**，不是 A4（21.0 × 29.7 cm）。这是最容易漏掉的一条。

**正文可用宽度** = 12240 − 936 − 936 = **10368 twips = 18.29 cm**。

### 2.2 分节与分栏

模板分为 **2 个节**，均使用连续分节符（`w:type="continuous"`）：

| 节 | 内容 | 分栏 | 栏宽定义 |
|---|---|---|---|
| **第 1 节** | 标题 + 作者行（跨通栏） | 单栏 | `w:cols w:space="288"`（无 num 属性即单栏） |
| **第 2 节** | 摘要及之后全部正文 | **双栏** | `w:num="2" w:space="720" w:equalWidth="0"`<br>`<w:col w:w="5040" w:space="288"/>`<br>`<w:col w:w="5040" w:space="0"/>` |

换算：

- **单栏宽度 = 5040 twips = 3.5 in = 8.89 cm**
- **栏间距（装订缝）= 288 twips = 0.20 in = 0.51 cm**
- 校验：5040 + 288 + 5040 = 10368 twips ✔

> 关键结构：**标题与作者占满通栏**，从摘要开始进入双栏。若把标题也放进双栏，或把摘要放在单栏，均不符合模板。

两个节均设置 `w:pgNumType w:start="1"`。第 2 节另有 `w:footnotePr/w:numRestart="eachSect"`（脚注每节重新编号）。

---

## 3. 字体与字号总表

### 3.1 文档默认字体

`w:docDefaults` 规定：

```xml
<w:rFonts w:ascii="Times New Roman" w:eastAsia="Times New Roman"
          w:hAnsi="Times New Roman" w:cs="Times New Roman"/>
<w:lang w:val="en-US" w:eastAsia="en-US" w:bidi="ar-SA"/>
```

即四个字体槽位全部为 **Times New Roman**，语言为美式英语。

> **中文论文必改项**：`w:eastAsia` 必须改为中文字体（如「宋体」），否则中文会触发字体回退，显示异常。西文仍保留 Times New Roman。

### 3.2 各元素字号

| 元素 | 字号 | 字体样式 | 对齐 |
|---|---:|---|---|
| 论文标题（Title） | **24 pt**（`sz=48`） | Times New Roman，常规 | 居中 |
| 作者行 | **11 pt**（`sz=22`） | Times New Roman；IEEE 会员身份等用斜体 | 居中 |
| 摘要正文 | **9 pt**（`sz=18`） | **加粗**；`Abstract` 标签加粗斜体 | 两端对齐 |
| 关键词 | **9 pt**（`sz=18`） | **加粗**；`Index Terms` 标签加粗斜体 | 两端对齐 |
| 一级标题 | 10 pt（继承默认） | **小型大写 smallCaps**，`kern=28` | 居中 |
| 二级标题 | 10 pt | **斜体** | 左对齐 |
| 三级标题 | 10 pt | 斜体 | 左对齐 |
| 正文 | **10 pt** | Times New Roman 常规 | 两端对齐 |
| 首字下沉字母 | **48.5 pt**（`sz=97`） | smallCaps | — |
| 图题、表题 | **8 pt** | Times New Roman | 居中 |
| 参考文献条目 | **8 pt** | Times New Roman | 两端对齐 |
| 作者简介 | 8–9 pt | — | — |

---

## 4. 段落格式（缩进、行距、间距）

### 4.1 样式定义（`word/styles.xml`）

| 样式 ID | 名称 | 段落属性 | 字符属性 |
|---|---|---|---|
| `Normal` | Normal（默认） | 无显式定义 | 无显式定义（继承 10 pt） |
| `Title` | Title | `framePr w=9360 hSpace=187 vSpace=187 wrap=notBeside vAnchor=text hAnchor=page xAlign=center y=1`；`jc=center` | `kern=28`；`sz=48` |
| `Heading1` | heading 1 | `keepNext`；`spacing before=240 after=80`；`jc=center`；`outlineLvl=0` | **`smallCaps`**；`kern=28` |
| `Heading2` | heading 2 | `keepNext`；`spacing before=120 after=60`；`outlineLvl=1` | **`i`（斜体）** |
| `Heading3` | heading 3 | `keepNext`；`numPr ilvl=2`；`outlineLvl=2` | **`i`** |
| `Text` | Text（自定义） | `widowControl=0`；`spacing line=252 lineRule=auto`；`ind firstLine=202`；`jc=both` | — |

> 注：Heading 2/3 的样式里虽含 `numPr`，但模板正文的实际段落用 `numId=0` 关闭了自动编号，**编号（I. / A. / 1)）是手工输入的文本**。详见第 5 节。

### 4.2 实际段落的直接格式

| 元素 | 缩进 | 行距 | 段前/段后 | 对齐 |
|---|---|---|---|---|
| 标题 | — | 默认 | — | 居中 |
| 作者行 | — | 默认 | — | 居中 |
| 摘要 | 首行缩进 **202 twips（0.36 cm）** | 默认 | 段前 **20 twips（1 pt）** | 两端对齐 |
| 关键词 | 无缩进 | 默认 | — | 两端对齐 |
| 正文段落 | 首行缩进 **270 twips（0.48 cm）** | `line=252, lineRule=auto` → **1.05 倍** | — | 两端对齐 |
| 正文（`Text` 样式） | 首行缩进 202 twips | 1.05 倍 | — | 两端对齐 |
| 首字下沉段 | `framePr dropCap=drop lines=3 wrap=around`；`spacing line=724 exact`；`textAlignment=baseline` | 固定 724 twips（36.2 pt） | — | 两端对齐 |

> **`widowControl=0`**（关闭孤行控制）是模板正文段落的普遍设置。

---

## 5. 标题体系与编号

### 5.1 编号规则（模板 `numbering.xml` 定义的多级列表）

| 级别 | 编号格式 | 示例 | 缩进 |
|---|---|---|---|
| 1 | 大写罗马数字 + 点 | `I.`、`II.`、`III.` | 左 0，首行 0 |
| 2 | 大写字母 + 点 | `A.`、`B.`、`C.` | 左 0，首行 0 |
| 3 | 阿拉伯数字 + 右括号 | `1)`、`2)` | 左 0，首行 0 |
| 4 | 小写字母 + 右括号 | `a)`、`b)` | 左 720，悬挂 720 |
| 5 | 括号数字 | `(1)`、`(2)` | 左 1152，悬挂 720 |
| 6 | 括号小写字母 | `(a)`、`(b)` | 左 1872，悬挂 720 |

### 5.2 实际用法

- **一级标题**：`I. INTRODUCTION` —— 全部大写文字 + `Heading 1` 样式（样式自带 smallCaps，故小写输入也会显示为小型大写）；**居中**。
- **二级标题**：`A. Abbreviations and Acronyms` —— 首字母大写其余小写，仅标题首字母大写（sentence case）；**左对齐、斜体**；只有编号斜体或整体斜体均可，模板中编号与标题文字同用 Heading 2 样式。
- **三级标题**：`1) ...` 形式，斜体。

> 编号与标题之间为一个空格。模板中「I. 」与「A. 」均为**文本**，不是自动编号域。

---

## 6. 标题块与作者行（第 1 节）

结构顺序：

1. **论文标题** —— `Title` 样式，24 pt，居中。可含换行副标题。
2. **作者行** —— 11 pt，居中。格式：`名 姓, 会员等级, 名 姓, ...`；IEEE 会员等级（Fellow, Member, Senior Member）用斜体。
3. 单作者时直接写作者名。

> IEEE 正式模板中作者单位以下标脚注形式给出；课程论文可简化为在作者行下用括号注明专业/班级/学号。

---

## 7. 摘要与关键词

均为**行内标签 + 正文**的形式，**没有独立标题行**。

### 7.1 摘要

```text
Abstract—摘要正文……
```

- `Abstract` 加粗 **且** 斜体
- 破折号 `—`（em dash）加粗、非斜体
- 摘要正文：**加粗、9 pt**、两端对齐、首行缩进 202 twips
- 位置：第 2 节（双栏）的最开头

### 7.2 关键词

```text
Index Terms—关键词1, 关键词2, 关键词3.
```

- `Index Terms` 加粗 **且** 斜体
- 破折号加粗
- 关键词正文：**加粗、9 pt**、两端对齐、无缩进
- 关键词按**字母顺序**排列，逗号分隔，末词后加句点

---

## 8. 首段首字下沉（Drop Cap）

正文第一段使用首字母下沉：

```xml
<w:framePr w:dropCap="drop" w:lines="3" w:wrap="around"/>
<w:spacing w:line="724" w:lineRule="exact"/>
<w:textAlignment w:val="baseline"/>
<w:rPr><w:smallCaps/><w:position w:val="-9"/><w:sz w:val="97"/></w:rPr>
```

- 下沉字母占 **3 行**高度
- 字号 **48.5 pt**
- 文字为 smallCaps，垂直位置 −9（下沉）
- 段落行距固定 724 twips

> 中文论文不建议做首字下沉（中文字符下沉不符合中文排版习惯，且会破坏段首缩进对齐）。

---

## 9. 正文

- 样式：`Normal` 或自定义 `Text`
- 字号 10 pt，Times New Roman
- 两端对齐（`jc=both`）
- 首行缩进 270 twips（0.48 cm）或 202 twips（0.36 cm）
- 行距 1.05 倍（`line=252 lineRule=auto`）
- 关闭孤行控制（`widowControl=0`）
- 段前段后为 0

---

## 10. 图表规范

### 10.1 尺寸限制

| 类型 | 宽度 |
|---|---|
| 单栏图 | **8.89 cm**（3.5 in / 88 mm / 21 picas） |
| 通栏图 | **18.29 cm**（7.16 in / 181 mm / 43 picas） |
| 作者照片 | 25.4 mm × 31.75 mm |

> 图表可分为单栏宽或通栏宽两种；超出通栏宽度的图不可用。

### 10.2 表题（Caption）

- 置于**表格上方**
- 两行居中：
  ```
  TABLE I
  This is a Sample of a Table Title
  ```
- `TABLE I` 使用**大写罗马数字**，与「TABLE」同为小型大写
- 字号 **8 pt**
- 表格本体：三线表风格（IEEE 正式出版会重排，投稿时保持简洁边框即可）

### 10.3 图题（Caption）

- 置于**图下方**
- 格式：`Fig. 1. 图题文字.`
- 字号 **8 pt**，居中
- 多分图时子图标签在子图下方居中，8 pt Times New Roman

### 10.4 正文引用写法

- 引用图：一律用缩写 **`Fig.`**，**即使位于句首也不用全称**。
- 引用表：**不缩写**，写 `Table I`。
- 示例：`As shown in Fig. 1, ...` / `Table II lists ...`

### 10.5 图表文件格式与分辨率

- 矢量图：`.EPS` / `.PDF` / `.PS`，字体须嵌入或转曲（outline）
- 位图：彩色/灰度图 ≥ 300 dpi；线条图（line art）≥ 600 dpi；组合图 ≥ 600 dpi
- 色彩空间：RGB 或 CMYK；灰度图用 grayscale
- 图内允许字体：Times New Roman、Helvetica、Arial、Cambria、Symbol

---

## 11. 公式

- 使用 Microsoft 公式编辑器或 MathType 录入
- 编号连续，**括号置于右页边**（栏的右边缘）
- 示例：`Bp + H2 = 40.    (1)`
- 公式前须定义符号，或紧随其后定义
- 变量用斜体（如 *T* 表示温度）

---

## 12. 参考文献

### 12.1 版式

- 标题 `References` **居中**
- 字号 **8 pt**
- 编号 `[1]` 置于**左顶格，形成独立一列**，正文悬挂缩进超出编号列（模板 `numPr`：`left=990 twips, hanging=360 twips`）
- 正文引用：方括号数字置于标点**内**侧；多篇连引写作 `[1], [3]–[5]`

### 12.2 期刊论文

```text
J. K. Author, "Name of paper," Abbrev. Title of Periodical, vol. x, no. x, pp. xxx-xxx, Abbrev. Month, year, doi: 10.1109.XXX.1234567.
```

**使用文章编号（article number）的期刊：**

```text
J. K. Author, "Name of paper," Abbrev. Title of Periodical, vol. x, no. x, Abbrev. Month, year, Art. no. xxxxx, doi: 10.1109.XXX.1234567.
```

示例：

```text
J. U. Duncombe, "Infrared navigation—Part I: An assessment of feasibility," IEEE Trans. Electron Devices, vol. ED-11, no. 1, pp. 34–39, Jan. 1959, doi: 10.1109/T-ED.1959.28734.
E. P. Wigner, "Theory of traveling-wave optical laser," Phys. Rev., vol. 134, pp. A635–A646, Dec. 1965.
P. Kopyt et al., "Electric properties of graphene-based conductive layers from DC up to terahertz range," IEEE THz Sci. Technol., to be published, doi: 10.1109/THZ.2016.2549363.
```

### 12.3 图书

```text
J. K. Author, "Title of chapter in the book," in Title of Published Book, xth ed. City of Publisher, (only U.S. State), Country: Abbrev. of Publisher, year, ch. x, sec. x, pp. xxx–xxx.
```

示例：

```text
G. O. Young, "Synthetic structure of industrial plastics," in Plastics, 2nd ed., vol. 3, J. Peters, Ed. New York, NY, USA: McGraw-Hill, 1964, pp. 15–64.
W.-K. Chen, Linear Networks and Systems. Belmont, CA, USA: Wadsworth, 1993, pp. 123–135.
```

### 12.4 会议论文

```text
J. K. Author, "Title of paper," in Abbreviated Name of Conf., City of Conf., Abbrev. State (if given), Country, year, pp. xxxxxx.
```

示例：

```text
D. B. Payne and J. R. Stern, "Wavelength-switched passively coupled single-mode optical network," in Proc. IOOC-ECOC, Boston, MA, USA, 1985, pp. 585–590.
D. Ebehard and E. Voges, "Digital single sideband detection for interferometric sensors," presented at the 2nd Int. Conf. Optical Fiber Sensors, Stuttgart, Germany, 1984.
```

### 12.5 手册

```text
Name of Manual/Handbook, x ed., Abbrev. Name of Co., City of Co., Abbrev. State, Country, year, pp. xxx-xxx.
```

### 12.6 报告

```text
J. K. Author, "Title of report," Abbrev. Name of Co., City of Co., Abbrev. State, Country, Rep. xxx, year.
```

### 12.7 电子文档

```text
Issuing Organization. (year, month day). Title. [Type of medium]. Available: site/path/file
```

### 12.8 专利

```text
J. K. Author, "Title of patent," U.S. Patent x xxx xxx, Abbrev. Month, day, year.
```

### 12.9 学位论文

```text
J. K. Author, "Title of thesis," M.S. thesis, Abbrev. Dept., Abbrev. Univ., City of Univ., Abbrev. State, year.
J. K. Author, "Title of dissertation," Ph.D. dissertation, Abbrev. Dept., Abbrev. Univ., City of Univ., Abbrev. State, year.
```

### 12.10 未发表文献

```text
J. K. Author, private communication, Abbrev. Month, year.
J. K. Author, "Title of paper," unpublished.
J. K. Author, "Title of paper," to be published.
```

arXiv 示例：

```text
B. Smith, "An approach to graphs of linear forms," 2014, arXiv:2105.02824.
```

### 12.11 标准

```text
Title of Standard, Standard number, date.
Title of Standard, Standard number, Corporate author, location, date.
```

### 12.12 数据集与代码

```text
Author, Date, Year. "Title of Dataset," distributed by Publisher/Distributor, http://url.com
Author, Date published or disseminated, Year. "Complete title, including ed./vers.#," distributed by Publisher/Distributor, http://url.com
```

### 12.13 题名大小写规则

- 除图书外，**文章题名只大写第一个词**，专有名词与元素符号除外。
- 期刊名使用**缩写**并斜体。

---

## 13. 页眉与页脚

### 13.1 页眉

模板页眉内容：

```text
<3> REPLACE THIS LINE WITH YOUR MANUSCRIPT ID NUMBER (DOUBLE-CLICK HERE TO EDIT) <   3>
```

- 含 `PAGE` 域（当前页码）
- 该行是**投稿用稿件编号占位**，正式发表时由 IEEE 替换
- 课程论文若不需要，应删除或替换为论文标题

### 13.2 页脚

模板**无页脚内容**。

---

## 14. 脚注

- 脚注用上标数字单独编号（插入 → 脚注）
- 脚注正文置于**引用所在栏的底部**，不得置于文末
- 第 2 节设置 `numRestart=eachSect`：脚注每节重新编号

---

## 15. 章节完整性要求

模板明确说明：

- **结论（Conclusion）不是必需章节**；若有，不得复述摘要内容。
- **附录（Appendix）** 位于致谢之前。
- **致谢（Acknowledgment）** 拼写为美式英语，无第二个 e；多个致谢仍用单数标题。
- **作者简介（Biography）** 视期刊要求提供，会议论文通常不要求。

---

## 16. 中文论文套用该模板的处理要点

模板面向英文，中文论文需做以下适配，其余版式保持不动：

| 项目 | 处理方式 |
|---|---|
| `w:eastAsia` 字体 | 由 Times New Roman 改为 **宋体**；西文仍用 Times New Roman |
| 语言标记 | `w:lang w:eastAsia` 改为 `zh-CN` |
| 标题编号 | 保留 `I.` / `A.` / `1)` 体系，编号后接中文标题（如 `I. 引言`） |
| 摘要 | 保留 `摘要—` 行内标签形式（加粗斜体 + 破折号 + 加粗 9 pt 正文） |
| 关键词 | 保留 `关键词—` 行内标签形式 |
| 首字下沉 | 不启用（中文段首下沉不符合排版习惯） |
| 图题 | `Fig. 1` 改为 `图 1`，仍置于图下方、8 pt、居中 |
| 表题 | `TABLE I` 改为 `表 1`，仍置于表上方、8 pt、居中 |
| 参考文献 | 保留 IEEE 数字编号与悬挂缩进，条目按 IEEE 格式书写 |
| 页面 | 保持 Letter 纸张、双栏、18.29 cm 版心 |
| 页眉 | 删除稿件编号占位，或替换为论文标题 |

---

## 17. 常见错误清单

- ❌ 用 A4 纸（应为 US Letter 21.59 × 27.94 cm）
- ❌ 全文双栏（标题与作者必须通栏单栏）
- ❌ 摘要加独立标题行（应为 `Abstract—` 行内标签）
- ❌ 摘要未加粗或字号非 9 pt
- ❌ 一级标题未居中、未使用 smallCaps
- ❌ 二级标题未斜体
- ❌ 正文用 12 pt 或 1.5 倍行距（应为 10 pt、1.05 倍）
- ❌ 参考文献字号非 8 pt、编号未悬挂缩进
- ❌ 正文引用图时写「Figure」而非「Fig.」
- ❌ 表题写在表格下方（应在**上方**）
- ❌ 图题写在图上方（应在**下方**）
- ❌ 单栏图宽度超过 8.89 cm
- ❌ 保留 `REPLACE THIS LINE WITH YOUR MANUSCRIPT ID NUMBER` 未删除
- ❌ 中文未设置 eastAsia 字体，导致字体回退
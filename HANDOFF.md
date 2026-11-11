# MiniLang Compiler 项目交接

## 项目依据

- 需求文档：[MiniLang-Compiler-Spec.md](MiniLang-Compiler-Spec.md)
- 实现语言：Python 3.11+，仅使用标准库。
- 范围：MiniLang 编译器、静态语义、TAC/CFG、优化、字节码验证器、栈式 VM、CLI 和本机图形化工作台。图形页面是用户新增的 v1 硬性要求；交互式 AST/CFG 图仍属于可选后续项目。

## 开发计划

1. 基础设施：包结构、源码位置、稳定诊断、词法分析。
2. 前端语法：不可变 AST、递归下降语句解析、Pratt 表达式解析。
3. 语义：函数预收集、作用域/类型/槽分配、确定赋值、返回路径。
4. TAC/CFG：表达式与控制流降级、短路求值、CFG 校验与转储。
5. 后端：字节码模型/序列化/验证器、VM 调用帧与运行时诊断。
6. 正确性：覆盖各阶段的测试与端到端语义检查。
7. 优化：数据流、常量折叠/传播、活跃性、CSE、DCE、CFG 清理。
8. 发布整理：CLI、示例、README、稳定输出与兼容性说明。
9. 图形化工作台：本机 React 页面、CodeMirror 编辑器、Python 本地 API 桥、诊断/运行输出/产物查看与字节码下载。

每个阶段按规格 §15.1 的交付门验收；开发时更新本文件状态与下一步。

## 当前进度

- 状态：编译器核心和 v1 本机图形工作台均已实现并通过本轮验收。
- 已阅读完整需求文档并确认目录初始状态仅有规格文档。
- 当前阶段：阶段 1–9 均已完成；工作台的 API、UI、打包和验收状态见下方分步记录。
- 已创建源码/诊断/Token/AST/parser/types/symbols/sema/TAC/CFG/lowering/dataflow/optimizer/bytecode/verifier/VM/API/CLI 模块。
- Lexer 已覆盖 ASCII 标识符/关键字、十进制整数范围、字符串转义、注释、运算符及位置跨度；快速导入/词法冒烟检查通过（`int main(){ return 1; }` 得到 10 个 token 且无诊断）。
- Parser 已支持规格语法中的函数、参数、块、局部声明、赋值、条件/循环、返回、空语句、调用及一元/二元表达式；递归 factorial + main 样例词法和解析均无诊断。
- 按规格允许词法层接收 `2^63` 作为候选字面量，由后续语义层只在一元负号直接操作数位置认可为 `INT64_MIN`。
- 语义阶段已支持函数签名预收集/前向调用、main 验证、嵌套词法作用域与遮蔽、类型/调用检查、确定赋值分支交汇、确定性局部槽分配、非 void 返回路径检查，以及 `INT64_MIN` 字面量规则；内置 `print` 做特殊调用检查。
- TAC/CFG 已支持函数槽读写、算术/比较、调用、print、if/while/return、短路 `&&`/`||` 的分支降级、合成 exit、前驱/后继关系、结构校验和文本转储。
- 后端支持 v1 小端字节码模型/容器往返、结构及栈类型/初始化数据流验证、显式调用帧 VM、递归/输出/步骤限制和有符号算术规则。`compile_source` 的字节码由最终 ModuleIR 汇编产生，优化模式改写后的指令与 CFG 清理会进入产物；TAC 表达式临时值通常直接映射到 VM 操作数栈。
- `bytecode.assemble(ModuleIR)` 始终以传入的 IR 为权威输入，保留的 TypedProgram provenance 不再绕过优化结果。新增测试对比 compile API 输出与同一 IR 的独立汇编字节，并确认优化分支移除了不可达除零路径。无法直接栈化的重复寄存器引用走确定性的类型化 spill-slot 回退。
- 优化器有确定性 CFG liveness、常量传播（含跨块的寄存器/槽常量状态与常量分支裁剪）、基本块内常量折叠/CSE、DCE、不可达块清理、顺序块跳转清理及有界固定点；潜在陷阱 DIV/MOD 与副作用指令保留。另提供通用有界数据流求解器。
- CLI `check/compile/run`、`--no-opt`、AST/IR/bytecode dump、两个示例、`pyproject.toml` 和 README 已加入。示例 CLI check/run/compile 均成功；factorial 输出 `720`，control_flow 输出 `sum is ten`。
- 规格回查期间修正了短路右操作数的确定赋值可达性、literal bool 条件的可达性/返回证明，以及未优化 `while(true)` 的 CFG 退出边；编译诊断保留 filename 和 source span。
- 新增 loop/diamond 数据流方程测试，发现并修复 liveness 对 terminator use 未扣除本块 def 的错误；补充调用参数顺序、void 输出和未使用除零仍须保留的运行时陷阱测试。
- 常量传播现在在迭代上限耗尽时显式报不收敛，不再使用近似状态继续改写。新增源编译确定性字节码检查；运行时诊断显式标记 source location 当前不可用。
- 语义可达性常量求值扩展到纯常量算术、比较、相等和布尔表达式，并遵循 wrap/division trap 规则；`if(1<2)` 和 `while(3*2==6)` 的返回路径判断已有回归覆盖。
- AST 对括号内整数字面量保留分组标记，确保 `-2^63` 仅在负号直接作用于字面量时接受；`-(2^63)` 现在稳定报范围诊断。
- 整数溢出验收改为检查打印出的 `INT64_MIN`，并在优化/未优化两模式核对正负除数下的 truncating division 与 remainder 符号。
- 规格边界回查明确 `INT64_MIN / -1` 陷阱只针对除法；余数公式在 `INT64_MIN % -1` 时结果为 `0`。VM、优化器及语义常量求值已统一；`/0`、`%0` 均保留运行时陷阱，双模式有回归覆盖。
- VM `RunResult.exit_code` 保留 main 的有符号语言结果（包含负数）；CLI 将其返回给宿主进程边界处理，不在 VM 内夹断。新增 CLI 单元测试用 mock 注入源代码，不写项目外临时文件。
- Pratt parser 的高低优先级、左结合和 chained comparison 类型拒绝现在有结构化 AST/语义断言。
- 循环语义回归确认 while 体可能执行零次，体内赋值不建立循环后 definite assignment；不恒真的循环体 return 也不能证明函数没有 fallthrough。
- 增加稳定诊断码验收，覆盖重复函数、未解析变量/函数、调用 arity/type mismatch、非法相等类型和错误 return 形状。
- 新增端到端 conformance 语料，在优化/未优化两种模式验证互递归、作用域遮蔽、字符串相等、布尔输出、循环条件重复、void fallthrough 和短路跳过运行时陷阱；补齐全部比较运算、一元运算、空字符串及 Unicode 标量字符串相等的双模式对照。
- 字节码 verifier 当前检查常量/类型元数据、长度与指令解码、边界/索引、栈高度与精确类型、局部初始化、调用签名和 max stack；编码前拒绝超限而不截断，API 将编码限额错误返回为诊断。
- 扩充验收时又修正了优化 CFG 在常量分支改写后的可达性计算，并让 CSE 在槽写入/调用边界清空；新增字符串、`INT64_MIN`、不可达读取和无限循环返回用例。
- `TypedProgram` 现在保留不可变 `SourceMap` 和只读侧表。Lexer 对超长数字字面量稳定返回范围诊断；parser 能安全接受空 Token 流和缺失 EOF 的流。
- Parser 顶层错误恢复和语义跨函数诊断累积各有回归；字节码反序列化测试覆盖一个有效容器的所有严格截断前缀及超大常量计数拒绝。
- TAC 汇编器新增基于寄存器活跃区间干涉图的确定性 spill-slot 复用；顺序使用的 65,536 个 vregs 已验证可用操作数栈汇编且不占用 local slots。验证器 worklist 改用 deque，避免线性指令流退化为队列头部 O(n) 删除。
- 修正 TAC spill 汇编将可达 `TRAP` 静默编成成功返回的问题：v1 无对应 opcode 时明确拒绝可达 TRAP，不可达块只发结构占位；编译 API 区分 `E_BYTECODE_LIMIT` 和 `E_BYTECODE_INTERNAL`。
- 增加嵌套短路表达式的跨 CFG 栈值保留用例，并给 verifier 加入两条路径以不同栈高度汇合时的拒绝用例。
- 函数表上限验收确认 65,535 项的最后索引为 65,534，超一项报 `E_FUNCTION_LIMIT`；参数上限确认 255 可编码/执行，256 报 `E_PARAM_LIMIT`；local-slot 边界确认 65,535 可序列化，65,536 报 `E_SLOT_LIMIT`。
- 新增优化器 CSE `MOVE` 的端到端手工 TAC 用例；当来源寄存器仍在栈顶且之后还会使用时，栈汇编发 `DUP` 保留原值并创建副本，避免 spill。
- 栈汇编器现在按操作数出现次数统计 vreg 使用；同一栈顶 vreg 被二元运算重复读取或在同一调用中作为多个实参时，按需发 `DUP`，不增加 typed spill slots。原有非栈顶/多处重复引用仍走安全 spill 回退。
- 对已从栈消费的 CSE 源值，栈汇编现在会检查同一基本块内的纯定义链；仅重算无陷阱运算，并确认相关 local 在重算前没有写入。回归覆盖 `ADD → PRINT → CSE MOVE → PRINT` 免 spill，以及 local 被改写时保留旧值并回退 spill。
- 优化差分语料增加参数化的比较/短路/取余/除法分支组合；通用数据流 solver 同时验收前向与后向求解。
- 新增 DCE 回归：无用纯计算从优化 IR 删除，函数调用/print 副作用保留并执行输出。
- `serialize()` 现在在 pack 前验证常量类型/范围、严格 UTF-8、版本、函数签名与槽类型、栈上限和代码长度；并验证程序根对象及参数/槽类型容器形状，拒绝无效内存模型且不泄漏底层类型/Unicode/struct 异常。
- `verify()` 和 VM 入口现在先拒绝错误的程序/函数/常量记录形状、错误版本、非法 UTF-8 及缺少函数名常量池项；损坏的内存模型返回验证诊断，不泄漏属性/哈希异常。
- 字节码指令发射器在 append 前检查函数代码是否超过 u32 长度；汇编按 verifier 测得的操作数栈峰值拒绝超过 u16 限制的函数。边界测试不分配超大缓冲区。
- verifier/decoder 增加常量索引越界、local slot 越界、函数引用越界与损坏返回类型 tag 拒绝回归；容器变异测试覆盖 version、flags、bool tag 和函数名索引，并对短有效容器逐字节翻转每一个 bit，确认 decoder 稳定拒绝或交给 verifier 检查；反序列化提前拒绝超限函数/常量计数及非 bytes 输入。Lexer 拒绝字符串中的非 Unicode scalar surrogate，避免错误常量流到后端。
- Lexer 验收现逐一包含 TokenKind、五种字符串转义、空串、行/块注释、非法字符和未结束字符串/注释诊断。
- `minilang/tests/` 当前 89 项，覆盖前端/语义、source map/只读契约、稳定诊断码、短路、完整比较/一元/字符串标量语义、优化差分、前向/后向 solver、loop/diamond dataflow、端到端互递归/调用顺序、字节码确定性与序列化往返/截断容器/单 bit 和组合字段变异/损坏字段/非法内存模型、非法分支/常量/slot/函数引用/栈汇合/未初始化/类型、除法/余数零除与溢出边界、IR 栈汇编与 spill 回退、重复操作数 DUP、函数/参数/local-slot/code-length/stack 限额、CSE/DCE/受限重算、副作用保留、可达 TRAP 拒绝、Unicode scalar 校验、优化产物一致性、CLI 和 Web API。原有 79 项编译器回归加 10 项本轮 API/CLI 测试；最终 89 项 unittest 与 compileall 通过。
- 后续可选改进：继续扩充优化/未优化差分语料和字节码/数据流不变量；评估降低复杂非栈顶重复引用的 typed local spill。spill 是当前后端的安全回退，不影响已验收的语言结果。二进制不包含调试映射，运行时仅提供函数名/字节码偏移（规格允许 source map 可选）。
- 最近更新：2026-11-11；完成序列化/反序列化边界、单 bit 及组合字段变异、双模式运算对照、重复操作数栈汇编及 `INT64_MIN` 余数边界修正后，已运行上述全量检查。

## 前端 v1 分步实施记录

- 步骤 0（规范核对）：已通读 `FRONTEND-DEV.md`、`MiniLang-Compiler-Spec.md` 与本交接文档。确认工作台须通过 Python 标准库同源服务调用既有 `compile_source`、VM、IR 格式化和字节码序列化；`check/compile/run` 语义与 CLI 参数/输出保持兼容。仓库已有编译器、两个示例和 79 项 Python 回归测试，尚无前端、Web 服务或 Git 元数据。当前 Node 为 24.19.0、Python 为 3.12.4。
- 步骤 1（前端骨架）：完成 `web/` React 19 + TypeScript + Vite 项目、精确版本 `package-lock.json`、固定 127.0.0.1:5173 开发服务器/API 代理和 `minilang/web_static/` 构建目标。首次 `npm ci` 安装 174 个包；Vite 首次沙箱构建遇到 Windows `realpath` EPERM，在授权构建环境复跑成功。安装时曾报告 4 项 npm audit 漏洞，步骤 7 已更新修复版本并确认 0 vulnerabilities。当前骨架通过 TypeScript 构建；尚未实现用户界面和 API。
- 步骤 2（编辑器）：接入 CodeMirror 6，提供行号、撤销/重做、Tab 四空格缩进、括号匹配、当前行提示、行折叠滚动和 MiniLang 关键字/类型/内置 `print`/标识符/整数/字符串/注释/运算符高亮。添加本地 `.ml` 打开、`program.ml` 源码保存及 localStorage 草稿，默认内容为 factorial 示例。已加 2 项 Vitest/Testing Library 行为测试并通过；jsdom 首轮测试出现 CodeMirror 非致命 `getClientRects` 警告，步骤 4 加入测试 shim 后已消除。首次测试发现自定义 token class 映射及 jsdom File.text 差异，均已修复。当前页面仍待接入示例 API、诊断、运行和产物查看。
- 步骤 3（Python 本机服务）：新增 `minilang.web` 标准库 HTTP 服务，固定绑定 `127.0.0.1`；实现 `/api/health`、固定允许列表 `/api/examples`、`/api/compile`、`/api/run`、同源静态资源服务、清晰的缺失构建提示、JSON/字段校验、2 MiB 限额和无堆栈的稳定错误响应。DTO 只调用现有编译 API、IR formatter、serializer 和 VM；AST 由现有 AST dataclass 生成缩进文本。新增 `minilang ui [--port]`，现有 `check/compile/run` 路径和参数未改；`pyproject.toml` 声明静态包资源及安装版示例数据。新增 6 项 Web unittest，连同既有 CLI 兼容测试共 7 项定向测试通过。HTTP 集成测试需临时本机回环 socket，受限沙箱默认拒绝，授权后在 `127.0.0.1` 测试通过。生产 wheel 安装与静态服务验证留待最终验收。
- 步骤 4（API/诊断/运行 UI）：新增有明确 DTO 类型和用户友好错误映射的同源 API client；页面载入 factorial/control_flow 示例，默认 factorial，支持优化开关、源码检查、运行、源码文件打开/保存、本地草稿。结果标签显示诊断、stdout/退出值/运行时诊断及 AST/IR/字节码；诊断根据 1 起始 Unicode code point 行列转换为 CodeMirror UTF-16 offset 并可点击定位。编辑源码或切换优化模式后旧编译产物标记过期且下载禁用；请求期间禁用重复操作，网络错误不会清空源码。前端 7 项 Vitest/RTL 测试通过，`npm run build` 通过；覆盖示例加载、语法高亮、文件打开/草稿、只检查不运行、运行输出、过期下载禁用和友好错误。当前只完成组件级/DOM 测试，真实浏览器流程待最终验收。
- 步骤 5（产物检查与下载）：AST/IR/字节码标签显示 Python API 返回的纯文本；成功且当前源码/优化模式未变时，页面将 Base64 转成 `application/octet-stream` 并下载为 `program.mlbc`。Python API 测试已用现有 `deserialize` 读取响应字节码并由 VM 执行；前端测试验证各产物标签及新鲜编译后的下载名，编辑/切换优化模式后下载禁用。增加点击诊断定位到 astral 字符前方的 Unicode 列回归，以及部分 stdout + runtime trap 显示回归。当前前端 10 项 Vitest/RTL 测试通过，生产 build 通过。当前步骤完成。
- 步骤 6（本地体验/窄屏）：补充 .ml 文件打开和 `program.ml` 源文件保存测试，验证打开的源码会写入 localStorage，并在重新挂载页面时恢复；优化开关变更和可用/禁用下载已有测试。窄屏上下排布、工具栏换行和结果标签横向滚动已通过生产 CSS 构建。前端目前 11 项 Vitest/RTL 测试通过，`npm run build` 通过。本步骤完成；需要继续最终验收、打包安装检查和服务端运行/关闭检查。
- 步骤 7（最终验收）：已用最终锁文件执行 `npm ci`，审计结果 0 vulnerabilities；依赖锁定为 Vite 7.3.8、Vitest 4.1.12（Node 24.19.0）。`npm run test` 13 项通过，`npm run build` 通过；`python -m unittest discover -s minilang/tests -q` 89 项通过，`python -m compileall -q minilang` 通过。`python -m pip install -e .` 成功，安装后的 `minilang.exe --help` 显示新增 `ui` 命令，原有三个命令仍在。该环境的用户级 Python Scripts 目录不在 PATH；README 已记录 `python -m minilang.cli ui` 备用启动方式。干净 wheel 检查确认包含当前静态 index/JS/CSS 与两个允许示例；打包前清理了 setuptools 旧 build 缓存，避免把先前版本的 JS 放进 wheel。
- 已启动真实 `minilang ui` 服务并验证同源页面/JS bundle HTTP 200、health/examples API、factorial 在优化/未优化下均为 `720`/退出 0，control_flow 两种模式均输出 `sum is ten`/退出 10。隔离 headless Edge 实际检查默认 factorial、检查不执行、运行、AST/IR/字节码标签、切换 control_flow、优化模式过期保护及 390px 窄屏布局；另用 Edge 截图参数做了桌面视觉检查。没有触碰用户已有 Edge 配置；测试后确认 8765 服务端口和 9222 调试端口均关闭。期间真实浏览器检查发现 CodeMirror 外部载入源码被误判为用户编辑，已改为只处理带 userEvent 的文档事务并加回归测试；HTTP 错误测试也促使服务先读取有界请求体再拒绝错误 Content-Type，避免客户端上传期间断连。
- 当前步骤：全部 7/7 步骤完成；没有剩余 v1 功能或验收阻塞项。当前 Windows 会话的 `minilang.exe` 用户脚本目录不在 PATH，已在 README 提供模块启动方式。后续可选工作仍为编译器优化差分扩展、spill 优化和二进制 source map（规格允许后者缺省）。

## 交接说明

- 编译器核心和图形工作台 v1 均已通过本轮验收；服务绑定回环地址，生产 UI 由随包静态资源提供。
- 当前没有必须继续的交付事项。后续可从 [FRONTEND-DEV.md](FRONTEND-DEV.md) 的 v1 规范扩展功能，但先更新需求与验收范围。
- 实施必须遵守规格中的整数溢出/除法、短路求值、确定赋值、槽位上限、字节码边界与 VM 栈帧约束；不要静默放宽语言语义。
- 可选的优化差分扩展和 spill 改进排在 GUI 交付之后；复杂寄存器引用可保留 typed local spill 回退。
- 每完成一批工作，更新“当前进度”中的测试数、验证结果、限制与下一步。交接文档只记录本 MiniLang 项目。
- 最近更新：2026-11-11；本机图形工作台、Python 标准库 API、npm 锁文件、打包资源与最终验收已完成。剩余项目事项均为可选改进。

## GitHub 发布进度

- 2026-11-11：发布前检查确认项目源码、测试、示例、规范、交接文档、npm 锁文件和 `minilang/web_static` 均需纳入仓库；忽略 Python/Node 依赖与缓存、TypeScript 构建元数据、虚拟环境、打包产物及本地密钥配置。密钥扫描未发现凭据；`.gitignore` 已新增并确认生成缓存被排除、生产静态资源被纳入。
- 已创建私有仓库 [`Dexter637/minilang-compiler`](https://github.com/Dexter637/minilang-compiler)，默认分支 `main`；首次提交和推送待完成。
- 2026-11-11：完整项目首次提交 `441ab06` 已推送至 `main`，共 83 个文件，含前端源码、随 Python 包发布的静态资源、Python API/编译器、测试、案例、锁文件和项目文档；未纳入 `node_modules`、Python 缓存/字节码、TypeScript 构建缓存或本地密钥配置。
- 已追加交接记录提交 `e298f0c`。通过 GitHub API/本机 Credential Manager 核验远端为私有仓库、默认分支为 `main`，远端 HEAD 为 `e298f0c2cdf5e112fc8bd8e28a568a1a7dabdc63`；远端存在 `.gitignore`、本交接文档和两个生产静态资源。工作区干净，`main` 跟踪 `origin/main`。
- GitHub 插件连接目前返回空仓库列表，读取该私有仓库时返回 404；不影响本机 Git Credential Manager 的推送和读取。若后续要用插件直接操作此私有仓库，需要在 GitHub 连接的仓库访问设置中授权它访问此仓库。
- 发布完成；本轮仅新增 `.gitignore` 和发布交接记录，未重跑编译器/前端测试；此前 v1 验收结果见上文。后续提交可直接使用本地 `origin/main` 跟踪关系。

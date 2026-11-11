# MiniLang 图形化工作台前端开发文档

**状态：** 开发规范；v1 已实现并完成验收  
**日期：** 2026-11-11  
**用途：** 可直接交给另一个开发会话实施  
**需求依据：** 本文件补充 [MiniLang-Compiler-Spec.md](MiniLang-Compiler-Spec.md) 的 v1 交付范围。编译器核心已通过现有验收；用户已将图形化工作台明确为 v1 硬性要求，因此完整交付还必须包含本文件定义的 UI。

## 1. 目标

为 MiniLang 提供一个本机运行的中文网页工作台。用户可以在页面里编写或载入源代码、检查和运行程序、查看诊断与输出、检查编译产物，并下载 v1 字节码文件。

页面只负责编辑、展示和调用。词法、解析、语义、优化、字节码生成、字节码验证与执行都继续使用现有 Python 实现；浏览器端不得复制这些规则。

## 2. 技术选型

| 部分 | 选型 | 用途 |
|---|---|---|
| 页面 | React + TypeScript | 组件化界面与明确的 API 数据类型 |
| 开发与构建 | Vite + npm | 本地热更新、开发代理和静态资源打包 |
| 源码编辑器 | CodeMirror 6 | 行号、编辑历史、缩进、括号匹配和 MiniLang 语法高亮 |
| 页面样式 | 普通 CSS 或 CSS Modules | 保持依赖少，方便后续调整 |
| 本机 API | Python 3.11+ 标准库 HTTP 服务 | 直接调用现有 Python API，不给编译器增加运行时依赖 |
| 前端测试 | Vitest + React Testing Library | 测试用户可见行为和 API 适配层 |
| Python API 测试 | unittest | 沿用仓库现有测试方式 |

开发环境使用 Node.js 22.12 或更高兼容版本；将精确依赖版本写入 package-lock.json。Vite 当前 React/TypeScript 模板适合构建这类单页应用，CodeMirror 6 提供模块化编辑器并可由 Vite 打包。[Vite 指南](https://vite.dev/guide/)、[CodeMirror 系统指南](https://codemirror.net/docs/guide/)、[React 学习文档](https://react.dev/learn)。

MiniLang 没有现成的 CodeMirror 语言包；v1 只需定义轻量高亮规则，识别关键字、内置 print、标识符、整数、字符串、注释和运算符，不需要实现完整语言服务器、补全或跳转定义。

## 3. 运行架构

生产使用同源本机服务：

1. Vite 构建网页到 minilang/web_static/。
2. Python 服务绑定 127.0.0.1，提供静态页面和 /api/* 接口。
3. 用户运行 minilang ui 后，在浏览器打开 http://127.0.0.1:8765/。
4. 页面通过同源 JSON 请求调用编译器；服务在进程内调用 minilang.compile_source、minilang.vm.execute、minilang.bytecode.serialize 和 minilang.cfg.format_ir。

开发时分别启动 API 服务和 Vite。Vite 将 /api 请求代理到本机 Python 服务；生产环境不需要 CORS 配置或单独的 Node 服务。

建议的服务模块为 minilang/web.py。新增 minilang ui 子命令启动服务并打开浏览器；已有 check、compile、run 命令保持可用。静态文件构建到 minilang/web_static/，在 pyproject.toml 中声明 setuptools package-data，使安装后的 Python 包也包含这些静态文件。服务通过包内资源路径读取静态文件，不能依赖用户当前工作目录。缺少构建产物时给出清晰提示。

开发时在第一个终端运行 API 服务：

~~~text
python -m minilang.web --api-only --port 8765
~~~

第二个终端运行 Vite：

~~~text
cd web
npm ci
npm run dev
~~~

Vite 开发服务器绑定 127.0.0.1，固定使用 5173 端口；vite.config.ts 将 /api 代理到 http://127.0.0.1:8765。

发布构建顺序：

~~~text
cd web
npm ci
npm run build
cd ..
python -m pip install -e .
minilang ui
~~~

生产包包含 minilang/web_static/，用户运行编译器无需安装 Node.js。

## 4. 页面范围与交互

### 主工作区

- 顶栏显示 MiniLang 名称、示例选择器、优化开关、检查、运行和下载字节码按钮。
- 默认载入 examples/factorial.ml；示例列表至少包含 factorial.ml 和 control_flow.ml。
- 主体为源码编辑区和结果区。桌面端并排显示，窄屏改为上下布局。
- CodeMirror 编辑器提供行号、4 空格缩进、撤销/重做、括号匹配、当前行提示和 MiniLang 高亮。
- 用户可打开本地 .ml 文件、保存当前源码为 .ml；草稿可保存在浏览器 localStorage。页面应说明草稿保存在本机浏览器。
- 检查按钮只编译和显示诊断/编译产物，不执行程序。
- 运行按钮编译后执行程序，展示 stdout、退出值和运行时诊断。
- 下载按钮只在最近一次编译成功且源码未变更时启用，下载文件名为 program.mlbc。

### 结果区

设置以下标签页：

1. 诊断：显示稳定诊断码、消息、文件名、行列位置；点击一条诊断时将编辑器光标定位到对应源码范围。
2. 输出：显示程序 stdout、运行退出值和运行时错误；保留程序已产生的部分输出。
3. AST：显示缩进格式的语法树文本。
4. IR：显示现有 format_ir 输出。
5. 字节码：显示函数名、返回类型、参数/槽类型、最大栈深和十六进制指令。

AST、IR 和字节码属于开发者检查信息，可以放在折叠或次级标签中；默认重点展示源码、诊断和程序输出。v1 不要求可交互的 AST/CFG 图、用户账户、云端保存、协作、调试器或 AI 补全。

### 状态反馈

- 请求期间显示明确的运行中状态，并禁用重复提交按钮。
- 编辑源码后标记编译结果为过期；过期产物不能下载。
- 失败时保留编辑内容，不清空之前的源码。
- API/服务不可达时显示可理解的错误提示，不显示 Python 堆栈。
- 将 AST、IR、输出和诊断内容作为纯文本渲染；不要用危险 HTML 注入。
- 支持键盘操作、可见焦点和适当的 aria-label；诊断不能只用颜色表达。

## 5. 本机 API 契约

API 统一使用 UTF-8 JSON。服务需调用现有编译 API，不在 HTTP 层重新实现编译语义。source 超过 2 MiB 时返回明确的请求过大错误；该限制属于网页服务边界，不改动语言本身。

### GET /api/health

~~~json
{"ok": true, "service": "minilang"}
~~~

### GET /api/examples

只从项目 examples 目录的固定允许列表读取文件，不接收任意路径参数。

~~~json
{
  "examples": [
    {"id": "factorial", "title": "递归阶乘", "filename": "factorial.ml", "source": "..."},
    {"id": "control_flow", "title": "条件与循环", "filename": "control_flow.ml", "source": "..."}
  ]
}
~~~

### POST /api/compile

请求：

~~~json
{"source": "int main(){ return 7; }", "optimize": true}
~~~

服务调用 compile_source(source, filename="<playground>", optimize=optimize)。

编译失败：

~~~json
{
  "ok": false,
  "diagnostics": [
    {
      "severity": "error",
      "code": "E_UNRESOLVED_NAME",
      "message": "unresolved variable 'missing'",
      "filename": "<playground>",
      "span": {
        "start_offset": 19,
        "end_offset": 26,
        "start_line": 1,
        "start_column": 20,
        "end_line": 1,
        "end_column": 27
      }
    }
  ],
  "artifacts": null
}
~~~

编译成功：

~~~json
{
  "ok": true,
  "diagnostics": [],
  "artifacts": {
    "ast_text": "...",
    "ir_text": "...",
    "bytecode_dump": "...",
    "bytecode_base64": "..."
  }
}
~~~

ast_text 使用可读的多行格式；ir_text 使用现有 format_ir；bytecode_dump 按函数显示元数据和 code.hex()；bytecode_base64 是 serialize(result.bytecode) 的 Base64 编码，供页面生成 Blob 下载。编译失败时 span 可以为 null；前端必须容忍缺失位置。

现有 Span 的 offset 是 Python 字符索引，line/column 从 1 开始且按 Unicode code point 计数。JavaScript/CodeMirror 文本位置按 UTF-16 code unit 计数。点击诊断时优先按行和列转换位置：取得 CodeMirror 对应行，把前 column-1 个 Unicode code point 转成字符串后，以该字符串的 UTF-16 length 计算编辑器 offset。不要直接把 start_offset 当作 CodeMirror offset，否则 astral 字符前后的定位会偏移。

### POST /api/run

请求与 /api/compile 相同，另外不接受用户指定的任意文件路径或执行命令。服务先调用 compile_source；编译成功后调用 execute，step_limit 固定使用当前 VM 默认值 10,000,000。

成功运行：

~~~json
{
  "compile_ok": true,
  "diagnostics": [],
  "output": "720\n",
  "exit_code": 0,
  "runtime_diagnostic": null
}
~~~

运行时错误时 compile_ok 仍为 true，output 保留已产生内容，runtime_diagnostic 包含 code、message、function、offset、source_location 和 source_location_available。编译失败时 compile_ok 为 false，不执行 VM。

### HTTP 错误

- 400：JSON 无效或请求字段类型不正确。
- 404：未知 API 路径。
- 413：请求体超过 2 MiB。
- 500：返回不含堆栈的稳定错误对象；完整异常只写入本机服务日志。

服务只绑定回环地址 127.0.0.1；只接受 application/json 的 API 请求；禁止执行 shell 命令、读写项目外任意路径或把源码发送到外部服务。

## 6. 建议目录

~~~text
web/
  package.json
  package-lock.json
  index.html
  vite.config.ts
  tsconfig.json
  src/
    main.tsx
    App.tsx
    api/client.ts
    api/types.ts
    editor/MiniLangEditor.tsx
    editor/minilangLanguage.ts
    results/DiagnosticList.tsx
    results/RunOutput.tsx
    results/ArtifactTabs.tsx
    styles.css
  tests/
minilang/
  web.py
  web_static/          # Vite 构建产物，随 Python 包发布
~~~

Vite 构建配置将 outDir 指向 ../minilang/web_static；pyproject.toml 增加该目录的 package-data 声明。

保持依赖和组件精简。页面状态集中管理源码、优化开关、请求状态、编译结果、运行结果和当前标签；不要让编辑器组件直接处理 HTTP 或编译规则。

## 7. 实施顺序

1. 在 web/ 建立 React + TypeScript + Vite 项目，确认可构建。
2. 实现 CodeMirror 编辑器、MiniLang 高亮、示例载入、打开/保存源码。
3. 实现 Python 本机服务及健康检查/示例/编译/运行 API，并为 DTO 转换编写 unittest。
4. 实现诊断列表、源码定位、运行输出与运行时错误显示。
5. 实现 AST/IR/字节码检查标签和 .mlbc 下载。
6. 完成本地草稿、优化开关、加载/错误状态和窄屏布局。
7. 跑前端测试、生产构建、Python 全套回归并做浏览器端到端验收。

## 8. 验收标准

- minilang ui 在本机启动网页；服务仅监听 127.0.0.1，生产页面与 API 同源。
- 页面可载入两个项目示例；检查 factorial 无诊断，运行输出 720；control_flow 输出 sum is ten。
- 可切换优化开关；优化和未优化执行的输出/退出结果符合既有语义。
- 语法错误和语义错误显示稳定诊断码与行列位置；点击诊断能定位源码。
- 可显示 stdout、退出值、运行时陷阱和部分输出；无限循环受 VM 步数限制保护。
- 可查看 AST、IR、字节码；下载的 program.mlbc 能由现有 deserialize 读取并由 VM 执行。
- 编辑期间源码不丢失；本地文件打开/保存工作；没有成功编译的过期代码不能下载。
- 页面不调用外网服务，不执行系统命令，不改变现有 CLI/API 行为。
- 验证命令至少包括 npm ci、npm run test、npm run build、python -m unittest discover -s minilang/tests -q；另需手工检查浏览器流程及服务关闭。

## 9. 官方技术资料

- [React 文档](https://react.dev/learn)
- [Vite 指南](https://vite.dev/guide/)
- [CodeMirror 系统指南](https://codemirror.net/docs/guide/)
- [Vitest 指南](https://vitest.dev/guide/)
- [React Testing Library 指南](https://testing-library.com/docs/react-testing-library/intro/)

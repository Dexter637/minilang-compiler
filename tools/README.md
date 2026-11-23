# 实验报告生成工具

本目录是生成 `../编译原理实验报告-MiniLang-刘澎.docx` 的辅助脚本与素材，不属于编译器本体。
报告正文的全部技术内容来自仓库里的实际实现（`minilang/`、`testcases/`、`web/`）与实际运行结果。

## 目录内容

| 文件 | 作用 |
|---|---|
| `build_report.py` | 以课程模板为底，逐段替换/插入报告正文、表格与图片，输出 DOCX |
| `make_figures.py` | 用 Pillow 绘制图 3-1（总体架构）与图 4-1（factorial 的 CFG） |
| `shots.mjs` | 通过 DevTools 协议驱动无头 Edge，截取工作台运行/诊断界面 |
| `shots_tabs.mjs` | 同上，截取 AST / IR / 字节码产物标签 |
| `verify_web.mjs` | 通过 DOM 文本校验工作台截图对应页面的实际内容 |
| `serve_web.py` | 在本机 8766 端口启动工作台（不自动打开浏览器），供截图使用 |
| `disasm.py` | 把 `.mlbc` 字节码反汇编成报告 4.4 节的清单 |
| `image_stats.py` | 截图尺寸/颜色统计，用于确认截图非空白 |
| `check_claims.py` | 核对报告里的定量数据（TokenKind 数、行数、诊断码数等） |
| `dump_report.py` | 按文档顺序导出正文与表格，便于校对 |
| `verify_report.py` | 检查占位符残留、表格尺寸、图片数量 |
| `finalize_report.ps1` | 用 Word 更新目录与域、统一目录样式、设置标题与图片的“与下段同页” |
| `qa_pages.ps1` | 逐页统计字数/表格/图片，发现近空白页 |
| `final_check.ps1` | 最终一致性校验：页数、目录页码与标题实际页码比对、图片宽度 |
| `figures/`、`shots/` | 报告插图与工作台截图（已嵌入 DOCX） |

## 生成流程

```powershell
$py = <python>                                  # python-docx + Pillow 环境
& $py tools\make_figures.py                     # 1. 画图
& $py tools\build_report.py                     # 2. 从模板生成 DOCX
powershell -ExecutionPolicy Bypass -File tools\finalize_report.ps1   # 3. Word 更新目录与排版
& $py tools\verify_report.py                    # 4. 结构校验
powershell -ExecutionPolicy Bypass -File tools\final_check.ps1       # 5. 页码一致性校验
```

`build_report.py` 会校验模板中的关键段落文本，模板被改动时会直接报错退出，不会静默生成错误文档。

## 截图环境

截图需要本机 Edge 与项目前端产物（`minilang/web_static/`，仓库已附带）：

```powershell
& $py tools\serve_web.py 8766
& "<edge>" --headless=new --remote-debugging-port=9222 --user-data-dir=<临时目录> about:blank
$node tools\shots.mjs ; $node tools\shots_tabs.mjs
```

截图完成后关闭 Edge 与服务，并删除临时用户数据目录。
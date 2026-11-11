import { useEffect, useRef, useState } from "react";
import { ApiError, compileSource, fetchExamples, runSource } from "./api/client";
import type { CompileResponse, Diagnostic, Example, RunResponse, WorkbenchTab } from "./api/types";
import MiniLangEditor, { type MiniLangEditorHandle } from "./editor/MiniLangEditor";
import ArtifactTabs from "./results/ArtifactTabs";

const DRAFT_KEY = "minilang-workbench-draft-v1";
type PendingAction = "check" | "run" | null;
type SavedCompile = { result: CompileResponse; source: string; optimize: boolean };
type SavedRun = { result: RunResponse; source: string; optimize: boolean };

function readSavedDraft(): string | null {
  try {
    return window.localStorage.getItem(DRAFT_KEY);
  } catch {
    return null;
  }
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "操作未完成。请检查本机服务后重试。";
}

function downloadBase64(base64: string, filename: string) {
  const bytes = Uint8Array.from(atob(base64), (character) => character.charCodeAt(0));
  const blob = new Blob([bytes], { type: "application/octet-stream" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function App() {
  const [initialDraft] = useState(readSavedDraft);
  const [source, setSource] = useState(initialDraft ?? "");
  const [examples, setExamples] = useState<Example[]>([]);
  const [selectedExample, setSelectedExample] = useState(initialDraft === null ? "factorial" : "custom");
  const [optimize, setOptimize] = useState(true);
  const [pending, setPending] = useState<PendingAction>(null);
  const [compileState, setCompileState] = useState<SavedCompile | null>(null);
  const [runState, setRunState] = useState<SavedRun | null>(null);
  const [activeTab, setActiveTab] = useState<WorkbenchTab>("diagnostics");
  const [requestError, setRequestError] = useState<string | null>(null);
  const [examplesLoading, setExamplesLoading] = useState(true);
  const editorRef = useRef<MiniLangEditorHandle>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    fetchExamples().then(({ examples: loaded }) => {
      if (!active) return;
      setExamples(loaded);
      if (initialDraft === null) {
        const factorial = loaded.find((example) => example.id === "factorial");
        if (factorial) {
          setSource(factorial.source);
          setSelectedExample(factorial.id);
        }
      }
      setExamplesLoading(false);
    }).catch((error: unknown) => {
      if (!active) return;
      setRequestError(errorMessage(error));
      setExamplesLoading(false);
    });
    return () => { active = false; };
  }, [initialDraft]);

  function updateSource(next: string, exampleId = "custom") {
    setSource(next);
    setSelectedExample(exampleId);
    try {
      window.localStorage.setItem(DRAFT_KEY, next);
    } catch {
      // Keep editing available when browser storage is disabled or full.
    }
  }

  function selectExample(id: string) {
    const example = examples.find((item) => item.id === id);
    if (example) updateSource(example.source, example.id);
  }

  async function openFile(file?: File) {
    if (!file) return;
    try {
      const text = typeof file.text === "function"
        ? await file.text()
        : await new Promise<string>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result ?? ""));
            reader.onerror = () => reject(reader.error ?? new Error("无法读取源文件"));
            reader.readAsText(file, "UTF-8");
          });
      updateSource(text);
      setRequestError(null);
    } catch {
      setRequestError("无法读取所选文件。请打开 UTF-8 编码的 .ml 文件。");
    }
  }

  function saveSource() {
    const blob = new Blob([source], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "program.ml";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function checkSource() {
    const checkedSource = source;
    const checkedOptimize = optimize;
    setPending("check");
    setRequestError(null);
    try {
      const result = await compileSource(checkedSource, checkedOptimize);
      setCompileState({ result, source: checkedSource, optimize: checkedOptimize });
      setRunState(null);
      setActiveTab("diagnostics");
    } catch (error) {
      setRequestError(errorMessage(error));
    } finally {
      setPending(null);
    }
  }

  async function runProgram() {
    const checkedSource = source;
    const checkedOptimize = optimize;
    setPending("run");
    setRequestError(null);
    setRunState(null);
    try {
      const compileResult = await compileSource(checkedSource, checkedOptimize);
      setCompileState({ result: compileResult, source: checkedSource, optimize: checkedOptimize });
      if (!compileResult.ok) {
        setRunState({
          result: {
            compile_ok: false,
            diagnostics: compileResult.diagnostics,
            output: "",
            exit_code: null,
            runtime_diagnostic: null,
          },
          source: checkedSource,
          optimize: checkedOptimize,
        });
        setActiveTab("diagnostics");
        return;
      }
      const result = await runSource(checkedSource, checkedOptimize);
      setRunState({ result, source: checkedSource, optimize: checkedOptimize });
      setActiveTab(result.compile_ok ? "output" : "diagnostics");
    } catch (error) {
      setRequestError(errorMessage(error));
    } finally {
      setPending(null);
    }
  }

  const compileIsCurrent = Boolean(
    compileState && compileState.source === source && compileState.optimize === optimize,
  );
  const resultIsStale = Boolean(compileState && !compileIsCurrent);
  const canDownload = Boolean(compileIsCurrent && compileState?.result.ok && compileState.result.artifacts);
  const currentCompile = compileState?.result ?? null;
  const currentRun = runState?.result ?? null;
  const status = pending === "check" ? "正在检查…"
    : pending === "run" ? "正在运行…"
      : resultIsStale ? "编译结果已过期"
        : compileIsCurrent ? (compileState?.result.ok ? "编译成功" : `发现 ${compileState?.result.diagnostics.length ?? 0} 条诊断`)
          : examplesLoading ? "正在载入示例…" : "就绪";

  function jumpToDiagnostic(diagnostic: Diagnostic) {
    if (!diagnostic.span) return;
    editorRef.current?.focusPosition(diagnostic.span);
  }

  function downloadBytecode() {
    const encoded = compileState?.result.artifacts?.bytecode_base64;
    if (!canDownload || !encoded) return;
    downloadBase64(encoded, "program.mlbc");
  }

  return (
    <main className="workbench">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">M</span>
          <div>
            <p className="eyebrow">本机编译器</p>
            <h1>MiniLang 工作台</h1>
          </div>
        </div>
        <div className="toolbar">
          <label className="example-control">
            <span>示例</span>
            <select
              aria-label="选择示例"
              value={selectedExample}
              disabled={examplesLoading || pending !== null}
              onChange={(event) => selectExample(event.target.value)}
            >
              {selectedExample === "custom" && <option value="custom">当前草稿</option>}
              {examples.map((example) => <option key={example.id} value={example.id}>{example.title}</option>)}
            </select>
          </label>
          <label className="optimize-control">
            <input
              type="checkbox"
              checked={optimize}
              disabled={pending !== null}
              onChange={(event) => setOptimize(event.target.checked)}
            />
            <span>优化</span>
          </label>
          <input
            ref={fileRef}
            className="visually-hidden"
            type="file"
            accept=".ml,text/plain"
            aria-label="打开 MiniLang 源文件"
            onChange={(event) => {
              void openFile(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
          <button className="button button-quiet file-button" onClick={() => fileRef.current?.click()} disabled={pending !== null}>
            打开 .ml
          </button>
          <button className="button button-quiet file-button" onClick={saveSource}>
            保存源码
          </button>
          <span className="toolbar-separator" aria-hidden="true" />
          <button className="button button-quiet" onClick={() => void checkSource()} disabled={pending !== null}>
            {pending === "check" ? "检查中…" : "检查"}
          </button>
          <button className="button button-primary" onClick={() => void runProgram()} disabled={pending !== null}>
            {pending === "run" ? "运行中…" : <><span aria-hidden="true">▶</span> 运行</>}
          </button>
          <button className="button button-download" onClick={downloadBytecode} disabled={!canDownload}>
            ↓ 字节码
          </button>
        </div>
      </header>
      <div className="workspace-meta">
        <div className="source-label"><span className="live-dot" />源码编辑器</div>
        <div className={`status-label ${pending ? "status-busy" : resultIsStale ? "status-stale" : ""}`} role="status">
          {pending && <span className="spinner" aria-hidden="true" />}{status}
        </div>
      </div>
      {requestError && (
        <div className="request-error" role="alert">
          <span aria-hidden="true">!</span><span>{requestError}</span>
          <button aria-label="关闭错误提示" onClick={() => setRequestError(null)}>×</button>
        </div>
      )}
      {resultIsStale && (
        <div className="stale-banner" role="status">
          源码或优化选项已变化。当前结果来自上一次编译，重新检查后才能下载字节码。
        </div>
      )}
      <section className="main-grid" aria-label="MiniLang 工作区">
        <section className="editor-panel" aria-label="源码编辑区">
          <div className="editor-heading">
            <div className="editor-title"><span className="file-glyph" aria-hidden="true">{selectedExample === "custom" ? "◇" : "{}"}</span><strong>{selectedExample === "custom" ? "program.ml" : examples.find((item) => item.id === selectedExample)?.filename ?? "factorial.ml"}</strong><span className="unsaved-mark" aria-label="本机草稿">本机草稿</span></div>
            <span className="language-badge">MiniLang</span>
          </div>
          <div className="editor-frame">
            <MiniLangEditor ref={editorRef} value={source} onChange={(next) => updateSource(next)} />
          </div>
          <div className="editor-footer">
            <span><i className="footer-dot" />草稿保存在本机浏览器</span>
            <span>UTF-8&nbsp;&nbsp; · &nbsp;&nbsp;4 空格缩进</span>
          </div>
        </section>
        <ArtifactTabs
          activeTab={activeTab}
          onTabChange={setActiveTab}
          compileResult={currentCompile}
          runResult={currentRun}
          onDiagnosticSelect={jumpToDiagnostic}
        />
      </section>
    </main>
  );
}

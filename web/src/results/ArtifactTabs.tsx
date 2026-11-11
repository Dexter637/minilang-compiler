import type { CompileResponse, Diagnostic, RunResponse, WorkbenchTab } from "../api/types";
import DiagnosticList from "./DiagnosticList";
import RunOutput from "./RunOutput";

type Props = {
  activeTab: WorkbenchTab;
  onTabChange: (tab: WorkbenchTab) => void;
  compileResult: CompileResponse | null;
  runResult: RunResponse | null;
  onDiagnosticSelect: (diagnostic: Diagnostic) => void;
};

const TABS: { id: WorkbenchTab; label: string }[] = [
  { id: "diagnostics", label: "诊断" },
  { id: "output", label: "输出" },
  { id: "ast", label: "AST" },
  { id: "ir", label: "IR" },
  { id: "bytecode", label: "字节码" },
];

export default function ArtifactTabs({
  activeTab,
  onTabChange,
  compileResult,
  runResult,
  onDiagnosticSelect,
}: Props) {
  const artifacts = compileResult?.artifacts;
  const text = activeTab === "ast" ? artifacts?.ast_text
    : activeTab === "ir" ? artifacts?.ir_text
      : activeTab === "bytecode" ? artifacts?.bytecode_dump
        : undefined;

  return (
    <section className="results-panel" aria-label="编译与运行结果">
      <div className="results-heading">
        <div>
          <span className="panel-kicker">INSPECT</span>
          <h2>结果</h2>
        </div>
        {compileResult?.ok && <span className="compiled-badge"><i />已编译</span>}
      </div>
      <div className="result-tabs" role="tablist" aria-label="结果类别">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={activeTab === tab.id}
            className={activeTab === tab.id ? "result-tab active" : "result-tab"}
            onClick={() => onTabChange(tab.id)}
          >{tab.label}</button>
        ))}
      </div>
      <div className="result-content" role="tabpanel" aria-label={`${TABS.find((tab) => tab.id === activeTab)?.label}内容`}>
        {activeTab === "diagnostics" && (
          compileResult
            ? <DiagnosticList diagnostics={compileResult.diagnostics} onSelect={onDiagnosticSelect} />
            : <div className="empty-state"><span className="empty-icon" aria-hidden="true">⌕</span><p>等待检查</p><span>点击“检查”查看语法与语义诊断。</span></div>
        )}
        {activeTab === "output" && <RunOutput result={runResult} />}
        {(activeTab === "ast" || activeTab === "ir" || activeTab === "bytecode") && (
          text !== undefined
            ? <pre className="artifact-pre">{text}</pre>
            : <div className="empty-state"><span className="empty-icon" aria-hidden="true">⌘</span><p>暂无编译产物</p><span>成功编译后可查看 {activeTab.toUpperCase()}。</span></div>
        )}
      </div>
    </section>
  );
}

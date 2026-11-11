import type { RunResponse } from "../api/types";

type Props = { result: RunResponse | null };

export default function RunOutput({ result }: Props) {
  if (!result) {
    return <div className="empty-state"><span className="empty-icon" aria-hidden="true">›_</span><p>还没有运行结果</p><span>运行程序后，stdout 与退出值会显示在这里。</span></div>;
  }
  if (!result.compile_ok) {
    return <div className="empty-state"><span className="empty-icon empty-error" aria-hidden="true">!</span><p>程序未运行</p><span>编译失败，请先查看诊断并修复源码。</span></div>;
  }
  const runtimeError = result.runtime_diagnostic;
  return (
    <div className="run-output">
      <div className="output-summary">
        <span className={runtimeError ? "run-state run-state-error" : "run-state run-state-ok"}>
          {runtimeError ? "运行时错误" : "运行完成"}
        </span>
        <span>退出值 <strong>{result.exit_code ?? "—"}</strong></span>
      </div>
      <section className="output-section" aria-label="程序标准输出">
        <div className="output-label">STDOUT</div>
        <pre className="output-pre">{result.output || <span className="muted">（无输出）</span>}</pre>
      </section>
      {runtimeError && (
        <section className="runtime-error" aria-label="运行时诊断">
          <strong>{runtimeError.code}</strong>
          <p>{runtimeError.message}</p>
          <small>函数 {runtimeError.function} · 字节码偏移 {runtimeError.offset}</small>
        </section>
      )}
    </div>
  );
}

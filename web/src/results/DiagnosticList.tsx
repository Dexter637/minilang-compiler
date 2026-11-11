import type { Diagnostic } from "../api/types";

type Props = { diagnostics: Diagnostic[]; onSelect: (diagnostic: Diagnostic) => void };

export default function DiagnosticList({ diagnostics, onSelect }: Props) {
  if (!diagnostics.length) {
    return (
      <div className="empty-state">
        <span className="empty-icon" aria-hidden="true">✓</span>
        <p>没有诊断信息</p>
        <span>编译结果会显示在这里。</span>
      </div>
    );
  }
  return (
    <ul className="diagnostic-list" aria-label="编译诊断">
      {diagnostics.map((diagnostic, index) => {
        const span = diagnostic.span;
        const location = span ? `${span.start_line}:${span.start_column}` : "无源码位置";
        const content = (
          <>
            <span className={`severity-mark severity-${diagnostic.severity}`}>
              {diagnostic.severity === "error" ? "错误" : diagnostic.severity === "warning" ? "警告" : "提示"}
            </span>
            <span className="diagnostic-copy">
              <strong>{diagnostic.code}</strong>
              <span>{diagnostic.message}</span>
              <small>{diagnostic.filename === "<playground>" ? "工作区" : diagnostic.filename} · {location}</small>
            </span>
            {span && <span className="diagnostic-jump" aria-hidden="true">定位 ↗</span>}
          </>
        );
        return (
          <li key={`${diagnostic.code}-${span?.start_offset ?? index}-${index}`}>
            {span ? (
              <button
                className="diagnostic-item"
                type="button"
                aria-label={`定位 ${diagnostic.code}，${location}：${diagnostic.message}`}
                onClick={() => onSelect(diagnostic)}
              >{content}</button>
            ) : (
              <div className="diagnostic-item diagnostic-static">{content}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export type SourceSpan = {
  start_offset: number;
  end_offset: number;
  start_line: number;
  start_column: number;
  end_line: number;
  end_column: number;
};

export type Diagnostic = {
  severity: "error" | "warning" | "note";
  code: string;
  message: string;
  filename: string;
  span: SourceSpan | null;
};

export type CompileArtifacts = {
  ast_text: string;
  ir_text: string;
  bytecode_dump: string;
  bytecode_base64: string;
};

export type CompileResponse = {
  ok: boolean;
  diagnostics: Diagnostic[];
  artifacts: CompileArtifacts | null;
};

export type RuntimeDiagnostic = {
  code: string;
  message: string;
  function: string;
  offset: number;
  source_location: string | null;
  source_location_available: boolean;
};

export type RunResponse = {
  compile_ok: boolean;
  diagnostics: Diagnostic[];
  output: string;
  exit_code: number | null;
  runtime_diagnostic: RuntimeDiagnostic | null;
};

export type Example = {
  id: string;
  title: string;
  filename: string;
  source: string;
};

export type WorkbenchTab = "diagnostics" | "output" | "ast" | "ir" | "bytecode";

import type { CompileResponse, Example, RunResponse } from "./types";

type ErrorDto = { error?: { code?: string; message?: string } };

export class ApiError extends Error {
  readonly code?: string;
  readonly status?: number;

  constructor(message: string, options?: { code?: string; status?: number }) {
    super(message);
    this.name = "ApiError";
    this.code = options?.code;
    this.status = options?.status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError("无法连接本机 MiniLang 服务。请确认服务正在运行后重试。", { code: "E_UNAVAILABLE" });
  }
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError("本机服务返回了无法读取的数据。", { status: response.status, code: "E_BAD_RESPONSE" });
  }
  if (!response.ok) {
    const error = payload as ErrorDto;
    throw new ApiError(error.error?.message ?? `请求失败（HTTP ${response.status}）。`, {
      status: response.status,
      code: error.error?.code,
    });
  }
  return payload as T;
}

export function fetchExamples(): Promise<{ examples: Example[] }> {
  return request("/api/examples");
}

function postSource<T>(path: string, source: string, optimize: boolean): Promise<T> {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source, optimize }),
  });
}

export function compileSource(source: string, optimize: boolean): Promise<CompileResponse> {
  return postSource("/api/compile", source, optimize);
}

export function runSource(source: string, optimize: boolean): Promise<RunResponse> {
  return postSource("/api/run", source, optimize);
}

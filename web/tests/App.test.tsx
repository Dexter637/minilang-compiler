import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { compileSource, fetchExamples, runSource } from "../src/api/client";
import type { CompileResponse, Diagnostic, Example } from "../src/api/types";
import App from "../src/App";
import { codepointColumnToUtf16Offset } from "../src/editor/MiniLangEditor";
import { EditorView } from "@codemirror/view";

vi.mock("../src/api/client", () => ({
  ApiError: class ApiError extends Error {},
  compileSource: vi.fn(),
  fetchExamples: vi.fn(),
  runSource: vi.fn(),
}));

const DRAFT_KEY = "minilang-workbench-draft-v1";
const FACTORIAL = `int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    print(factorial(6));
    return 0;
}
`;
const EXAMPLES: Example[] = [
  { id: "factorial", title: "递归阶乘", filename: "factorial.ml", source: FACTORIAL },
  {
    id: "control_flow",
    title: "条件与循环",
    filename: "control_flow.ml",
    source: `int main() {
    int i = 0;
    int sum = 0;
    while (i < 5) {
        sum = sum + i;
        i = i + 1;
    }
    if (sum == 10) print("sum is ten");
    else print("unexpected sum");
    return sum;
}
`,
  },
];
const SUCCESS: CompileResponse = {
  ok: true,
  diagnostics: [],
  artifacts: {
    ast_text: "Program\n  functions: (empty)",
    ir_text: "func main#0 -> int",
    bytecode_dump: "function 0 main",
    bytecode_base64: "TUtCQw==",
  },
};

describe("MiniLang workbench", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
    vi.mocked(fetchExamples).mockResolvedValue({ examples: EXAMPLES });
    vi.mocked(compileSource).mockResolvedValue(SUCCESS);
    vi.mocked(runSource).mockResolvedValue({
      compile_ok: true,
      diagnostics: [],
      output: "720\n",
      exit_code: 0,
      runtime_diagnostic: null,
    });
  });
  afterEach(() => cleanup());

  it("loads the factorial sample, highlights MiniLang, and explains draft storage", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByLabelText("选择示例")).toHaveValue("factorial"));
    expect(screen.getByText("factorial.ml")).toBeInTheDocument();
    expect(screen.getByText("草稿保存在本机浏览器")).toBeInTheDocument();
    await waitFor(() => expect(document.querySelector(".cm-keyword")?.textContent).toBe("if"));
    expect(document.querySelector(".cm-content")?.textContent).toContain("factorial(6)");
  });

  it("keeps the selected example identity when its source replaces the editor text", async () => {
    const user = userEvent.setup();
    render(<App />);
    const selector = await screen.findByRole("combobox", { name: "选择示例" });
    await waitFor(() => expect(selector).toHaveValue("factorial"));
    await user.selectOptions(selector, "control_flow");
    await waitFor(() => expect(document.querySelector(".cm-content")?.textContent).toContain("sum is ten"));
    expect(selector).toHaveValue("control_flow");
    expect(screen.getByText("control_flow.ml")).toBeInTheDocument();
  });

  it("loads a local .ml file and stores the edited source in the browser", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("factorial.ml");
    const file = new File(["int main() { return 9; }"], "sample.ml", { type: "text/plain" });
    await user.upload(screen.getByLabelText("打开 MiniLang 源文件"), file);

    await waitFor(() => expect(document.querySelector(".cm-content")?.textContent).toContain("return 9"));
    expect(window.localStorage.getItem(DRAFT_KEY)).toBe("int main() { return 9; }");
    expect(screen.getByText("program.ml")).toBeInTheDocument();

    cleanup();
    render(<App />);
    expect(await screen.findByText("program.ml")).toBeInTheDocument();
    expect(document.querySelector(".cm-content")?.textContent).toContain("return 9");
  });

  it("saves the current source as program.ml", async () => {
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    const createObjectURL = vi.fn(() => "blob:source");
    const revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectURL });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revokeObjectURL });
    try {
      const user = userEvent.setup();
      render(<App />);
      await screen.findByText("factorial.ml");
      await user.click(screen.getByRole("button", { name: "保存源码" }));
      expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob));
      expect(click.mock.contexts[0]).toMatchObject({ download: "program.ml" });
    } finally {
      if (originalCreate) Object.defineProperty(URL, "createObjectURL", { configurable: true, value: originalCreate });
      else Reflect.deleteProperty(URL, "createObjectURL");
      if (originalRevoke) Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: originalRevoke });
      else Reflect.deleteProperty(URL, "revokeObjectURL");
      click.mockRestore();
    }
  });

  it("checks without running, then runs and shows stdout and the exit value", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("factorial.ml");
    await user.click(screen.getByRole("button", { name: "检查" }));
    await screen.findByText("编译成功");
    expect(compileSource).toHaveBeenCalledWith(FACTORIAL, true);
    expect(runSource).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /字节码/ })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: /运行/ }));
    expect(await screen.findByText("720", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByText("运行完成")).toBeInTheDocument();
    expect(screen.getByText("0", { selector: ".output-summary strong" })).toBeInTheDocument();
    expect(runSource).toHaveBeenCalledWith(FACTORIAL, true);
  });

  it("shows AST, IR and bytecode, then downloads only a fresh program.mlbc", async () => {
    const user = userEvent.setup();
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    const createObjectURL = vi.fn(() => "blob:program");
    const revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectURL });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revokeObjectURL });
    try {
      render(<App />);
      await screen.findByText("factorial.ml");
      await user.click(screen.getByRole("button", { name: "检查" }));
      await screen.findByText("编译成功");

      await user.click(screen.getByRole("tab", { name: "AST" }));
      expect(screen.getByText(/Program/)).toBeInTheDocument();
      await user.click(screen.getByRole("tab", { name: "IR" }));
      expect(screen.getByText(/func main#0/)).toBeInTheDocument();
      await user.click(screen.getByRole("tab", { name: "字节码" }));
      expect(screen.getByText(/function 0 main/)).toBeInTheDocument();

      await user.click(screen.getByRole("button", { name: /字节码/ }));
      expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob));
      expect(click).toHaveBeenCalledTimes(1);
      expect(click.mock.contexts[0]).toMatchObject({ download: "program.mlbc" });
    } finally {
      if (originalCreate) Object.defineProperty(URL, "createObjectURL", { configurable: true, value: originalCreate });
      else Reflect.deleteProperty(URL, "createObjectURL");
      if (originalRevoke) Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: originalRevoke });
      else Reflect.deleteProperty(URL, "revokeObjectURL");
      click.mockRestore();
    }
  });

  it("locates a Unicode diagnostic by code point column", async () => {
    const source = 'int main() {\n    print("😀");\n    return absent;\n}';
    const diagnostic: Diagnostic = {
      severity: "error",
      code: "E_UNRESOLVED_NAME",
      message: "unresolved variable 'absent'",
      filename: "<playground>",
      span: {
        start_offset: 40,
        end_offset: 46,
        start_line: 3,
        start_column: 12,
        end_line: 3,
        end_column: 18,
      },
    };
    window.localStorage.setItem(DRAFT_KEY, source);
    vi.mocked(compileSource).mockResolvedValue({ ok: false, diagnostics: [diagnostic], artifacts: null });
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByText("program.ml")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "检查" }));
    const diagnosticButton = await screen.findByRole("button", { name: /E_UNRESOLVED_NAME/ });
    await user.click(diagnosticButton);

    const content = document.querySelector(".cm-content") as HTMLElement;
    const view = EditorView.findFromDOM(content);
    expect(view).not.toBeNull();
    const line = view!.state.doc.line(3);
    expect(view!.state.selection.main.from).toBe(line.from + codepointColumnToUtf16Offset(line.text, 12));
    expect(codepointColumnToUtf16Offset("😀x", 2)).toBe(2);
  });

  it("keeps partial stdout visible with a runtime trap", async () => {
    vi.mocked(runSource).mockResolvedValue({
      compile_ok: true,
      diagnostics: [],
      output: "1\n",
      exit_code: 1,
      runtime_diagnostic: {
        code: "E_DIV_ZERO",
        message: "division by zero",
        function: "main",
        offset: 12,
        source_location: null,
        source_location_available: false,
      },
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("factorial.ml");
    await user.click(screen.getByRole("button", { name: /运行/ }));
    expect(await screen.findByText("E_DIV_ZERO")).toBeInTheDocument();
    expect(screen.getByText("1", { selector: ".output-pre" })).toBeInTheDocument();
    expect(screen.getByText("division by zero")).toBeInTheDocument();
  });

  it("marks results expired and disables bytecode download when optimization changes", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("factorial.ml");
    await user.click(screen.getByRole("button", { name: "检查" }));
    await screen.findByText("编译成功");
    expect(screen.getByRole("button", { name: /字节码/ })).toBeEnabled();

    await user.click(screen.getByRole("checkbox", { name: "优化" }));
    expect(screen.getByText(/当前结果来自上一次编译/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /字节码/ })).toBeDisabled();
  });

  it("marks source edits as stale and saves direct editor typing to the local draft", async () => {
    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => expect(screen.getByLabelText("选择示例")).toHaveValue("factorial"));
    await user.click(screen.getByRole("button", { name: "检查" }));
    await screen.findByText("编译成功");
    const editor = screen.getByLabelText("MiniLang 源码编辑器");
    await user.click(editor);
    await user.keyboard("x");

    await waitFor(() => expect(window.localStorage.getItem(DRAFT_KEY)).not.toBe(FACTORIAL));
    expect(screen.getByText("program.ml")).toBeInTheDocument();
    expect(screen.getByText(/当前结果来自上一次编译/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /字节码/ })).toBeDisabled();
  });

  it("shows a friendly service error and retains the source", async () => {
    const user = userEvent.setup();
    vi.mocked(compileSource).mockRejectedValue(new Error("service offline"));
    render(<App />);
    await screen.findByText("factorial.ml");
    await user.click(screen.getByRole("button", { name: "检查" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("操作未完成");
    expect(document.querySelector(".cm-content")?.textContent).toContain("factorial(6)");
  });
});

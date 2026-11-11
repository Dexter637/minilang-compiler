import { afterEach, describe, expect, it, vi } from "vitest";
import { compileSource, fetchExamples, runSource } from "../src/api/client";

afterEach(() => vi.unstubAllGlobals());

describe("API client", () => {
  it("uses same-origin JSON endpoints and sends the selected optimization mode", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ examples: [] }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ ok: true, diagnostics: [], artifacts: null }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ compile_ok: true }) });
    vi.stubGlobal("fetch", fetchMock);

    await fetchExamples();
    await compileSource("int main(){return 0;}", false);
    await runSource("int main(){return 0;}", true);

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/examples", "/api/compile", "/api/run"]);
    expect(fetchMock.mock.calls[1][1]).toMatchObject({
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: "int main(){return 0;}", optimize: false }),
    });
  });

  it("converts network and server failures into readable ApiErrors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("offline")));
    await expect(fetchExamples()).rejects.toMatchObject({ code: "E_UNAVAILABLE" });

    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 413,
      json: async () => ({ error: { code: "E_REQUEST_TOO_LARGE", message: "source exceeds 2 MiB" } }),
    }));
    await expect(compileSource("large", true)).rejects.toMatchObject({
      code: "E_REQUEST_TOO_LARGE",
      status: 413,
      message: "source exceeds 2 MiB",
    });
  });
});

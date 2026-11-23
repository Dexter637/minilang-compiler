// Structural verification of the workbench DOM through CDP (no vision needed).
import { writeFileSync } from "node:fs";
const BASE = "http://127.0.0.1:8766/";
const CDP = "http://127.0.0.1:9222";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const list = await (await fetch(`${CDP}/json/list`)).json();
const page = list.find((item) => item.type === "page" && item.webSocketDebuggerUrl);
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve);
  ws.addEventListener("error", reject);
});
let seq = 0;
const pending = new Map();
ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq;
  pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
};
const click = (label) => evaluate(`(() => { const b=[...document.querySelectorAll("button")].find(x=>x.textContent.replace(/\\s+/g," ").trim().includes(${JSON.stringify(label)})); if(!b) return "missing"; b.click(); return "ok"; })()`);

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
const report = {};
const panel = () => evaluate(`(() => {
  const q = (s) => document.querySelector(s)?.innerText ?? "";
  const status = q('[role="status"]');
  const alert = q('[role="alert"]');
  const results = q('.results-panel');
  return { status, alert, results: results.slice(0, 1400) };
})()`);

await evaluate("localStorage.clear()");
await send("Page.navigate", { url: BASE });
await sleep(2600);
report.before = await panel();
await click("运行");
await sleep(2600);
await click("输出");
await sleep(400);
report.afterRun = await panel();

const errorSource = "// 演示：编译期错误诊断\nint main() {\n    int x;\n    print(x);\n    return 0;\n}\n";
await evaluate(`localStorage.setItem("minilang-workbench-draft-v1", ${JSON.stringify(errorSource)})`);
await send("Page.navigate", { url: BASE });
await sleep(2400);
await click("检查");
await sleep(2200);
report.afterError = await panel();

await evaluate("localStorage.clear()");
await send("Page.navigate", { url: BASE });
await sleep(2600);
await click("检查");
await sleep(2200);
await click("IR");
await sleep(400);
report.afterIr = await panel();
await click("字节码");
await sleep(400);
report.afterBytecode = await panel();
report.dims = await evaluate("({w: innerWidth, h: innerHeight, title: document.title})");
writeFileSync("tools/web_verify.json", JSON.stringify(report, null, 2), "utf8");
console.log(JSON.stringify(report, null, 2).slice(0, 6000));
ws.close();
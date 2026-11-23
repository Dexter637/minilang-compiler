// Re-capture the artifact tab screenshots with tab-scoped clicking.
import { writeFileSync, mkdirSync } from "node:fs";
const BASE = "http://127.0.0.1:8766/";
const CDP = "http://127.0.0.1:9222";
const OUT = "tools/shots";
mkdirSync(OUT, { recursive: true });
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
const clickTab = (label) => evaluate(`(() => {
  const tab = [...document.querySelectorAll('[role="tab"]')].find((t) => t.textContent.trim() === ${JSON.stringify(label)});
  if (!tab) return "missing-tab";
  tab.click(); return "tab:" + tab.textContent.trim();
})()`);
const clickButton = (label) => evaluate(`(() => {
  const b = [...document.querySelectorAll("button")].find((x) => x.textContent.replace(/\\s+/g," ").trim().includes(${JSON.stringify(label)}));
  if (!b) return "missing"; b.click(); return "ok";
})()`);
const shot = async (name) => {
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(`${OUT}/${name}.png`, Buffer.from(data, "base64"));
  console.log(`saved ${OUT}/${name}.png`);
};

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
await evaluate("localStorage.clear()");
await send("Page.navigate", { url: BASE });
await sleep(2600);
console.log(await clickButton("检查"));
await sleep(2200);
console.log(await clickTab("AST"));
await sleep(500);
await shot("workbench_ast");
console.log(await clickTab("字节码"));
await sleep(500);
await shot("workbench_bytecode");
const text = await evaluate(`document.querySelector('.results-panel').innerText`);
console.log("---BYTECODE PANEL---");
console.log(text.slice(0, 800));
ws.close();
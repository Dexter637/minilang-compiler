// Drive headless Edge over the DevTools protocol to capture real workbench screenshots.
import { writeFileSync, mkdirSync } from "node:fs";

const BASE = process.env.SHOT_BASE || "http://127.0.0.1:8766/";
const CDP = process.env.SHOT_CDP || "http://127.0.0.1:9222";
const OUT = process.env.SHOT_OUT || "tools/shots";
mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function pageTarget() {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      const list = await (await fetch(`${CDP}/json/list`)).json();
      const page = list.find((item) => item.type === "page" && item.webSocketDebuggerUrl);
      if (page) return page;
    } catch {
      // browser not up yet
    }
    await sleep(250);
  }
  throw new Error("no debuggable page target");
}

class Session {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    ws.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id !== undefined) {
        const slot = this.pending.get(message.id);
        if (slot) {
          this.pending.delete(message.id);
          if (message.error) slot.reject(new Error(JSON.stringify(message.error)));
          else slot.resolve(message.result);
        }
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async evaluate(expression) {
    const result = await this.send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  }
  async shot(name) {
    const { data } = await this.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(`${OUT}/${name}.png`, Buffer.from(data, "base64"));
    console.log(`saved ${OUT}/${name}.png`);
  }
}

function connect(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    ws.addEventListener("open", () => resolve(new Session(ws)));
    ws.addEventListener("error", reject);
  });
}

const CLICK = (label) => `(() => {
  const buttons = [...document.querySelectorAll("button")];
  const hit = buttons.find((b) => b.textContent.replace(/\\s+/g, " ").trim().includes(${JSON.stringify(label)}));
  if (!hit) return "missing:" + buttons.map((b) => b.textContent.trim()).join("|");
  hit.click();
  return "clicked";
})()`;

const ERROR_SOURCE = `// 演示：编译期错误诊断
int main() {
    int x;
    print(x);
    return 0;
}
`;

async function main() {
  const target = await pageTarget();
  const session = await connect(target.webSocketDebuggerUrl);
  await session.send("Page.enable");
  await session.send("Runtime.enable");
  await session.send("Emulation.setDeviceMetricsOverride", {
    width: 1440, height: 900, deviceScaleFactor: 2, mobile: false,
  });

  // 1. default factorial example, run it, capture output tab
  await session.send("Page.navigate", { url: BASE });
  await sleep(2600);
  console.log("run:", await session.evaluate(CLICK("运行")));
  await sleep(2600);
  console.log("tab output:", await session.evaluate(CLICK("输出")));
  await sleep(400);
  await session.shot("workbench_run");

  // 2. compile error: seed the draft and re-check
  await session.evaluate(`localStorage.setItem("minilang-workbench-draft-v1", ${JSON.stringify(ERROR_SOURCE)})`);
  await session.send("Page.navigate", { url: BASE });
  await sleep(2400);
  console.log("check:", await session.evaluate(CLICK("检查")));
  await sleep(2200);
  await session.shot("workbench_error");

  // 3. IR artifact of the factorial example
  await session.evaluate(`localStorage.clear()`);
  await session.send("Page.navigate", { url: BASE });
  await sleep(2600);
  console.log("check2:", await session.evaluate(CLICK("检查")));
  await sleep(2200);
  console.log("tab ir:", await session.evaluate(CLICK("IR")));
  await sleep(500);
  await session.shot("workbench_ir");

  // 4. bytecode artifact
  console.log("tab bc:", await session.evaluate(CLICK("字节码")));
  await sleep(500);
  await session.shot("workbench_bytecode");

  session.ws.close();
}

main().catch((error) => {
  console.error("FAILED", error);
  process.exit(1);
});
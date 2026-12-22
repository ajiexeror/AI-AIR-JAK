#!/usr/bin/env node
/**
 * Zero-dependency headless Chrome (CDP) screenshot capture for all 6 AI AIR-JAK dashboard menus.
 * Saves crisp PNG screenshots into docs/screenshots/ for embedding in Word documentation.
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BASE_DIR = path.resolve(__dirname, "..");
const OUT_DIR = path.join(BASE_DIR, "docs", "screenshots");
fs.mkdirSync(OUT_DIR, { recursive: true });

const CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const DEBUG_PORT = 9233;
const TARGET_URLS = [
  process.env.STREAMLIT_URL || "http://localhost:8501",
  "https://ai-air-jak-b4dpvx5vv8bf6tcdpfzgey.streamlit.app/",
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function pickReachableUrl() {
  for (const url of TARGET_URLS) {
    try {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 5000);
      const res = await fetch(url, { signal: ctrl.signal });
      clearTimeout(t);
      if (res.ok) {
        console.log("Using live Streamlit URL:", url);
        return url;
      }
    } catch {
      console.log("URL not reachable, trying next:", url);
    }
  }
  throw new Error("Neither localhost:8501 nor Streamlit Cloud URL is reachable.");
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.ready = new Promise((resolve, reject) => {
      this.ws.onopen = () => resolve();
      this.ws.onerror = (err) => reject(err);
    });
    this.ws.onmessage = (evt) => {
      const msg = JSON.parse(evt.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    };
  }
  async send(method, params = {}) {
    await this.ready;
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async evalJS(expression) {
    const res = await this.send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (res.exceptionDetails) {
      throw new Error(`JS error: ${JSON.stringify(res.exceptionDetails)}`);
    }
    return res.result ? res.result.value : undefined;
  }
  close() {
    this.ws.close();
  }
}

async function waitForStreamlitReady(cdp, timeoutMs = 45000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const state = await cdp.evalJS(`(() => {
      const sidebar = document.querySelector('[data-testid="stSidebar"]');
      const buttons = sidebar ? Array.from(sidebar.querySelectorAll('button')).map(b => b.innerText) : [];
      const running = document.querySelector('[data-testid="stStatusWidget"]')?.innerText || '';
      const spinners = document.querySelectorAll('[data-testid="stSpinner"]').length;
      const iframes = document.querySelectorAll('iframe').length;
      return { hasSidebar: !!sidebar, btnCount: buttons.length, running, spinners, iframes };
    })()`);
    if (state && state.hasSidebar && state.btnCount >= 6 && !state.running.toLowerCase().includes("running") && state.spinners === 0) {
      await sleep(3200); // Extra settle time for Plotly & PyDeck/CARTO map tiles
      return;
    }
    await sleep(800);
  }
  console.log("Warning: Streamlit ready wait timed out, proceeding anyway.");
}

async function clickSidebarMenu(cdp, keyword) {
  const clicked = await cdp.evalJS(`(() => {
    const sidebar = document.querySelector('[data-testid="stSidebar"]');
    if (!sidebar) return false;
    const btns = Array.from(sidebar.querySelectorAll('button'));
    const target = btns.find(b => (b.innerText || '').includes(${JSON.stringify(keyword)}));
    if (!target) return false;
    target.click();
    return true;
  })()`);
  if (!clicked) throw new Error(`Sidebar button containing "${keyword}" not found.`);
  await sleep(1200);
  await waitForStreamlitReady(cdp);
}

async function clickMainTab(cdp, tabText) {
  const clicked = await cdp.evalJS(`(() => {
    const tabs = Array.from(document.querySelectorAll('[data-baseweb="tab"], button[role="tab"], [role="tab"]'));
    const target = tabs.find(t => (t.innerText || '').includes(${JSON.stringify(tabText)}));
    if (!target) return false;
    target.click();
    return true;
  })()`);
  if (!clicked) {
    console.log(`Tab "${tabText}" not found`);
    return false;
  }
  await sleep(2500);
  return true;
}

async function scrollMain(cdp, yPos) {
  await cdp.evalJS(`(() => {
    const scrollers = [
      document.querySelector('[data-testid="stMain"]'),
      document.querySelector('[data-testid="stAppViewContainer"]'),
      document.querySelector('section.main'),
      document.documentElement,
    ].filter(Boolean);
    for (const el of scrollers) {
      el.scrollTop = ${yPos};
    }
    window.scrollTo(0, ${yPos});
  })()`);
  await sleep(1200);
}

async function saveShot(cdp, filename, clipHeight = 960) {
  const { data } = await cdp.send("Page.captureScreenshot", {
    format: "png",
    fromSurface: true,
    clip: { x: 0, y: 0, width: 1440, height: clipHeight, scale: 1 },
  });
  const outPath = path.join(OUT_DIR, filename);
  fs.writeFileSync(outPath, Buffer.from(data, "base64"));
  console.log(`Saved ${filename} (${Math.round(fs.statSync(outPath).size / 1024)} KB)`);
}

async function main() {
  const url = await pickReachableUrl();
  const userDataDir = `/tmp/chrome-airjak-shot-${Date.now()}`;
  fs.mkdirSync(userDataDir, { recursive: true });
  const chrome = spawn(
    CHROME_BIN,
    [
      "--headless",
      `--remote-debugging-port=${DEBUG_PORT}`,
      "--remote-allow-origins=*",
      `--user-data-dir=${userDataDir}`,
      "--window-size=1440,980",
      "--force-device-scale-factor=1.5",
      "--hide-scrollbars",
      "--ignore-gpu-blocklist",
      "--no-first-run",
      "--no-default-browser-check",
      "about:blank",
    ],
    { stdio: ["ignore", "pipe", "pipe"] }
  );
  let chromeErr = "";
  chrome.stderr.on("data", (d) => {
    chromeErr += d.toString();
  });
  chrome.on("exit", (code, sig) => {
    console.log(`Chrome exited early: code=${code}, sig=${sig}`);
  });

  try {
    // Wait for Chrome DevTools endpoint
    let wsUrl = null;
    for (let i = 0; i < 40; i++) {
      try {
        const res = await fetch(`http://127.0.0.1:${DEBUG_PORT}/json/list`);
        const pages = await res.json();
        const page = pages.find((p) => p.type === "page") || pages[0];
        if (page && page.webSocketDebuggerUrl) {
          wsUrl = page.webSocketDebuggerUrl;
          break;
        }
      } catch {
        // retry
      }
      await sleep(500);
    }
    if (!wsUrl) {
      throw new Error(`Failed to connect to headless Chrome CDP. Chrome stderr:\n${chromeErr.slice(0, 1500)}`);
    }

    const cdp = new CDPClient(wsUrl);
    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1440,
      height: 980,
      deviceScaleFactor: 1.5,
      mobile: false,
    });

    console.log("Navigating to", url);
    await cdp.send("Page.navigate", { url });
    await waitForStreamlitReady(cdp, 60000);
    await sleep(3000); // wait for CARTO map tiles on initial load

    // 1. Map & Overview (Top + Middle Traffic + Bottom 4 Pollutants)
    await scrollMain(cdp, 0);
    await saveShot(cdp, "01_map_overview_top.png", 960);
    await scrollMain(cdp, 980);
    await saveShot(cdp, "02_map_overview_traffic_pollutants.png", 960);

    // 2. Spatial Analysis (GIS + Overlay unclipped, then Bottom Correlation & Matrix)
    await clickSidebarMenu(cdp, "Spatial Analysis");
    await sleep(3200);
    await scrollMain(cdp, 340);
    await saveShot(cdp, "03_spatial_analysis_top.png", 960);
    await scrollMain(cdp, 1080);
    await saveShot(cdp, "04_spatial_analysis_bottom.png", 960);

    // 3. AI Forecast (1-6h) (KPI + Full Dual-Axis Chart, then Table + 6-Pollutant Impact)
    await clickSidebarMenu(cdp, "AI Forecast");
    await sleep(2200);
    await scrollMain(cdp, 220);
    await saveShot(cdp, "05_ai_forecast_top.png", 960);
    await scrollMain(cdp, 960);
    await saveShot(cdp, "06_ai_forecast_bottom.png", 960);

    // 4. Info Hub (SHAP)
    await clickSidebarMenu(cdp, "Info Hub");
    await sleep(2000);
    await scrollMain(cdp, 0);
    await saveShot(cdp, "07_info_hub_shap.png", 960);

    // 5. Causal / PCMCI
    await clickSidebarMenu(cdp, "Causal");
    await sleep(2000);
    await scrollMain(cdp, 0);
    await saveShot(cdp, "08_causal_pcmci.png", 960);

    // 6. Workspace & API (All 3 Tabs)
    await clickSidebarMenu(cdp, "Workspace");
    await sleep(2000);
    await scrollMain(cdp, 0);
    await saveShot(cdp, "09_workspace_readiness.png", 960);

    if (await clickMainTab(cdp, "Model Validation")) {
      await scrollMain(cdp, 420);
      await saveShot(cdp, "10_workspace_models.png", 960);
    }
    if (await clickMainTab(cdp, "SaaS API")) {
      await scrollMain(cdp, 220);
      await saveShot(cdp, "11_workspace_api.png", 960);
    }

    cdp.close();
    console.log("All screenshots captured successfully in:", OUT_DIR);
  } finally {
    chrome.kill("SIGTERM");
    try {
      fs.rmSync(userDataDir, { recursive: true, force: true });
    } catch {
      // ignore
    }
  }
}

main().catch((err) => {
  console.error("Screenshot capture failed:", err);
  process.exit(1);
});

// runs one of the streamlit apps right in the browser with stlite (python compiled to webassembly),
// so github pages can host it without a server. poc.html and job.html both call this
import { mount } from "https://cdn.jsdelivr.net/npm/@stlite/browser@1.13.0/build/stlite.js";

// every file the apps need, loaded from this same site
const SHARED = [
  "hba/__init__.py",
  "hba/alert.py",
  "hba/config.py",
  "hba/cycles.py",
  "hba/messages.py",
  "hba/pricing.py",
  "hba/simulate.py",
  "hba/templates/alert_email.html",
  "run_alerts.py",
  "data/billing.csv",
  "data/mdms_daily_usage.csv",
];

// entrypoint is the app to run: poc_app.py or app.py
export function runApp(entrypoint) {
  const files = {};
  for (const path of [entrypoint, ...SHARED]) {
    files[path] = { url: "./" + path };
  }
  mount(
    {
      requirements: ["pandas", "numpy", "matplotlib"],
      entrypoint,
      files,
    },
    document.getElementById("root"),
  );
}

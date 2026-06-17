import "tabulator-tables/dist/css/tabulator.min.css";
import "./styles/app.css";
import { showLoginPage } from "./app/loginView";
import { MainApp } from "./app/mainApp";

async function boot(): Promise<void> {
  const root = document.getElementById("app");
  if (!root) return;

  const login = await showLoginPage(root);
  const app = new MainApp(root, login.api);
  await app.mount();
}

boot().catch((e) => {
  const root = document.getElementById("app");
  if (root) {
    root.innerHTML = `<div style="padding:24px;color:#b91c1c">启动失败：${escapeHtml(
      e instanceof Error ? e.message : String(e)
    )}</div>`;
  }
  console.error(e);
});

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

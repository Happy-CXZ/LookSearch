import {
  ApiClient,
  ApiError,
  type BootstrapResponse,
  getDemoMode,
  setDemoMode,
} from "../api/client";

export type LoginResult = {
  api: ApiClient;
  bootstrap: BootstrapResponse;
};

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function tableTreeLabel(name: string, comment?: string): string {
  const c = (comment || "").trim();
  return c || name;
}

export async function showLoginPage(root: HTMLElement): Promise<LoginResult> {
  if (new URLSearchParams(location.search).get("demo") === "1") {
    setDemoMode(true);
  }
  root.innerHTML = "";
  const page = document.createElement("div");
  page.className = "login-page";
  page.innerHTML = `
    <div class="login-card">
      <h1>医智互通数据查询</h1>
      <p class="login-bind" id="bind-info">正在识别本机院区…</p>
      <div class="login-field" id="tenant-field" style="display:none">
        <label for="tenant-select">选择院区</label>
        <select id="tenant-select"></select>
      </div>
      <div class="login-field">
        <label for="username">用户名</label>
        <input id="username" type="text" autocomplete="username" />
      </div>
      <div class="login-field">
        <label for="password">密码</label>
        <input id="password" type="password" autocomplete="current-password" />
      </div>
      <p class="login-error" id="login-error"></p>
      <div class="login-actions">
        <button type="button" class="btn btn-primary" id="btn-login" disabled>登录</button>
        <button type="button" class="btn" id="btn-demo" title="无需后端，内置演示数据">演示</button>
      </div>
      <p class="login-demo-hint">推荐使用 Chrome 浏览器。演示模式任意非空账号即可登录。</p>
    </div>`;
  root.appendChild(page);

  const api = new ApiClient();
  const bindInfo = page.querySelector("#bind-info") as HTMLElement;
  const errEl = page.querySelector("#login-error") as HTMLElement;
  const btnLogin = page.querySelector("#btn-login") as HTMLButtonElement;
  const btnDemo = page.querySelector("#btn-demo") as HTMLButtonElement;
  const tenantField = page.querySelector("#tenant-field") as HTMLElement;
  const usernameInput = page.querySelector("#username") as HTMLInputElement;
  const passwordInput = page.querySelector("#password") as HTMLInputElement;

  let bootstrap: BootstrapResponse = { ok: false, client_ip: "" };

  const renderBootstrap = (b: BootstrapResponse) => {
    bootstrap = b;
    if (!b.ok) {
      bindInfo.textContent = b.message || "无法识别本机院区，请联系管理员配置 IP 绑定。";
      bindInfo.style.color = "#b91c1c";
      btnLogin.disabled = true;
      return;
    }
    const ip = b.client_ip ? `（${b.client_ip}）` : "";
    if (b.bind_type === "bureau" && b.tenants?.length) {
      tenantField.style.display = "none";
      bindInfo.textContent = `${b.bind_label || "卫健局"} ${ip} · 登录后在主界面选择院区`;
    } else {
      tenantField.style.display = "none";
      const label = b.bind_label || b.tenant?.hospital_name || "已绑定院区";
      bindInfo.textContent = `${label} ${ip}`;
    }
    bindInfo.style.color = "";
    btnLogin.disabled = false;
  };

  try {
    renderBootstrap(await api.bootstrap());
  } catch (e) {
    bindInfo.textContent =
      e instanceof ApiError
        ? e.message
        : "无法连接服务器，可点击「演示」体验界面。";
    bindInfo.style.color = "#b91c1c";
  }

  if (getDemoMode()) {
    bindInfo.textContent += " · 演示模式";
  }

  btnDemo.addEventListener("click", () => {
    setDemoMode(true);
    location.reload();
  });

  const doLogin = async (): Promise<LoginResult | null> => {
    errEl.textContent = "";
    const user = usernameInput.value.trim();
    const pwd = passwordInput.value;
    if (!user || !pwd) {
      errEl.textContent = "请输入用户名和密码。";
      return null;
    }
    btnLogin.disabled = true;
    try {
      await api.login(user, pwd);
      return { api, bootstrap };
    } catch (e) {
      errEl.textContent = e instanceof ApiError ? e.message : "登录失败";
      btnLogin.disabled = false;
      return null;
    }
  };

  return new Promise((resolve) => {
    const submit = async () => {
      const result = await doLogin();
      if (result) resolve(result);
    };
    btnLogin.addEventListener("click", () => void submit());
    passwordInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") void submit();
    });
    usernameInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") passwordInput.focus();
    });
  });
}

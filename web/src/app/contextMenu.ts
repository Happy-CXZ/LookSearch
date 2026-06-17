import { escapeHtml } from "../utils/html";

export type HeaderMenuActions = {
  onFixThrough: (field: string) => void;
  onUnfix: () => void;
  onHideField: (field: string) => void;
  onShowAllHidden: () => void;
  canUnfix: boolean;
  hasHidden: boolean;
};

export function showHeaderContextMenu(
  x: number,
  y: number,
  field: string,
  fieldLabel: string,
  actions: HeaderMenuActions
): void {
  closeHeaderContextMenu();
  const menu = document.createElement("div");
  menu.className = "ctx-menu";
  menu.id = "header-ctx-menu";
  menu.innerHTML = `
    <div class="ctx-menu-title">${escapeHtml(fieldLabel)}</div>
    <button type="button" data-act="fix">固定至此列</button>
    <button type="button" data-act="unfix"${actions.canUnfix ? "" : " disabled"}>取消固定列</button>
    <hr/>
    <button type="button" data-act="hide">隐藏</button>
    <button type="button" data-act="show-all"${actions.hasHidden ? "" : " disabled"}>取消所有隐藏列</button>
    <p class="ctx-menu-hint">Shift+点击表头可多选列</p>`;
  document.body.appendChild(menu);
  positionMenu(menu, x, y);

  menu.querySelector('[data-act="fix"]')!.addEventListener("click", () => {
    actions.onFixThrough(field);
    closeHeaderContextMenu();
  });
  menu.querySelector('[data-act="unfix"]')!.addEventListener("click", () => {
    actions.onUnfix();
    closeHeaderContextMenu();
  });
  menu.querySelector('[data-act="hide"]')!.addEventListener("click", () => {
    actions.onHideField(field);
    closeHeaderContextMenu();
  });
  menu.querySelector('[data-act="show-all"]')!.addEventListener("click", () => {
    actions.onShowAllHidden();
    closeHeaderContextMenu();
  });

  const onDoc = (ev: MouseEvent) => {
    if (menu.contains(ev.target as Node)) return;
    closeHeaderContextMenu();
  };
  const onKey = (ev: KeyboardEvent) => {
    if (ev.key === "Escape") closeHeaderContextMenu();
  };
  setTimeout(() => document.addEventListener("mousedown", onDoc), 0);
  document.addEventListener("keydown", onKey);
  menu.dataset.cleanup = "1";
  (menu as unknown as { _cleanup: () => void })._cleanup = () => {
    document.removeEventListener("mousedown", onDoc);
    document.removeEventListener("keydown", onKey);
  };
}

export function closeHeaderContextMenu(): void {
  const menu = document.getElementById("header-ctx-menu");
  if (menu) {
    const c = (menu as unknown as { _cleanup?: () => void })._cleanup;
    c?.();
    menu.remove();
  }
}

function positionMenu(menu: HTMLElement, x: number, y: number): void {
  menu.style.left = `${x}px`;
  menu.style.top = `${y}px`;
  const r = menu.getBoundingClientRect();
  let left = x;
  let top = y;
  if (left + r.width > window.innerWidth - 8) left = window.innerWidth - r.width - 8;
  if (top + r.height > window.innerHeight - 8) top = window.innerHeight - r.height - 8;
  menu.style.left = `${Math.max(8, left)}px`;
  menu.style.top = `${Math.max(8, top)}px`;
}

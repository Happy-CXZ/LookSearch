import { MARK_COLORS } from "../utils/cellMarks";
import { escapeHtml } from "../utils/html";
import { closeHeaderContextMenu } from "./contextMenu";

export type MarkMenuActions = {
  onColor: (hex: string) => void;
  onClear: () => void;
};

export function showMarkMenu(
  x: number,
  y: number,
  actions: MarkMenuActions,
  title = "标记"
): void {
  closeMarkMenu();
  closeHeaderContextMenu();
  const menu = document.createElement("div");
  menu.className = "ctx-menu mark-menu";
  menu.id = "mark-ctx-menu";
  const colorBtns = MARK_COLORS.map(
    (c) =>
      `<button type="button" data-color="${c.hex}" title="${escapeHtml(c.label)}" ` +
      `style="--mark:${c.hex}"><span class="mark-swatch"></span>${escapeHtml(c.label)}</button>`
  ).join("");
  menu.innerHTML = `
    <div class="ctx-menu-title">${escapeHtml(title)}</div>
    ${colorBtns}
    <hr/>
    <button type="button" data-act="clear">取消标记</button>`;
  document.body.appendChild(menu);
  positionMenu(menu, x, y);

  menu.querySelectorAll("[data-color]").forEach((btn) => {
    btn.addEventListener("click", () => {
      actions.onColor((btn as HTMLElement).getAttribute("data-color") || "");
      closeMarkMenu();
    });
  });
  menu.querySelector('[data-act="clear"]')!.addEventListener("click", () => {
    actions.onClear();
    closeMarkMenu();
  });

  const onDoc = (ev: MouseEvent) => {
    if (menu.contains(ev.target as Node)) return;
    closeMarkMenu();
  };
  const onKey = (ev: KeyboardEvent) => {
    if (ev.key === "Escape") closeMarkMenu();
  };
  setTimeout(() => document.addEventListener("mousedown", onDoc), 0);
  document.addEventListener("keydown", onKey);
  (menu as unknown as { _cleanup: () => void })._cleanup = () => {
    document.removeEventListener("mousedown", onDoc);
    document.removeEventListener("keydown", onKey);
  };
}

export function closeMarkMenu(): void {
  const menu = document.getElementById("mark-ctx-menu");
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

import type { ColumnMeta } from "../api/client";
import { colLabel } from "../utils/storage";
import { escapeAttr, escapeHtml } from "../utils/html";

export type WhitelistHandlers = {
  onBack: () => void;
  onReload: () => void;
  onSave: (searchable: string[], copyable: string[]) => Promise<void>;
};

export class WhitelistView {
  private root: HTMLElement;
  private bodyEl!: HTMLElement;
  private hintEl!: HTMLElement;
  private btnSave!: HTMLButtonElement;
  private tableName = "";
  private columnMeta: ColumnMeta[] = [];
  private isAdmin = false;
  private handlers: WhitelistHandlers;

  constructor(parent: HTMLElement, handlers: WhitelistHandlers) {
    this.handlers = handlers;
    this.root = document.createElement("section");
    this.root.className = "whitelist-panel hidden";
    this.root.innerHTML = `
      <div class="whitelist-head">
        <button type="button" class="btn" id="wl-back">返回查询</button>
        <span id="wl-title">列白名单</span>
      </div>
      <p class="whitelist-hint" id="wl-hint"></p>
      <div class="whitelist-table-wrap">
        <table class="whitelist-table">
          <thead>
            <tr>
              <th class="wl-col-name">列</th>
              <th class="wl-col-check">全局模糊白名单</th>
              <th class="wl-col-check">可复制白名单</th>
            </tr>
          </thead>
          <tbody id="wl-body"></tbody>
        </table>
      </div>
      <div class="whitelist-foot">
        <button type="button" class="btn btn-primary hidden" id="wl-save">保存白名单</button>
        <button type="button" class="btn" id="wl-reload">重新载入</button>
      </div>`;
    parent.appendChild(this.root);
    this.bodyEl = this.root.querySelector("#wl-body")!;
    this.hintEl = this.root.querySelector("#wl-hint")!;
    this.btnSave = this.root.querySelector("#wl-save") as HTMLButtonElement;
    this.root.querySelector("#wl-back")!.addEventListener("click", () => this.handlers.onBack());
    this.root.querySelector("#wl-reload")!.addEventListener("click", () => this.handlers.onReload());
    this.btnSave.addEventListener("click", () => void this.save());
  }

  isVisible(): boolean {
    return !this.root.classList.contains("hidden");
  }

  show(
    tableName: string,
    columnMeta: ColumnMeta[],
    searchable: string[],
    copyable: string[],
    isAdmin: boolean
  ): void {
    this.tableName = tableName;
    this.columnMeta = columnMeta;
    this.isAdmin = isAdmin;
    this.root.classList.remove("hidden");

    const title = this.root.querySelector("#wl-title")!;
    title.textContent = isAdmin ? "设置各表白名单" : "查看列白名单";
    this.btnSave.classList.toggle("hidden", !isAdmin);
    const reloadBtn = this.root.querySelector("#wl-reload") as HTMLButtonElement;
    reloadBtn.textContent = isAdmin ? "重新载入" : "返回查询";

    const searchSet = new Set(searchable);
    const copySet = new Set(copyable);

    this.bodyEl.innerHTML = columnMeta
      .map((col) => {
        const name = col.name;
        const label = colLabel(col);
        if (isAdmin) {
          const sChk = searchSet.has(name) ? "checked" : "";
          const cChk = copySet.has(name) ? "checked" : "";
          return `<tr data-field="${escapeAttr(name)}">
            <td class="wl-col-name" title="${escapeAttr(name)}">${escapeHtml(label)}</td>
            <td class="wl-col-check"><input type="checkbox" data-kind="search" ${sChk}/></td>
            <td class="wl-col-check"><input type="checkbox" data-kind="copy" ${cChk}/></td>
          </tr>`;
        }
        return `<tr>
            <td class="wl-col-name" title="${escapeAttr(name)}">${escapeHtml(label)}</td>
            <td class="wl-col-check">${searchSet.has(name) ? "是" : "否"}</td>
            <td class="wl-col-check">${copySet.has(name) ? "是" : "否"}</td>
          </tr>`;
      })
      .join("");

    let hint = `当前表：${tableName}。`;
    hint += isAdmin
      ? " 修改勾选后点击「保存白名单」写入网关。"
      : " 当前为只读查看，如需调整请联系管理员。";
    this.hintEl.textContent = hint;
  }

  hide(): void {
    this.root.classList.add("hidden");
  }

  private async save(): Promise<void> {
    if (!this.isAdmin || !this.tableName) return;
    const searchable: string[] = [];
    const copyable: string[] = [];
    this.bodyEl.querySelectorAll("tr[data-field]").forEach((tr) => {
      const field = tr.getAttribute("data-field")!;
      if ((tr.querySelector('[data-kind="search"]') as HTMLInputElement)?.checked) {
        searchable.push(field);
      }
      if ((tr.querySelector('[data-kind="copy"]') as HTMLInputElement)?.checked) {
        copyable.push(field);
      }
    });
    this.btnSave.disabled = true;
    try {
      await this.handlers.onSave(searchable, copyable);
      this.hintEl.textContent = "白名单已保存。";
    } finally {
      this.btnSave.disabled = false;
    }
  }
}

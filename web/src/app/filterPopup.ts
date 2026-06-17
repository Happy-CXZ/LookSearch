import type { ApiClient } from "../api/client";
import { escapeAttr, escapeHtml } from "../utils/html";

export type ColumnFilterState = { column: string; values: string[] };

export function getColumnFilter(
  filters: ColumnFilterState[],
  column: string
): string[] | null {
  const f = filters.find((x) => x.column === column);
  return f?.values?.length ? f.values : null;
}

export function setColumnFilter(
  filters: ColumnFilterState[],
  column: string,
  values: string[] | null
): ColumnFilterState[] {
  const rest = filters.filter((x) => x.column !== column);
  if (values?.length) rest.push({ column, values });
  return rest;
}

const FILTER_ICON = `<svg viewBox="0 0 16 16" fill="currentColor"><path d="M1 2h14l-5 6v5l-4 2V8L1 2z"/></svg>`;

export function filterButtonHtml(active: boolean): string {
  return `<button type="button" class="col-filter-btn${active ? " active" : ""}" data-action="col-filter" title="列筛选">${FILTER_ICON}</button>`;
}

type ValueItem = { value: string; count: number };

export class FilterPopup {
  private el: HTMLDivElement | null = null;
  private anchor: HTMLElement | null = null;
  private onClose: (() => void) | null = null;
  private debounceTimer: ReturnType<typeof setTimeout> | null = null;

  close(): void {
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    if (this.onClose) {
      this.onClose();
      this.onClose = null;
    }
    this.el?.remove();
    this.el = null;
    this.anchor = null;
  }

  async open(opts: {
    anchor: HTMLElement;
    table: string;
    column: string;
    columnLabel: string;
    api: ApiClient;
    selected: string[];
    onApply: (values: string[] | null) => void;
    onSort?: (direction: "asc" | "desc") => void;
    onClear?: () => void;
  }): Promise<void> {
    this.close();
    this.anchor = opts.anchor;
    const popup = document.createElement("div");
    popup.className = "filter-popup";
    popup.innerHTML = `
      <div class="filter-popup-head">筛选：${escapeHtml(opts.columnLabel)}</div>
      <div class="filter-popup-toolbar">
        <button type="button" class="btn btn-sm" data-act="sort-asc">升序</button>
        <button type="button" class="btn btn-sm" data-act="sort-desc">降序</button>
        <select data-act="list-sort" class="btn btn-sm">
          <option value="count">按数量</option>
          <option value="name">按名称</option>
        </select>
      </div>
      <div class="filter-popup-search"><input type="search" placeholder="搜索取值（服务端）…" /></div>
      <div class="filter-popup-list"><div class="filter-loading">加载中…</div></div>
      <div class="filter-popup-foot">
        <button type="button" class="btn btn-sm" data-act="only">仅此</button>
        <button type="button" class="btn btn-sm" data-act="invert">反选</button>
        <button type="button" class="btn btn-sm" data-act="all">全选</button>
        <button type="button" class="btn btn-sm" data-act="none">清空</button>
        <button type="button" class="btn btn-sm" data-act="clear-filter">清除筛选</button>
        <button type="button" class="btn btn-sm btn-primary" data-act="ok">确定</button>
      </div>`;
    document.body.appendChild(popup);
    this.el = popup;
    positionPopup(popup, opts.anchor);

    const listEl = popup.querySelector(".filter-popup-list") as HTMLDivElement;
    const searchInput = popup.querySelector("input") as HTMLInputElement;
    const listSort = popup.querySelector('[data-act="list-sort"]') as HTMLSelectElement;
    let items: ValueItem[] = [];
    let totalRows = 0;
    const checked = new Set(opts.selected);
    let lastClicked = opts.selected[0] || "";

    const sortItems = (list: ValueItem[]): ValueItem[] => {
      const copy = [...list];
      if (listSort.value === "name") {
        copy.sort((a, b) => a.value.localeCompare(b.value, "zh-CN", { numeric: true }));
      } else {
        copy.sort((a, b) => b.count - a.count);
      }
      return copy;
    };

    const applyOnly = (value: string) => {
      const v = value.trim();
      if (!v) return;
      this.close();
      opts.onApply([v]);
    };

    /** 只更新勾选状态，不重建列表（对齐桌面端，避免卡顿） */
    const syncCheckboxes = () => {
      listEl.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
        const input = cb as HTMLInputElement;
        input.checked = checked.has(input.value);
      });
    };

    const renderList = () => {
      const sorted = sortItems(items);
      if (!sorted.length) {
        listEl.innerHTML = `<div class="filter-loading">无匹配项</div>`;
        return;
      }
      const frag = document.createDocumentFragment();
      for (const i of sorted) {
        const pct = totalRows > 0 ? ((i.count / totalRows) * 100).toFixed(1) : "0";
        const label = document.createElement("label");
        label.setAttribute("data-value", i.value);
        label.innerHTML = `<input type="checkbox" value="${escapeAttr(i.value)}" ${
          checked.has(i.value) ? "checked" : ""
        }/>
            <span class="filter-value-text">${escapeHtml(i.value)} <span class="filter-meta">(${i.count}, ${pct}%)</span></span>
            <button type="button" class="filter-only-link" data-only="${escapeAttr(i.value)}">仅此</button>`;
        frag.appendChild(label);
      }
      listEl.replaceChildren(frag);
    };

    listEl.addEventListener("change", (ev) => {
      const cb = (ev.target as HTMLElement).closest('input[type="checkbox"]') as HTMLInputElement | null;
      if (!cb || !listEl.contains(cb)) return;
      if (cb.checked) checked.add(cb.value);
      else checked.delete(cb.value);
    });
    listEl.addEventListener("click", (ev) => {
      const onlyBtn = (ev.target as HTMLElement).closest("[data-only]") as HTMLElement | null;
      if (onlyBtn && listEl.contains(onlyBtn)) {
        ev.preventDefault();
        ev.stopPropagation();
        applyOnly(onlyBtn.getAttribute("data-only") || "");
        return;
      }
      const cb = (ev.target as HTMLElement).closest('input[type="checkbox"]') as HTMLInputElement | null;
      if (cb && listEl.contains(cb)) {
        ev.stopPropagation();
        lastClicked = cb.value;
      }
    });

    const fetchItems = async (q: string) => {
      listEl.innerHTML = `<div class="filter-loading">加载中…</div>`;
      try {
        const data = await opts.api.columnValues(opts.table, opts.column, q);
        items = data.items || [];
        totalRows = items.reduce((s, i) => s + i.count, 0);
        renderList();
      } catch (e) {
        listEl.innerHTML = `<div class="filter-error">${escapeHtml(
          e instanceof Error ? e.message : "加载失败"
        )}</div>`;
      }
    };

    void fetchItems("");

    searchInput.addEventListener("input", () => {
      if (this.debounceTimer) clearTimeout(this.debounceTimer);
      this.debounceTimer = setTimeout(() => void fetchItems(searchInput.value.trim()), 280);
    });
    listSort.addEventListener("change", () => renderList());

    const stop = (ev: Event) => ev.stopPropagation();

    popup.querySelector('[data-act="sort-asc"]')?.addEventListener("click", (ev) => {
      stop(ev);
      this.close();
      opts.onSort?.("asc");
    });
    popup.querySelector('[data-act="sort-desc"]')?.addEventListener("click", (ev) => {
      stop(ev);
      this.close();
      opts.onSort?.("desc");
    });
    popup.querySelector('[data-act="only"]')?.addEventListener("click", (ev) => {
      stop(ev);
      let target = lastClicked;
      if (!target) {
        for (const v of checked) {
          target = v;
          break;
        }
      }
      if (!target && items.length) target = items[0].value;
      applyOnly(target);
    });
    popup.querySelector('[data-act="invert"]')?.addEventListener("click", (ev) => {
      stop(ev);
      for (const i of items) {
        if (checked.has(i.value)) checked.delete(i.value);
        else checked.add(i.value);
      }
      syncCheckboxes();
    });
    popup.querySelector('[data-act="all"]')?.addEventListener("click", (ev) => {
      stop(ev);
      for (const i of items) checked.add(i.value);
      syncCheckboxes();
    });
    popup.querySelector('[data-act="none"]')?.addEventListener("click", (ev) => {
      stop(ev);
      checked.clear();
      syncCheckboxes();
    });
    popup.querySelector('[data-act="clear-filter"]')?.addEventListener("click", (ev) => {
      stop(ev);
      this.close();
      opts.onClear?.();
    });
    popup.querySelector('[data-act="ok"]')?.addEventListener("click", (ev) => {
      stop(ev);
      const vals = [...checked];
      this.close();
      opts.onApply(vals.length ? vals : null);
    });

    const onDoc = (ev: MouseEvent) => {
      const t = ev.target as Node;
      if (popup.contains(t) || opts.anchor.contains(t)) return;
      this.close();
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") this.close();
    };
    const onResize = () => {
      if (this.el && this.anchor) positionPopup(this.el, this.anchor);
    };
    setTimeout(() => document.addEventListener("click", onDoc, true), 0);
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    this.onClose = () => {
      document.removeEventListener("click", onDoc, true);
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", onResize);
    };
  }
}

function positionPopup(popup: HTMLElement, anchor: HTMLElement): void {
  const r = anchor.getBoundingClientRect();
  const pw = popup.offsetWidth || 280;
  let left = r.left;
  let top = r.bottom + 4;
  if (left + pw > window.innerWidth - 8) left = window.innerWidth - pw - 8;
  if (top + 400 > window.innerHeight - 8) top = Math.max(8, r.top - 400 - 4);
  popup.style.left = `${Math.max(8, left)}px`;
  popup.style.top = `${top}px`;
}

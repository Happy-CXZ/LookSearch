import { TabulatorFull as Tabulator } from "tabulator-tables";
import type { ColumnMeta } from "../api/client";
import { colLabel, loadLayout, saveLayout, type TableLayout } from "../utils/storage";
import {
  applyCellMark,
  applyRowMark,
  clearCellMark,
  clearRowMark,
  isInternalField,
  loadMarks,
  markColorForCell,
  pruneStaleMarks,
  rowKeyFromData,
  saveMarks,
  type MarkStore,
} from "../utils/cellMarks";
import { filterButtonHtml, FilterPopup, getColumnFilter } from "./filterPopup";
import { closeHeaderContextMenu, showHeaderContextMenu } from "./contextMenu";
import { closeMarkMenu, showMarkMenu } from "./markMenu";
import { escapeHtml } from "../utils/html";

export type GridSort = { column: string | null; direction: "asc" | "desc" };

export type GridCallbacks = {
  onSortChange: (sort: GridSort) => void;
  onLayoutChange: (layout: TableLayout) => void;
  onFilterClick: (field: string, anchor: HTMLElement) => void;
  onZoomWheel?: (delta: number) => void;
};

const BASE_FONT_PX = 13;
const WRAP_ROW_MIN_HEIGHT = 28;
/** 双击列边界自适应上限（与桌面端 AUTO_COLUMN_MAX_WIDTH 一致） */
const AUTO_COLUMN_MAX_WIDTH = 480;
const COL_MIN_WIDTH = 60;
const COL_AUTO_PAD = 16;
const FILTER_BTN_WIDTH = 22;

let measureCanvas: HTMLCanvasElement | null = null;

function measureTextWidth(text: string, font: string): number {
  if (!measureCanvas) measureCanvas = document.createElement("canvas");
  const ctx = measureCanvas.getContext("2d");
  if (!ctx) return 0;
  ctx.font = font;
  return ctx.measureText(text).width;
}

function cellFontStyle(el: HTMLElement): string {
  const cs = window.getComputedStyle(el);
  return `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
}

type TabulatorRowManager = {
  normalizeHeight: (force?: boolean) => void;
  adjustTableSize?: () => void;
};

const ZOOM_LAYOUT_SYNC_MS = 120;

export class DataGrid {
  private table: Tabulator | null = null;
  private container: HTMLElement;
  private scaler: HTMLElement;
  private host: HTMLElement;
  private popup = new FilterPopup();
  private wrapMode = false;
  private zoom = 100;
  private layout: TableLayout = { columnWidths: {}, hidden: [], fixedThrough: "" };
  private columnFilters: { column: string; values: string[] }[] = [];
  private callbacks: GridCallbacks;
  private currentTable = "";
  private schema = "";
  private fields: string[] = [];
  private pkColumns: string[] = [];
  private metaByName: Record<string, ColumnMeta> = {};
  private copyable = new Set<string>();
  private markStore: MarkStore = { rowMarks: {}, cellMarks: {} };
  private markSaveTimer: ReturnType<typeof setTimeout> | null = null;
  private headerSelStart: number | null = null;
  private headerSelEnd: number | null = null;
  private sort: GridSort = { column: null, direction: "asc" };
  private lastSortKey = "";
  private sortFromUser = false;
  private tableBuilt = false;
  private pendingRows: Record<string, unknown>[] | null = null;
  private suppressSortEvent = false;
  private tooltipEl: HTMLElement | null = null;
  private tooltipCell: HTMLElement | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private zoomLayoutSyncTimer: ReturnType<typeof setTimeout> | null = null;
  private resizeZoomRaf = 0;
  private wheelZoomAccum = 0;
  private wheelZoomRaf = 0;

  constructor(parent: HTMLElement, callbacks: GridCallbacks) {
    this.callbacks = callbacks;
    this.host = parent;
    this.scaler = document.createElement("div");
    this.scaler.className = "grid-scaler";
    this.container = document.createElement("div");
    this.container.className = "grid-inner";
    this.container.style.height = "100%";
    this.container.style.fontSize = `${BASE_FONT_PX}px`;
    this.scaler.appendChild(this.container);
    parent.appendChild(this.scaler);
    this.resizeObserver = new ResizeObserver(() => {
      if (this.resizeZoomRaf) cancelAnimationFrame(this.resizeZoomRaf);
      this.resizeZoomRaf = requestAnimationFrame(() => {
        this.resizeZoomRaf = 0;
        this.applyZoomViewport();
      });
    });
    this.resizeObserver.observe(this.host);

    this.container.addEventListener("click", (ev) => {
      const btn = (ev.target as HTMLElement).closest('[data-action="col-filter"]');
      if (!btn) return;
      ev.stopPropagation();
      ev.preventDefault();
      const colEl = btn.closest(".tabulator-col");
      if (!colEl) return;
      const field = colEl.getAttribute("tabulator-field");
      if (field) this.callbacks.onFilterClick(field, btn as HTMLElement);
    });

    this.container.addEventListener("contextmenu", (ev) => {
      const cellEl = (ev.target as HTMLElement).closest(".tabulator-cell") as HTMLElement | null;
      const colEl = (ev.target as HTMLElement).closest(".tabulator-col");
      if (cellEl && !colEl) {
        ev.preventDefault();
        if (!this.table) return;
        const rowEl = cellEl.closest(".tabulator-row");
        const row = this.table.getRows().find((r) => r.getElement() === rowEl);
        const data = row?.getData() as Record<string, unknown> | undefined;
        if (!data) return;
        const rowKey = rowKeyFromData(data, this.pkColumns, this.fields);
        const isRowHeader = cellEl.classList.contains("tabulator-row-header");
        if (isRowHeader) {
          showMarkMenu(ev.clientX, ev.clientY, {
            onColor: (hex) => {
              applyRowMark(this.markStore, rowKey, hex);
              this.scheduleMarkSave();
              row?.reformat();
            },
            onClear: () => {
              clearRowMark(this.markStore, rowKey);
              this.scheduleMarkSave();
              row?.reformat();
            },
          }, "整行标记");
          return;
        }
        const field = cellEl.getAttribute("tabulator-field");
        if (!field) return;
        showMarkMenu(ev.clientX, ev.clientY, {
          onColor: (hex) => {
            applyCellMark(this.markStore, rowKey, field, hex);
            this.scheduleMarkSave();
            row?.reformat();
          },
          onClear: () => {
            clearCellMark(this.markStore, rowKey, field);
            this.scheduleMarkSave();
            row?.reformat();
          },
        }, "单元格标记");
        return;
      }
      if (!colEl) return;
      if ((ev.target as HTMLElement).closest('[data-action="col-filter"]')) return;
      ev.preventDefault();
      const field = colEl.getAttribute("tabulator-field");
      if (!field) return;
      const meta = this.metaByName[field];
      const label = meta ? colLabel(meta) : field;
      showHeaderContextMenu(ev.clientX, ev.clientY, field, label, {
        onFixThrough: (f) => {
          this.setFixedThrough(f);
        },
        onUnfix: () => this.clearFixedThrough(),
        onHideField: (f) => this.hideHeaderColumns(f),
        onShowAllHidden: () => this.showAllHidden(),
        canUnfix: Boolean(this.layout.fixedThrough),
        hasHidden: this.layout.hidden.length > 0,
      });
    });

    this.container.addEventListener("mousedown", (ev) => {
      if (ev.button !== 0) return;
      const colEl = (ev.target as HTMLElement).closest(".tabulator-col");
      if (!colEl || !(ev.target as HTMLElement).closest(".tabulator-header")) return;
      if ((ev.target as HTMLElement).closest('[data-action="col-filter"]')) return;
      const field = colEl.getAttribute("tabulator-field");
      if (field) this.updateHeaderSelection(field, ev.shiftKey);
    });

    parent.addEventListener("wheel", (ev) => {
      if (!ev.ctrlKey) return;
      ev.preventDefault();
      this.wheelZoomAccum += ev.deltaY < 0 ? 10 : -10;
      if (this.wheelZoomRaf) return;
      this.wheelZoomRaf = requestAnimationFrame(() => {
        this.wheelZoomRaf = 0;
        const delta = this.wheelZoomAccum;
        this.wheelZoomAccum = 0;
        if (delta) this.callbacks.onZoomWheel?.(delta);
      });
    }, { passive: false });

    document.addEventListener("copy", (ev) => this.onCopy(ev), true);
    this.bindCellTooltip();
    this.bindColumnAutoFit();
  }

  destroy(): void {
    this.resizeObserver?.disconnect();
    this.resizeObserver = null;
    if (this.zoomLayoutSyncTimer) clearTimeout(this.zoomLayoutSyncTimer);
    this.zoomLayoutSyncTimer = null;
    if (this.resizeZoomRaf) cancelAnimationFrame(this.resizeZoomRaf);
    this.resizeZoomRaf = 0;
    if (this.wheelZoomRaf) cancelAnimationFrame(this.wheelZoomRaf);
    this.wheelZoomRaf = 0;
    closeHeaderContextMenu();
    closeMarkMenu();
    if (this.markSaveTimer) clearTimeout(this.markSaveTimer);
    this.popup.close();
    this.hideCellTooltip();
    this.tooltipEl?.remove();
    this.tooltipEl = null;
    this.table?.destroy();
    this.table = null;
    this.scaler.remove();
  }

  setZoom(percent: number): void {
    this.zoom = Math.max(50, Math.min(200, percent));
    this.applyZoomViewport();
  }

  /** 与桌面端 QGraphicsView.scale 一致：整体缩放，行高/列宽/字号同比例放大 */
  private applyZoomViewport(): void {
    const factor = Math.max(0.01, this.zoom / 100);
    this.container.style.fontSize = `${BASE_FONT_PX}px`;
    if (Math.abs(factor - 1) < 0.001) {
      this.container.classList.remove("grid-zoomed");
      this.container.style.removeProperty("width");
      this.container.style.removeProperty("height");
      this.container.style.removeProperty("transform");
      this.container.style.removeProperty("transform-origin");
      this.container.style.height = "100%";
    } else {
      this.container.classList.add("grid-zoomed");
      const rect = this.host.getBoundingClientRect();
      const w = Math.max(320, Math.floor(rect.width / factor));
      const h = Math.max(240, Math.floor(rect.height / factor));
      // 绝对定位脱离文档流，避免 scale 后逻辑占位撑出下方空白
      this.container.style.setProperty("width", `${w}px`);
      this.container.style.setProperty("height", `${h}px`, "important");
      this.container.style.transform = `scale(${factor})`;
      this.container.style.transformOrigin = "0 0";
    }
    this.scheduleZoomLayoutSync();
  }

  /** 缩放过程中只改 CSS；停止操作后再轻量同步 Tabulator 滚动区尺寸 */
  private scheduleZoomLayoutSync(): void {
    if (!this.tableBuilt || !this.table) return;
    if (this.zoomLayoutSyncTimer) clearTimeout(this.zoomLayoutSyncTimer);
    this.zoomLayoutSyncTimer = setTimeout(() => {
      this.zoomLayoutSyncTimer = null;
      this.syncTableLayoutAfterZoom();
    }, ZOOM_LAYOUT_SYNC_MS);
  }

  private syncTableLayoutAfterZoom(): void {
    if (!this.tableBuilt || !this.table) return;
    const rm = this.rowManager();
    rm?.adjustTableSize?.();
    if (this.wrapMode) rm?.normalizeHeight?.(true);
  }

  setWrapMode(on: boolean): void {
    if (this.wrapMode === on) return;
    this.wrapMode = on;
    if (!on) this.hideCellTooltip();
    if (!this.table || !this.tableBuilt) return;
    const holder = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
    const scrollTop = holder?.scrollTop ?? 0;
    const scrollLeft = holder?.scrollLeft ?? 0;
    this.applyDisplayModeClasses();
    this.patchTableOptions();
    this.rebuildColumns();
    requestAnimationFrame(() => {
      const h = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
      if (h) {
        h.scrollTop = scrollTop;
        h.scrollLeft = scrollLeft;
      }
      if (this.wrapMode) {
        this.normalizeRowHeights();
        requestAnimationFrame(() => this.normalizeRowHeights());
      } else {
        for (const row of this.table!.getRows()) row.normalizeHeight?.();
        this.table?.redraw(true);
      }
    });
  }

  /** Tabulator 6 无 setOptions，直接改 options 对象 */
  private patchTableOptions(): void {
    if (!this.table) return;
    const opts = (this.table as unknown as { options: Record<string, unknown> }).options;
    if (this.wrapMode) delete opts.rowHeight;
    else opts.rowHeight = WRAP_ROW_MIN_HEIGHT;
  }

  isWrapMode(): boolean {
    return this.wrapMode;
  }

  private applyDisplayModeClasses(): void {
    // Tabulator 根节点就是 this.container（grid-inner），不能用 querySelector 查子节点
    this.container.classList.toggle("grid-wrap-mode", this.wrapMode);
    this.container.classList.toggle("grid-compact-mode", !this.wrapMode);
  }

  /** 全显示：使用 Tabulator 列级 variableHeight + normalizeHeight 统一行高 */
  private normalizeRowHeights(): void {
    if (!this.wrapMode || !this.table) return;
    this.rowManager()?.normalizeHeight(true);
  }

  private rowManager(): TabulatorRowManager | null {
    if (!this.table) return null;
    return (this.table as unknown as { rowManager?: TabulatorRowManager }).rowManager ?? null;
  }

  setColumnFilters(filters: { column: string; values: string[] }[], changedField?: string): void {
    this.columnFilters = filters;
    if (!this.tableBuilt) return;
    if (changedField) this.paintFilterIndicator(changedField);
    else this.paintAllFilterIndicators();
  }

  configure(
    schema: string,
    tableName: string,
    columns: ColumnMeta[],
    copyableCols: string[],
    layout?: TableLayout,
    initialRows?: Record<string, unknown>[],
    wrapMode?: boolean,
    pkColumns?: string[]
  ): void {
    if (wrapMode !== undefined) this.wrapMode = wrapMode;
    this.schema = schema;
    this.currentTable = tableName;
    this.pkColumns = pkColumns || [];
    const visibleCols = columns.filter((c) => !isInternalField(c.name));
    this.metaByName = Object.fromEntries(visibleCols.map((c) => [c.name, c]));
    this.copyable = new Set(copyableCols);
    this.fields = visibleCols.map((c) => c.name);
    this.layout = layout || loadLayout(schema, tableName);
    this.reconcileFixedThrough();
    this.markStore = loadMarks(schema, tableName);
    this.sort = { column: null, direction: "asc" };
    this.lastSortKey = "";
    this.headerSelStart = null;
    this.headerSelEnd = null;
    this.buildTable(initialRows);
  }

  setData(rows: Record<string, unknown>[]): void {
    if (!this.table) return;
    if (!this.tableBuilt) {
      this.pendingRows = rows;
      return;
    }
    void this.applyData(rows);
  }

  private applyData(rows: Record<string, unknown>[]): void {
    if (!this.table) return;
    const holder = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
    const scrollTop = holder?.scrollTop ?? 0;
    const scrollLeft = holder?.scrollLeft ?? 0;
    this.suppressSortEvent = true;
    const table = this.table as unknown as {
      blockRedraw: () => void;
      restoreRedraw: () => void;
      replaceData: (rows: Record<string, unknown>[]) => Promise<void> | void;
    };
    table.blockRedraw();
    const p = table.replaceData(rows);
    const after = () => {
      table.restoreRedraw();
      this.suppressSortEvent = false;
      const h = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
      if (h) {
        h.scrollTop = scrollTop;
        h.scrollLeft = scrollLeft;
      }
      if (this.wrapMode) {
        requestAnimationFrame(() => this.normalizeRowHeights());
      }
      this.syncMarksFromRows(rows);
    };
    if (p && typeof (p as Promise<void>).then === "function") {
      void (p as Promise<void>).then(after).catch(() => {
        table.restoreRedraw();
        this.suppressSortEvent = false;
      });
    } else {
      after();
    }
  }

  openFilterPopup(
    api: import("../api/client").ApiClient,
    field: string,
    anchor: HTMLElement,
    onApply: (values: string[] | null) => void,
    onSort?: (direction: "asc" | "desc") => void,
    onClear?: () => void
  ): void {
    const meta = this.metaByName[field];
    const label = meta ? colLabel(meta) : field;
    const selected = getColumnFilter(this.columnFilters, field) || [];
    void this.popup.open({
      anchor,
      table: this.currentTable,
      column: field,
      columnLabel: label,
      api,
      selected,
      onApply,
      onSort,
      onClear,
    });
  }

  getLayout(): TableLayout {
    return { ...this.layout };
  }

  hiddenHintText(): string {
    if (!this.layout.hidden.length) return "";
    const labels: string[] = [];
    const hiddenSet = new Set(this.layout.hidden);
    for (const name of this.fields) {
      if (!hiddenSet.has(name)) continue;
      const meta = this.metaByName[name];
      labels.push(meta ? colLabel(meta) : name);
    }
    for (const name of this.layout.hidden) {
      if (this.fields.includes(name)) continue;
      labels.push(name);
    }
    if (!labels.length) return `【${this.layout.hidden.length} 列已被隐藏】`;
    return `【${labels.join("、")}列已被隐藏】`;
  }

  setFixedThrough(field: string): void {
    this.layout.fixedThrough = field;
    this.persistLayout();
    this.rebuildColumns();
  }

  clearFixedThrough(): void {
    this.layout.fixedThrough = "";
    this.persistLayout();
    this.rebuildColumns();
  }

  showAllHidden(): void {
    if (!this.layout.hidden.length) return;
    this.layout.hidden = [];
    this.persistLayout();
    this.rebuildColumns();
    this.callbacks.onLayoutChange(this.layout);
  }

  hideHeaderColumns(clickedField: string): void {
    const visible = this.visibleFields();
    const clicked = visible.indexOf(clickedField);
    if (clicked < 0) return;
    let lo = clicked;
    let hi = clicked;
    if (this.headerSelStart !== null && this.headerSelEnd !== null) {
      lo = Math.min(this.headerSelStart, this.headerSelEnd);
      hi = Math.max(this.headerSelStart, this.headerSelEnd);
    }
    const set = new Set(this.layout.hidden);
    for (let i = lo; i <= hi; i++) {
      if (i >= 0 && i < visible.length) set.add(visible[i]);
    }
    this.layout.hidden = [...set];
    this.reconcileFixedThrough();
    this.persistLayout();
    this.rebuildColumns();
    this.callbacks.onLayoutChange(this.layout);
    requestAnimationFrame(() => this.callbacks.onLayoutChange(this.layout));
  }

  toggleColumnHidden(field: string, hidden: boolean): void {
    const set = new Set(this.layout.hidden);
    if (hidden) set.add(field);
    else set.delete(field);
    this.layout.hidden = [...set];
    if (hidden) this.reconcileFixedThrough();
    this.persistLayout();
    this.rebuildColumns();
    if (hidden) this.callbacks.onLayoutChange(this.layout);
  }

  /** 固定锚点列被隐藏时，前移到最后一个仍可见的前序列，而非直接取消固定 */
  private reconcileFixedThrough(): void {
    const ft = this.layout.fixedThrough;
    if (!ft || !this.layout.hidden.includes(ft)) return;

    const oldIdx = this.fields.indexOf(ft);
    if (oldIdx < 0) {
      this.layout.fixedThrough = "";
      return;
    }

    let newFt = "";
    for (let i = oldIdx; i >= 0; i--) {
      const f = this.fields[i];
      if (!this.layout.hidden.includes(f)) {
        newFt = f;
        break;
      }
    }
    this.layout.fixedThrough = newFt;
  }

  updateCopyable(copyableCols: string[]): void {
    this.copyable = new Set(copyableCols);
    this.rebuildColumns();
  }

  private persistLayout(): void {
    if (this.table) {
      for (const col of this.table.getColumns()) {
        const f = col.getField();
        if (f) this.layout.columnWidths[f] = col.getWidth();
      }
    }
    if (this.schema && this.currentTable) {
      saveLayout(this.schema, this.currentTable, this.layout);
    }
    this.callbacks.onLayoutChange(this.layout);
  }

  private buildTable(initialRows?: Record<string, unknown>[]): void {
    this.table?.destroy();
    this.tableBuilt = false;
    this.pendingRows = null;
    this.sortFromUser = false;
    this.applyDisplayModeClasses();
    const cols = this.makeColumnDefs();
    const pk = this.fields.find((f) => this.metaByName[f]?.column_key === "PRI") || this.fields[0];
    const options: Record<string, unknown> = {
      columns: cols,
      layout: "fitDataFill",
      height: "100%",
      selectable: false,
      placeholder: "暂无数据",
      columnHeaderVertAlign: "middle",
      resizableColumns: true,
      movableColumns: false,
      headerSort: true,
      headerSortClickElement: "icon",
      sortMode: "remote",
      renderVertical: "basic",
      scrollToRowPosition: "nearest",
      scrollToColumnPosition: "nearest",
      rowHeader: {
        formatter: this.formatRowHeader.bind(this),
        title: "",
        headerSort: false,
        hozAlign: "center",
        width: 42,
        minWidth: 42,
        maxWidth: 42,
        resizable: false,
        frozen: true,
        cssClass: "grid-row-header",
      },
    };
    if (!this.wrapMode) options.rowHeight = WRAP_ROW_MIN_HEIGHT;
    if (pk) options.index = pk;
    if (initialRows) {
      options.data = initialRows;
    }
    this.table = new Tabulator(this.container, options);

    this.table.on("columnResized", () => {
      this.persistLayout();
      if (this.wrapMode) requestAnimationFrame(() => this.normalizeRowHeights());
    });
    this.table.on("renderComplete", () => {
      if (this.wrapMode) requestAnimationFrame(() => this.normalizeRowHeights());
    });
    this.table.on("headerClick", () => {
      this.sortFromUser = true;
    });
    this.table.on("dataSorting", (...args: unknown[]) => {
      if (this.suppressSortEvent || !this.sortFromUser) return;
      this.sortFromUser = false;
      const sorters = (args[0] as { field: string; dir: string }[]) || [];
      let next: GridSort = { column: null, direction: "asc" };
      if (sorters.length) {
        next = {
          column: sorters[0].field,
          direction: (sorters[0].dir as "asc" | "desc") || "asc",
        };
      }
      const key = `${next.column || ""}:${next.direction}`;
      if (key === this.lastSortKey) return;
      this.lastSortKey = key;
      this.sort = next;
      this.callbacks.onSortChange(this.sort);
    });
    this.table.on("tableBuilt", () => {
      this.tableBuilt = true;
      if (this.pendingRows !== null) {
        const rows = this.pendingRows;
        this.pendingRows = null;
        void this.applyData(rows);
      } else if (this.wrapMode) {
        requestAnimationFrame(() => {
          this.normalizeRowHeights();
          requestAnimationFrame(() => this.normalizeRowHeights());
        });
      }
      requestAnimationFrame(() => {
        this.applyZoomViewport();
        this.syncTableLayoutAfterZoom();
      });
    });
  }

  private rebuildColumns(): void {
    if (!this.table) return;
    for (const col of this.table.getColumns()) {
      const f = col.getField();
      if (f) this.layout.columnWidths[f] = col.getWidth();
    }
    const holder = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
    const scrollTop = holder?.scrollTop ?? 0;
    const scrollLeft = holder?.scrollLeft ?? 0;
    this.table.setColumns(this.makeColumnDefs());
    requestAnimationFrame(() => {
      const h = this.container.querySelector(".tabulator-tableholder") as HTMLElement | null;
      if (h) {
        h.scrollTop = scrollTop;
        h.scrollLeft = scrollLeft;
      }
      if (this.wrapMode) {
        this.normalizeRowHeights();
        requestAnimationFrame(() => this.normalizeRowHeights());
      }
      this.paintHeaderSelection();
    });
  }

  /** 仅切换表头筛选图标状态，避免 updateDefinition 整表重绘 */
  private paintFilterIndicator(field: string): void {
    const col = this.table?.getColumn(field);
    if (!col) return;
    const btn = (col as unknown as { getElement: () => HTMLElement })
      .getElement()
      ?.querySelector('[data-action="col-filter"]');
    if (!btn) return;
    btn.classList.toggle("active", Boolean(getColumnFilter(this.columnFilters, field)?.length));
  }

  private paintAllFilterIndicators(): void {
    if (!this.table) return;
    for (const col of this.table.getColumns()) {
      const field = col.getField();
      if (field) this.paintFilterIndicator(field);
    }
  }

  private visibleFields(): string[] {
    return this.fields.filter((f) => !this.layout.hidden.includes(f));
  }

  private updateHeaderSelection(field: string, extend: boolean): void {
    const visible = this.visibleFields();
    const idx = visible.indexOf(field);
    if (idx < 0) return;
    if (extend && this.headerSelStart !== null) this.headerSelEnd = idx;
    else {
      this.headerSelStart = idx;
      this.headerSelEnd = idx;
    }
    this.paintHeaderSelection();
  }

  private paintHeaderSelection(): void {
    const visible = this.visibleFields();
    let lo = this.headerSelStart ?? 0;
    let hi = this.headerSelEnd ?? lo;
    if (this.headerSelStart === null) {
      this.container.querySelectorAll(".tabulator-col.header-selected").forEach((el) => {
        el.classList.remove("header-selected");
      });
      return;
    }
    lo = Math.min(lo, hi);
    hi = Math.max(lo, hi);
    this.container.querySelectorAll(".tabulator-col[tabulator-field]").forEach((el) => {
      const f = el.getAttribute("tabulator-field");
      if (!f) return;
      const i = visible.indexOf(f);
      el.classList.toggle("header-selected", i >= lo && i <= hi);
    });
  }

  private scheduleMarkSave(): void {
    if (this.markSaveTimer) clearTimeout(this.markSaveTimer);
    this.markSaveTimer = setTimeout(() => {
      if (this.schema && this.currentTable) saveMarks(this.schema, this.currentTable, this.markStore);
    }, 300);
  }

  private syncMarksFromRows(rows: Record<string, unknown>[]): void {
    const keys = new Set(
      rows.map((r) => rowKeyFromData(r, this.pkColumns, this.fields)).filter(Boolean)
    );
    if (pruneStaleMarks(this.markStore, keys)) this.scheduleMarkSave();
  }

  private applyCellMarkStyle(el: HTMLElement, color: string | null | undefined): void {
    if (color) {
      el.style.setProperty("background-color", color, "important");
      el.dataset.markColor = color;
    } else {
      el.style.removeProperty("background-color");
      delete el.dataset.markColor;
    }
  }

  private formatCell(
    cell: { getValue: () => unknown; getRow: () => { getData: () => Record<string, unknown> }; getField: () => string; getElement: () => HTMLElement },
    _params: unknown,
    onRendered: (cb: () => void) => void
  ): string {
    const field = cell.getField();
    const data = cell.getRow().getData();
    const v = cell.getValue();
    const text = v == null || v === "" ? "" : String(v);
    const rowKey = rowKeyFromData(data, this.pkColumns, this.fields);
    const cls = [
      this.wrapMode ? "cell-text" : "cell-compact-text",
      !this.copyable.has(field) ? "no-copy-cell" : "",
    ]
      .filter(Boolean)
      .join(" ");
    onRendered(() => {
      const el = cell.getElement();
      const mark = markColorForCell(rowKey, field, this.markStore);
      this.applyCellMarkStyle(el, mark);
      if (this.wrapMode) el.style.whiteSpace = "pre-wrap";
    });
    return `<span class="${cls}">${escapeHtml(text || (this.wrapMode ? " " : ""))}</span>`;
  }

  private formatRowHeader(
    cell: {
      getRow: () => {
        getData: () => Record<string, unknown>;
        watchPosition: (cb: (pos: number) => void) => void;
      };
      getElement: () => HTMLElement;
    },
    _params: unknown,
    onRendered: (cb: () => void) => void
  ): HTMLElement {
    const content = document.createElement("span");
    content.className = "row-num-label";
    const row = cell.getRow();
    row.watchPosition((position) => {
      content.textContent = String(position);
    });
    onRendered(() => {
      const el = cell.getElement();
      const rowKey = rowKeyFromData(row.getData(), this.pkColumns, this.fields);
      const rowMark = rowKey ? this.markStore.rowMarks[rowKey] : undefined;
      this.applyCellMarkStyle(el, rowMark);
    });
    return content;
  }

  private frozenIndex(): number {
    const ft = this.layout.fixedThrough;
    if (!ft) return -1;
    const visible = this.fields.filter((f) => !this.layout.hidden.includes(f));
    return visible.indexOf(ft);
  }

  private makeColumnDefs(): Record<string, unknown>[] {
    const fi = this.frozenIndex();
    let visible = this.fields.filter((f) => !this.layout.hidden.includes(f));
    if (!visible.length && this.fields.length) {
      this.layout.hidden = [];
      visible = [...this.fields];
    }
    return visible.map((field, idx) => {
      const meta = this.metaByName[field];
      const title = meta ? colLabel(meta) : field;
      const hasFilter = Boolean(getColumnFilter(this.columnFilters, field)?.length);
      const w = this.layout.columnWidths[field];
      const def: Record<string, unknown> = {
        title,
        field,
        frozen: fi >= 0 && idx <= fi,
        width: w && w > 40 ? w : undefined,
        minWidth: 60,
        headerSort: true,
        titleFormatter: () => `${title}${filterButtonHtml(hasFilter)}`,
      };
      if (this.wrapMode) {
        def.variableHeight = true;
        def.formatter = this.formatCell.bind(this);
      } else {
        def.formatter = this.formatCell.bind(this);
      }
      return def;
    });
  }

  private bindCellTooltip(): void {
    this.container.addEventListener("mouseover", (ev) => {
      if (this.wrapMode) {
        this.hideCellTooltip();
        return;
      }
      const cell = (ev.target as HTMLElement).closest(".tabulator-cell") as HTMLElement | null;
      if (!cell || !this.container.contains(cell)) return;
      if (cell === this.tooltipCell) return;
      this.tooltipCell = cell;
      const text = this.readCellText(cell);
      if (!text.trim()) {
        this.hideCellTooltip();
        return;
      }
      this.showCellTooltip(text, ev as MouseEvent);
    });
    this.container.addEventListener("mouseout", (ev) => {
      if (this.wrapMode) return;
      const to = ev.relatedTarget as Node | null;
      const cell = (ev.target as HTMLElement).closest(".tabulator-cell") as HTMLElement | null;
      if (!cell) return;
      if (to && cell.contains(to)) return;
      this.hideCellTooltip();
      this.tooltipCell = null;
    });
    this.container.addEventListener("scroll", () => this.hideCellTooltip(), true);
    this.host.addEventListener("mouseleave", () => {
      this.hideCellTooltip();
      this.tooltipCell = null;
    });
  }

  private bindColumnAutoFit(): void {
    this.container.addEventListener(
      "dblclick",
      (ev) => {
        const handle = (ev.target as HTMLElement).closest(".tabulator-col-resize-handle");
        if (!handle) return;
        const colEl = handle.closest(".tabulator-col");
        const field = colEl?.getAttribute("tabulator-field");
        if (!field) return;
        ev.preventDefault();
        ev.stopImmediatePropagation();
        this.autoFitColumn(field);
      },
      true
    );
  }

  private ensureTooltip(): HTMLElement {
    if (!this.tooltipEl) {
      this.tooltipEl = document.createElement("div");
      this.tooltipEl.className = "cell-tooltip";
      this.tooltipEl.setAttribute("role", "tooltip");
      document.body.appendChild(this.tooltipEl);
    }
    return this.tooltipEl;
  }

  private showCellTooltip(text: string, ev: MouseEvent): void {
    const tip = this.ensureTooltip();
    tip.textContent = text;
    tip.style.display = "block";
    tip.style.visibility = "hidden";
    tip.style.left = "0";
    tip.style.top = "0";
    const pad = 12;
    let x = ev.clientX + pad;
    let y = ev.clientY + pad;
    const rect = tip.getBoundingClientRect();
    if (x + rect.width > window.innerWidth - 8) x = ev.clientX - rect.width - pad;
    if (y + rect.height > window.innerHeight - 8) y = ev.clientY - rect.height - pad;
    tip.style.left = `${Math.max(8, x)}px`;
    tip.style.top = `${Math.max(8, y)}px`;
    tip.style.visibility = "visible";
  }

  private hideCellTooltip(): void {
    if (this.tooltipEl) this.tooltipEl.style.display = "none";
  }

  private readCellText(cell: HTMLElement): string {
    const span = cell.querySelector(".cell-compact-text");
    if (span?.textContent) return span.textContent;
    return cell.textContent?.trim() || "";
  }

  private autoFitColumn(field: string): void {
    if (!this.table) return;
    const col = this.table.getColumn(field);
    if (!col) return;
    const meta = this.metaByName[field];
    const headerText = meta ? colLabel(meta) : field;
    const font = cellFontStyle(this.container);
    let maxW =
      measureTextWidth(headerText, font) + COL_AUTO_PAD + FILTER_BTN_WIDTH;
    for (const row of this.table.getRows()) {
      const data = row.getData();
      const raw = data[field];
      const text = raw == null || raw === "" ? "" : String(raw);
      if (!text) continue;
      for (const line of text.split(/\r?\n/)) {
        const t = line.trim();
        if (t) {
          maxW = Math.max(maxW, measureTextWidth(t, font) + COL_AUTO_PAD);
        }
      }
    }
    maxW = Math.max(COL_MIN_WIDTH, Math.min(Math.ceil(maxW), AUTO_COLUMN_MAX_WIDTH));
    col.setWidth(maxW);
    this.layout.columnWidths[field] = maxW;
    this.persistLayout();
    if (this.wrapMode) {
      requestAnimationFrame(() => this.normalizeRowHeights());
    }
  }

  private onCopy(ev: ClipboardEvent): void {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) return;
    const anchor = sel.anchorNode;
    if (!anchor || !this.host.contains(anchor)) return;

    const cells = this.collectSelectedCells(sel);
    if (!cells.length) return;

    const nonCopy = cells.filter((f) => !this.copyable.has(f));
    if (nonCopy.length) {
      ev.preventDefault();
      return;
    }
  }

  private collectSelectedCells(sel: Selection): string[] {
    const fields = new Set<string>();
    for (let i = 0; i < sel.rangeCount; i++) {
      const range = sel.getRangeAt(i);
      const walker = document.createTreeWalker(
        range.commonAncestorContainer,
        NodeFilter.SHOW_ELEMENT
      );
      let node = walker.currentNode as Element | null;
      while (node) {
        if (node instanceof Element && node.classList.contains("tabulator-cell")) {
          const field = node.getAttribute("tabulator-field");
          if (field) fields.add(field);
        }
        node = walker.nextNode() as Element | null;
      }
      const startCell = (
        range.startContainer instanceof Element
          ? range.startContainer
          : range.startContainer.parentElement
      )?.closest?.(".tabulator-cell");
      const endCell = (
        range.endContainer instanceof Element
          ? range.endContainer
          : range.endContainer.parentElement
      )?.closest?.(".tabulator-cell");
      for (const cell of [startCell, endCell]) {
        const field = cell?.getAttribute("tabulator-field");
        if (field) fields.add(field);
      }
    }
    return [...fields];
  }
}

import { ApiClient, ApiError, type ColumnFilterSpec, type ColumnMeta } from "../api/client";
import { DataGrid, type GridSort } from "./dataGrid";
import { setColumnFilter, type ColumnFilterState } from "./filterPopup";
import { tableTreeLabel } from "./loginView";
import { WhitelistView } from "./whitelistView";
import {
  colLabel,
  loadLayout,
  parseColumnSearch,
  resolveColumnSearch,
  type TableLayout,
} from "../utils/storage";
import { escapeAttr, escapeHtml } from "../utils/html";

const PAGE_SIZES = [50, 100, 200, 500, 1000];
const ZOOM_MIN = 50;
const ZOOM_MAX = 200;
const ZOOM_STEP = 10;

export class MainApp {
  private root: HTMLElement;
  private api: ApiClient;
  private grid: DataGrid | null = null;
  private whitelistView: WhitelistView | null = null;
  private tables: { name: string; comment?: string }[] = [];
  private currentTable = "";
  private columnMeta: ColumnMeta[] = [];
  private searchable: string[] = [];
  private copyable: string[] = [];
  private isAdmin = false;
  private page = 1;
  private pageSize = 100;
  private total = 0;
  private columnFilters: ColumnFilterState[] = [];
  private sort: GridSort = { column: null, direction: "asc" };
  private wrapMode = false;
  private zoom = 100;
  private batchEnabled = false;
  private batchValues: string[] = [];
  private navCollapsed = false;
  private searchCollapsed = false;
  private fullscreen = false;
  private switchingTenant = false;
  private loadSeq = 0;

  private el!: {
    shell: HTMLElement;
    navList: HTMLUListElement;
    globalSearch: HTMLInputElement;
    columnSearch: HTMLInputElement;
    batchSelect: HTMLSelectElement;
    pageInfo: HTMLElement;
    pageSize: HTMLSelectElement;
    title: HTMLElement;
    user: HTMLElement;
    mainBody: HTMLElement;
    searchPanel: HTMLElement;
    gridHost: HTMLElement;
    queryPanel: HTMLElement;
    btnQuery: HTMLButtonElement;
    btnWrap: HTMLButtonElement;
    zoomLabel: HTMLElement;
    hospitalWrap: HTMLElement;
    hospitalSelect: HTMLSelectElement;
    colHiddenNotice: HTMLElement;
    navHeadTitle: HTMLElement;
  };

  constructor(root: HTMLElement, api: ApiClient) {
    this.root = root;
    this.api = api;
  }

  async mount(): Promise<void> {
    const session = this.api.sessionState;
    if (!session) throw new Error("未登录");

    this.root.innerHTML = `
      <div class="app-shell" id="app-shell">
        <header class="top-bar" id="top-bar">
          <span class="title" id="app-title">医智互通数据查询</span>
          <span class="user" id="app-user"></span>
          <button type="button" class="btn" id="btn-profile" title="个人中心">个人</button>
          <button type="button" class="btn" id="btn-whitelist">列白名单</button>
          <button type="button" class="btn" id="btn-refresh" title="刷新表列表">刷新</button>
          <button type="button" class="btn" id="btn-logout">退出</button>
        </header>
        <div class="main-body" id="main-body">
          <aside class="nav-panel" id="nav-panel">
            <div class="nav-head">
              <span id="nav-head-title">数据表</span>
              <button type="button" class="btn btn-icon" id="btn-nav-toggle" title="折叠导航">«</button>
            </div>
            <ul class="nav-tree" id="nav-tree"></ul>
          </aside>
          <section class="work-panel" id="query-panel">
            <div class="hospital-row" id="hospital-row">
              <label for="hospital-select">医院</label>
              <select id="hospital-select" class="hospital-select"></select>
              <p class="col-hidden-notice" id="col-hidden-notice" role="status"></p>
            </div>
            <div class="search-panel" id="search-panel">
              <div class="search-head">
                <span>查询条件</span>
                <button type="button" class="btn btn-icon" id="btn-search-toggle" title="折叠查询">▲</button>
              </div>
              <div class="search-body">
                <div class="search-grid">
                  <div>
                    <label for="global-search">全局搜索（白名单列模糊）</label>
                    <input id="global-search" type="search" placeholder="关键词…" />
                  </div>
                  <div>
                    <label for="column-search">列条件（姓名=张三;电话=138…）</label>
                    <input id="column-search" type="search" placeholder="列名=值;列名=值" />
                  </div>
                  <div class="search-actions">
                    <button type="button" class="btn btn-primary" id="btn-query">查询</button>
                    <button type="button" class="btn" id="btn-clear">清空</button>
                  </div>
                  <div id="batch-wrap" class="hidden">
                    <label for="batch-select">运行批次</label>
                    <select id="batch-select"></select>
                  </div>
                </div>
              </div>
            </div>
            <div class="toolbar" id="table-toolbar">
              <button type="button" class="btn" id="btn-wrap" title="切换为全部换行显示">全显示</button>
              <button type="button" class="btn" id="btn-fullscreen" title="全屏表格 Esc 退出">全屏</button>
              <span class="sep"></span>
              <button type="button" class="btn btn-icon" id="btn-zoom-out">−</button>
              <span class="zoom-label" id="zoom-label">100%</span>
              <button type="button" class="btn btn-icon" id="btn-zoom-in">+</button>
              <button type="button" class="btn btn-icon" id="btn-zoom-reset" title="重置缩放">⟲</button>
              <span class="sep"></span>
              <button type="button" class="btn" id="btn-prev">上一页</button>
              <button type="button" class="btn" id="btn-next">下一页</button>
              <select id="page-size" class="btn" style="padding:2px 6px">
                ${PAGE_SIZES.map((n) => `<option value="${n}"${n === 100 ? " selected" : ""}>${n} 条/页</option>`).join("")}
              </select>
            </div>
            <div class="grid-wrap" id="grid-host"></div>
            <footer class="status-bar" id="status-bar">
              <span class="page-info" id="page-info">请选择左侧数据表</span>
            </footer>
          </section>
        </div>
      </div>`;

    this.el = {
      shell: this.root.querySelector("#app-shell")!,
      navList: this.root.querySelector("#nav-tree")!,
      globalSearch: this.root.querySelector("#global-search")!,
      columnSearch: this.root.querySelector("#column-search")!,
      batchSelect: this.root.querySelector("#batch-select")!,
      pageInfo: this.root.querySelector("#page-info")!,
      pageSize: this.root.querySelector("#page-size")!,
      title: this.root.querySelector("#app-title")!,
      user: this.root.querySelector("#app-user")!,
      mainBody: this.root.querySelector("#main-body")!,
      searchPanel: this.root.querySelector("#search-panel")!,
      gridHost: this.root.querySelector("#grid-host")!,
      queryPanel: this.root.querySelector("#query-panel")!,
      btnQuery: this.root.querySelector("#btn-query")!,
      btnWrap: this.root.querySelector("#btn-wrap")!,
      zoomLabel: this.root.querySelector("#zoom-label")!,
      hospitalWrap: this.root.querySelector("#hospital-row")!,
      hospitalSelect: this.root.querySelector("#hospital-select")!,
      colHiddenNotice: this.root.querySelector("#col-hidden-notice")!,
      navHeadTitle: this.root.querySelector("#nav-head-title")!,
    };

    const demoTag = this.api.isDemo ? " · 演示" : "";
    this.el.title.textContent = `医智互通数据查询${demoTag}`;
    this.el.user.textContent = `${session.username}（${session.hospitalShort}）`;

    this.whitelistView = new WhitelistView(this.el.mainBody, {
      onBack: () => this.exitWhitelistMode(),
      onReload: () => void this.reloadWhitelistEditor(),
      onSave: async (searchable, copyable) => {
        if (!this.currentTable) return;
        await this.api.setSearchable(this.currentTable, searchable);
        await this.api.setCopyable(this.currentTable, copyable);
        this.searchable = searchable;
        this.copyable = copyable;
        this.grid?.updateCopyable(copyable);
        if (this.whitelistView?.isVisible()) {
          this.whitelistView.show(
            this.currentTable,
            this.columnMeta,
            this.searchable,
            this.copyable,
            this.isAdmin
          );
        }
      },
    });

    this.grid = new DataGrid(this.el.gridHost, {
      onSortChange: (s) => {
        this.sort = s;
        this.page = 1;
        void this.loadPage();
      },
      onLayoutChange: (layout) => this.renderHiddenHint(layout),
      onFilterClick: (field, anchor) => this.openColumnFilter(field, anchor),
      onZoomWheel: (delta) => this.changeZoom(delta),
    });

    this.setupHospitalSelector();
    this.updateWhitelistButton();
    this.wireEvents();
    await this.loadTables();
  }

  private setupHospitalSelector(): void {
    const session = this.api.sessionState!;
    const tenants =
      this.api.tenants.length > 0
        ? this.api.tenants.filter((t) => t.tenant_id > 0)
        : [
            {
              tenant_id: session.tenantId,
              hospital_name: session.hospitalName,
              hospital_short_name: session.hospitalShort,
              schema_name: session.schemaName,
            },
          ];

    this.el.hospitalSelect.innerHTML = tenants
      .map((t) => {
        const label = `${t.hospital_short_name} — ${t.hospital_name}`.replace(/^ — /, "");
        return `<option value="${t.tenant_id}"${t.tenant_id === session.tenantId ? " selected" : ""}>${escapeHtml(label)}</option>`;
      })
      .join("");

    this.fitHospitalSelectWidth();

    if (session.isBureau && tenants.length > 1) {
      this.el.hospitalSelect.disabled = false;
      this.el.hospitalSelect.addEventListener("change", () => {
        this.updateHospitalSelectTitle();
        void this.onHospitalChanged();
      });
    } else {
      this.el.hospitalSelect.disabled = true;
      this.updateHospitalSelectTitle();
    }
  }

  /** 按最长院区名称撑开下拉框，避免真实数据被截断（对齐桌面 tune_combo_full_text） */
  private fitHospitalSelectWidth(): void {
    const select = this.el.hospitalSelect;
    if (!select.options.length) return;

    let longest = "";
    for (let i = 0; i < select.options.length; i++) {
      const text = select.options[i].text;
      if (text.length > longest.length) longest = text;
    }

    const style = getComputedStyle(select);
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    let textPx = longest.length * 13;
    if (ctx) {
      ctx.font = style.font;
      textPx = Math.max(
        ...Array.from(select.options, (o) => ctx.measureText(o.text).width)
      );
    }

    const pad = 44;
    const minPx = 240;
    const maxPx = Math.min(720, Math.floor(window.innerWidth * 0.72));
    const width = Math.min(maxPx, Math.max(minPx, Math.ceil(textPx) + pad));
    select.style.width = `${width}px`;
    select.style.maxWidth = `${maxPx}px`;
    this.updateHospitalSelectTitle();
  }

  private updateHospitalSelectTitle(): void {
    const opt = this.el.hospitalSelect.selectedOptions[0];
    this.el.hospitalSelect.title = opt?.text || "";
  }

  private async onHospitalChanged(): Promise<void> {
    if (this.switchingTenant) return;
    const tid = Number(this.el.hospitalSelect.value);
    if (!tid) return;
    this.switchingTenant = true;
    try {
      await this.api.switchTenant(tid);
      const session = this.api.sessionState!;
      this.el.user.textContent = `${session.username}（${session.hospitalShort}）`;
      this.el.navHeadTitle.textContent = `${session.hospitalShort} — 数据表`;
      this.currentTable = "";
      await this.loadTables();
    } catch (e) {
      this.el.pageInfo.textContent = e instanceof ApiError ? e.message : "切换院区失败";
    } finally {
      this.switchingTenant = false;
    }
  }

  private updateWhitelistButton(): void {
    const btn = this.root.querySelector("#btn-whitelist") as HTMLButtonElement;
    btn.textContent = this.api.isAdmin ? "设置白名单" : "查看白名单";
  }

  private wireEvents(): void {
    this.root.querySelector("#btn-logout")!.addEventListener("click", () => {
      void this.api.logout().finally(() => location.reload());
    });
    this.root.querySelector("#btn-profile")!.addEventListener("click", () => void this.showProfile());
    this.root.querySelector("#btn-whitelist")!.addEventListener("click", () => this.enterWhitelistMode());
    this.root.querySelector("#btn-refresh")!.addEventListener("click", () => void this.loadTables());
    this.root.querySelector("#btn-nav-toggle")!.addEventListener("click", () => {
      this.navCollapsed = !this.navCollapsed;
      this.el.mainBody.classList.toggle("nav-collapsed", this.navCollapsed);
    });
    this.root.querySelector("#btn-search-toggle")!.addEventListener("click", () => {
      this.searchCollapsed = !this.searchCollapsed;
      this.el.searchPanel.classList.toggle("collapsed", this.searchCollapsed);
    });
    this.el.btnQuery.addEventListener("click", () => {
      this.page = 1;
      void this.loadPage();
    });
    this.root.querySelector("#btn-clear")!.addEventListener("click", () => this.clearSearch());
    for (const input of [this.el.globalSearch, this.el.columnSearch]) {
      input.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          this.page = 1;
          void this.loadPage();
        }
      });
    }
    this.el.batchSelect.addEventListener("change", () => {
      this.page = 1;
      void this.loadPage();
    });
    this.el.btnWrap.addEventListener("click", () => {
      this.wrapMode = !this.wrapMode;
      this.updateWrapButton();
      this.grid?.setWrapMode(this.wrapMode);
    });
    this.root.querySelector("#btn-zoom-in")!.addEventListener("click", () => this.changeZoom(ZOOM_STEP));
    this.root.querySelector("#btn-zoom-out")!.addEventListener("click", () => this.changeZoom(-ZOOM_STEP));
    this.root.querySelector("#btn-zoom-reset")!.addEventListener("click", () => this.setZoom(100));
    this.root.querySelector("#btn-prev")!.addEventListener("click", () => {
      if (this.page > 1) {
        this.page--;
        void this.loadPage();
      }
    });
    this.root.querySelector("#btn-next")!.addEventListener("click", () => {
      const max = Math.max(1, Math.ceil(this.total / this.pageSize));
      if (this.page < max) {
        this.page++;
        void this.loadPage();
      }
    });
    this.el.pageSize.addEventListener("change", () => {
      this.pageSize = Number(this.el.pageSize.value) || 100;
      this.page = 1;
      void this.loadPage();
    });
    this.root.querySelector("#btn-fullscreen")!.addEventListener("click", () => this.toggleFullscreen());
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && this.fullscreen) this.toggleFullscreen(false);
    });
  }

  private openColumnFilter(field: string, anchor: HTMLElement): void {
    this.grid?.openFilterPopup(
      this.api,
      field,
      anchor,
      (values) => {
        this.columnFilters = setColumnFilter(this.columnFilters, field, values);
        this.grid?.setColumnFilters(this.columnFilters, field);
        this.page = 1;
        requestAnimationFrame(() => void this.loadPage());
      },
      (dir) => {
        this.sort = { column: field, direction: dir };
        this.page = 1;
        requestAnimationFrame(() => void this.loadPage());
      },
      () => {
        this.columnFilters = setColumnFilter(this.columnFilters, field, null);
        this.grid?.setColumnFilters(this.columnFilters, field);
        this.page = 1;
        requestAnimationFrame(() => void this.loadPage());
      }
    );
  }

  private clearSearch(): void {
    this.el.globalSearch.value = "";
    this.el.columnSearch.value = "";
    this.columnFilters = [];
    this.grid?.setColumnFilters([]);
    if (this.batchEnabled && this.batchValues.length) {
      this.el.batchSelect.value = this.batchValues[0] || "";
    } else {
      this.el.batchSelect.value = "";
    }
    this.page = 1;
    void this.loadPage();
  }

  private toggleFullscreen(force?: boolean): void {
    this.fullscreen = force !== undefined ? force : !this.fullscreen;
    this.el.shell.classList.toggle("table-fullscreen", this.fullscreen);
    const btn = this.root.querySelector("#btn-fullscreen") as HTMLButtonElement;
    btn.textContent = this.fullscreen ? "退出全屏" : "全屏";
    this.grid?.setZoom(this.zoom);
  }

  private enterWhitelistMode(): void {
    if (!this.currentTable) {
      this.el.pageInfo.textContent = "请先在左侧选择一张表";
      return;
    }
    this.el.queryPanel.classList.add("hidden");
    this.whitelistView?.show(
      this.currentTable,
      this.columnMeta,
      this.searchable,
      this.copyable,
      this.isAdmin
    );
  }

  private async reloadWhitelistEditor(): Promise<void> {
    if (!this.currentTable || !this.whitelistView?.isVisible()) return;
    try {
      const pol = await this.api.policies(this.currentTable);
      this.searchable = pol.searchable_columns;
      this.copyable = pol.copyable_columns;
      this.isAdmin = pol.is_admin;
      this.whitelistView.show(
        this.currentTable,
        this.columnMeta,
        this.searchable,
        this.copyable,
        this.isAdmin
      );
    } catch (e) {
      alert(e instanceof ApiError ? e.message : "重新载入失败");
    }
  }

  private exitWhitelistMode(): void {
    this.whitelistView?.hide();
    this.el.queryPanel.classList.remove("hidden");
    this.renderHiddenHint(this.grid?.getLayout());
    if (this.currentTable) {
      void this.api.policies(this.currentTable).then((pol) => {
        this.searchable = pol.searchable_columns;
        this.copyable = pol.copyable_columns;
        this.isAdmin = pol.is_admin;
        this.grid?.updateCopyable(this.copyable);
        this.updateWhitelistButton();
      });
    }
  }

  private async showProfile(): Promise<void> {
    try {
      const me = await this.api.me();
      const backdrop = document.createElement("div");
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `
        <div class="modal">
          <div class="modal-head">个人中心</div>
          <div class="modal-body profile-body">
            <p><strong>用户名</strong> ${escapeHtml(me.username)}</p>
            <p><strong>角色</strong> ${escapeHtml(me.role)}</p>
            <p><strong>院区</strong> ${escapeHtml(me.hospital_name)}</p>
            <p><strong>库名</strong> ${escapeHtml(me.schema_name)}</p>
          </div>
          <div class="modal-foot">
            <button type="button" class="btn btn-primary" data-act="ok">确定</button>
          </div>
        </div>`;
      document.body.appendChild(backdrop);
      const close = () => backdrop.remove();
      backdrop.querySelector('[data-act="ok"]')!.addEventListener("click", close);
      backdrop.addEventListener("click", (ev) => {
        if (ev.target === backdrop) close();
      });
    } catch (e) {
      alert(e instanceof ApiError ? e.message : "无法加载个人信息");
    }
  }

  private updateWrapButton(): void {
    if (this.wrapMode) {
      this.el.btnWrap.textContent = "折叠";
      this.el.btnWrap.title = "切换为单行省略显示";
    } else {
      this.el.btnWrap.textContent = "全显示";
      this.el.btnWrap.title = "切换为全部换行显示";
    }
  }

  private changeZoom(delta: number): void {
    this.setZoom(this.zoom + delta);
  }

  private setZoom(v: number): void {
    this.zoom = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, v));
    this.el.zoomLabel.textContent = `${this.zoom}%`;
    this.grid?.setZoom(this.zoom);
  }

  private async loadTables(): Promise<void> {
    try {
      this.tables = await this.api.tables();
      this.tables.sort((a, b) =>
        tableTreeLabel(a.name, a.comment).localeCompare(tableTreeLabel(b.name, b.comment), "zh-CN")
      );
      const session = this.api.sessionState!;
      this.el.navHeadTitle.textContent = `${session.hospitalShort} — 数据表`;
      this.renderNav();
      if (this.tables.length) {
        const keep = this.tables.some((t) => t.name === this.currentTable);
        await this.selectTable(keep ? this.currentTable : this.tables[0].name);
      }
    } catch (e) {
      this.el.pageInfo.textContent = e instanceof ApiError ? e.message : "加载表列表失败";
    }
  }

  private renderNav(): void {
    this.el.navList.innerHTML = this.tables
      .map((t) => {
        const label = tableTreeLabel(t.name, t.comment);
        const active = t.name === this.currentTable ? " active" : "";
        return `<li class="${active}" data-table="${escapeAttr(t.name)}" title="${escapeAttr(t.name)}">${escapeHtml(label)}</li>`;
      })
      .join("");
    this.el.navList.querySelectorAll("li").forEach((li) => {
      li.addEventListener("click", () => {
        const name = li.getAttribute("data-table");
        if (name) void this.selectTable(name);
      });
    });
  }

  private async selectTable(name: string): Promise<void> {
    if (this.whitelistView?.isVisible()) this.exitWhitelistMode();
    const selectSeq = ++this.loadSeq;
    this.currentTable = name;
    this.page = 1;
    this.columnFilters = [];
    this.sort = { column: null, direction: "asc" };
    this.el.globalSearch.value = "";
    this.el.columnSearch.value = "";
    this.renderNav();

    const session = this.api.sessionState!;
    try {
      const queryBody = {
        page: this.page,
        page_size: this.pageSize,
        global_search: null as string | null,
        column_search: null as Record<string, string> | null,
        column_filters: null as ColumnFilterSpec[] | null,
        batch_filter: null as string | null,
        sort_column: this.sort.column,
        sort_direction: this.sort.direction,
      };

      const [colRes, policies, batch, res] = await Promise.all([
        this.api.columns(name),
        this.api.policies(name),
        this.api.batchOptions(name),
        this.api.query(name, queryBody),
      ]);
      if (selectSeq !== this.loadSeq) return;

      this.columnMeta = colRes.columns;
      this.searchable = policies.searchable_columns;
      this.copyable = policies.copyable_columns;
      this.isAdmin = policies.is_admin;
      this.batchEnabled = batch.enabled;
      this.batchValues = batch.values || [];
      this.updateWhitelistButton();

      this.total = res.total;
      const rows = (res.rows || []).map((r) => normalizeRow(r));

      const layout = loadLayout(session.schemaName, name);
      this.grid?.configure(
        session.schemaName,
        name,
        colRes.columns,
        this.copyable,
        layout,
        rows,
        this.wrapMode,
        colRes.pk_columns
      );
      this.grid?.setColumnFilters([]);
      this.setZoom(100);
      this.updateWrapButton();
      this.renderHiddenHint(this.grid?.getLayout());

      const batchWrap = this.root.querySelector("#batch-wrap")!;
      if (this.batchEnabled && this.batchValues.length) {
        batchWrap.classList.remove("hidden");
        this.el.batchSelect.innerHTML =
          `<option value="">全部</option>` +
          this.batchValues.map((v) => `<option value="${escapeAttr(v)}">${escapeHtml(v)}</option>`).join("");
        this.el.batchSelect.value = this.batchValues[0] || "";
      } else {
        batchWrap.classList.add("hidden");
        this.el.batchSelect.innerHTML = "";
      }

      this.updatePageInfo();
    } catch (e) {
      this.el.pageInfo.textContent = e instanceof ApiError ? e.message : "加载表元数据失败";
    }
  }

  private async loadPage(): Promise<void> {
    if (!this.currentTable) return;
    const seq = ++this.loadSeq;
    const g = this.el.globalSearch.value.trim() || null;
    const rawCol = parseColumnSearch(this.el.columnSearch.value);
    const col = resolveColumnSearch(rawCol, this.columnMeta);
    const batchRaw = this.el.batchSelect.value;
    const batch = batchRaw || null;

    const filters: ColumnFilterSpec[] = this.columnFilters.map((f) => ({
      column: f.column,
      values: f.values,
    }));

    this.el.pageInfo.textContent = "查询中…";
    try {
      const res = await this.api.query(this.currentTable, {
        page: this.page,
        page_size: this.pageSize,
        global_search: g,
        column_search: col,
        column_filters: filters.length ? filters : null,
        batch_filter: batch,
        sort_column: this.sort.column,
        sort_direction: this.sort.direction,
      });
      if (seq !== this.loadSeq) return;
      this.total = res.total;
      const rows = (res.rows || []).map((r) => normalizeRow(r));
      this.grid?.setData(rows);
      this.updatePageInfo();
    } catch (e) {
      this.el.pageInfo.textContent = e instanceof ApiError ? e.message : "查询失败";
    }
  }

  private updatePageInfo(): void {
    const label = tableTreeLabel(
      this.currentTable,
      this.tables.find((t) => t.name === this.currentTable)?.comment
    );
    const maxPage = Math.max(1, Math.ceil(this.total / this.pageSize));
    let info = `第 ${this.page} / ${maxPage} 页，共 ${this.total} 条 · ${label}`;
    if (this.searchable.length) info += ` · 可搜列 ${this.searchable.length}`;
    this.el.pageInfo.textContent = info;
    this.el.pageInfo.title = info;
  }

  /** 隐藏列提示（医院行右侧，对齐桌面端 _lbl_hidden） */
  private renderHiddenHint(layout?: TableLayout): void {
    let el = this.el.colHiddenNotice;
    if (!el?.isConnected) {
      el = this.el.hospitalWrap.querySelector("#col-hidden-notice") as HTMLElement;
      if (el) this.el.colHiddenNotice = el;
    }
    if (!el) return;

    const lay = layout ?? this.grid?.getLayout();
    if (!lay?.hidden?.length) {
      el.textContent = "";
      return;
    }

    const labels: string[] = [];
    for (const name of lay.hidden) {
      const meta = this.columnMeta.find((c) => c.name === name);
      labels.push(meta ? colLabel(meta) : name);
    }
    el.textContent = labels.length
      ? `【${labels.join("、")}列已被隐藏】`
      : `【${lay.hidden.length} 列已被隐藏】`;
  }
}

function normalizeRow(row: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(row)) {
    if (v == null) out[k] = "";
    else if (typeof v === "object" && v !== null && "toISOString" in (v as object)) {
      out[k] = (v as { toISOString: () => string }).toISOString();
    } else out[k] = v;
  }
  return out;
}

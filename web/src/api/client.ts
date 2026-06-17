export class ApiError extends Error {
  status: number | null;
  constructor(message: string, status: number | null = null) {
    super(message);
    this.status = status;
  }
}

export type TenantInfo = {
  tenant_id: number;
  tenant_code?: string;
  hospital_name: string;
  hospital_short_name: string;
  schema_name: string;
};

export type BootstrapResponse = {
  ok: boolean;
  client_ip?: string;
  bind_type?: string;
  bind_label?: string;
  tenant?: TenantInfo | null;
  tenants?: TenantInfo[] | null;
  message?: string | null;
};

export type LoginResponse = {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  tenant_id: number;
  schema_name: string;
  hospital_name: string;
  hospital_short_name: string;
  username: string;
  role: string;
  is_bureau?: boolean;
};

export type ColumnMeta = {
  name: string;
  comment?: string;
  data_type?: string;
  nullable?: string;
  column_key?: string;
};

export type ColumnFilterSpec = {
  column: string;
  mode?: string;
  values?: string[];
  value?: string;
};

export type QueryBody = {
  page: number;
  page_size: number;
  global_search?: string | null;
  column_search?: Record<string, string> | null;
  column_filters?: ColumnFilterSpec[] | null;
  batch_filter?: string | null;
  sort_column?: string | null;
  sort_direction?: string | null;
};

export type MeResponse = {
  tenant_id: number;
  schema_name: string;
  hospital_name: string;
  hospital_short_name: string;
  username: string;
  role: string;
  is_bureau?: boolean;
};

export type SessionState = {
  token: string;
  username: string;
  role: string;
  hospitalName: string;
  hospitalShort: string;
  schemaName: string;
  tenantId: number;
  isBureau: boolean;
};

function isDemoMode(): boolean {
  const q = new URLSearchParams(location.search);
  if (q.get("demo") === "1") return true;
  return localStorage.getItem("LOOK_DEMO") === "1";
}

export function setDemoMode(on: boolean): void {
  if (on) localStorage.setItem("LOOK_DEMO", "1");
  else localStorage.removeItem("LOOK_DEMO");
}

export function getDemoMode(): boolean {
  return isDemoMode();
}

export class ApiClient {
  private token: string | null = null;
  private session: SessionState | null = null;
  private bootstrapTenants: TenantInfo[] = [];
  readonly isDemo: boolean;

  constructor(readonly baseUrl = "") {
    this.isDemo = isDemoMode();
  }

  get sessionState(): SessionState | null {
    return this.session;
  }

  get tenants(): TenantInfo[] {
    return this.bootstrapTenants;
  }

  get isAdmin(): boolean {
    return this.session?.role === "admin";
  }

  private url(path: string): string {
    const base = this.baseUrl || "";
    return `${base}${path}`;
  }

  private headers(): HeadersInit {
    const h: Record<string, string> = { Accept: "application/json" };
    if (this.token) h.Authorization = `Bearer ${this.token}`;
    return h;
  }

  async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    if (this.isDemo) {
      const { demoRequest } = await import("./demo");
      return demoRequest<T>(method, path, body, this.token);
    }
    const init: RequestInit = { method, headers: this.headers() };
    if (body !== undefined) {
      (init.headers as Record<string, string>)["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    let res: Response;
    try {
      res = await fetch(this.url(path), init);
    } catch (e) {
      throw new ApiError(
        `无法连接 API（${this.url(path)}）。请确认后端已启动。${e instanceof Error ? " " + e.message : ""}`
      );
    }
    if (res.status === 204 || res.headers.get("content-length") === "0") {
      return undefined as T;
    }
    const text = await res.text();
    let data: unknown = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { detail: text };
      }
    }
    if (!res.ok) {
      const detail =
        typeof data === "object" && data && "detail" in data
          ? String((data as { detail: unknown }).detail)
          : text || res.statusText;
      throw new ApiError(detail, res.status);
    }
    return data as T;
  }

  async bootstrap(): Promise<BootstrapResponse> {
    const data = await this.request<BootstrapResponse>("GET", "/api/v1/auth/bootstrap");
    if (data.tenants?.length) this.bootstrapTenants = data.tenants;
    else if (data.tenant) this.bootstrapTenants = [data.tenant];
    else this.bootstrapTenants = [];
    return data;
  }

  async me(): Promise<MeResponse> {
    return this.request("GET", "/api/v1/auth/me");
  }

  async login(username: string, password: string): Promise<LoginResponse> {
    const data = await this.request<LoginResponse>("POST", "/api/v1/auth/login", {
      username: username.trim(),
      password,
    });
    this.token = data.access_token;
    this.session = {
      token: data.access_token,
      username: data.username,
      role: data.role,
      hospitalName: data.hospital_name,
      hospitalShort: data.hospital_short_name,
      schemaName: data.schema_name,
      tenantId: data.tenant_id,
      isBureau: Boolean(data.is_bureau) || data.role === "bureau",
    };
    return data;
  }

  async switchTenant(tenantId: number): Promise<void> {
    const data = await this.request<{
      tenant_id: number;
      schema_name: string;
      hospital_name: string;
      hospital_short_name: string;
    }>("POST", "/api/v1/auth/switch-tenant", { tenant_id: tenantId });
    if (this.session) {
      this.session.tenantId = data.tenant_id;
      this.session.schemaName = data.schema_name;
      this.session.hospitalName = data.hospital_name;
      this.session.hospitalShort = data.hospital_short_name;
    }
  }

  async logout(): Promise<void> {
    if (this.token) {
      try {
        await this.request("POST", "/api/v1/auth/logout");
      } catch {
        /* ignore */
      }
    }
    this.token = null;
    this.session = null;
  }

  async tables(): Promise<{ name: string; comment?: string }[]> {
    const data = await this.request<{ tables: { name: string; comment?: string }[] }>(
      "GET",
      "/api/v1/meta/tables"
    );
    return data.tables;
  }

  async columns(table: string): Promise<{ columns: ColumnMeta[]; pk_columns: string[] }> {
    const data = await this.request<{ columns: ColumnMeta[]; pk_columns?: string[] }>(
      "GET",
      `/api/v1/meta/tables/${encodeURIComponent(table)}/columns`
    );
    return { columns: data.columns, pk_columns: data.pk_columns || [] };
  }

  async policies(table: string): Promise<{
    searchable_columns: string[];
    copyable_columns: string[];
    is_admin: boolean;
  }> {
    return this.request("GET", `/api/v1/meta/tables/${encodeURIComponent(table)}/policies`);
  }

  async batchOptions(table: string): Promise<{
    enabled: boolean;
    column: string;
    values: string[];
  }> {
    return this.request("GET", `/api/v1/data/tables/${encodeURIComponent(table)}/batch_options`);
  }

  async columnValues(
    table: string,
    column: string,
    q?: string
  ): Promise<{ items: { value: string; count: number }[]; total: number }> {
    const params = new URLSearchParams({ column, limit: "300" });
    if (q) params.set("q", q);
    const data = await this.request<{
      items: { value: string; count: number }[];
      total: number;
    }>("GET", `/api/v1/data/tables/${encodeURIComponent(table)}/column_values?${params}`);
    return data;
  }

  async query(
    table: string,
    body: QueryBody
  ): Promise<{ rows: Record<string, unknown>[]; total: number; page: number; page_size: number }> {
    return this.request("POST", `/api/v1/data/tables/${encodeURIComponent(table)}/query`, body);
  }

  async setSearchable(table: string, columns: string[]): Promise<void> {
    await this.request(
      "PUT",
      `/api/v1/admin/tables/${encodeURIComponent(table)}/policies/searchable`,
      { columns }
    );
  }

  async setCopyable(table: string, columns: string[]): Promise<void> {
    await this.request(
      "PUT",
      `/api/v1/admin/tables/${encodeURIComponent(table)}/policies/copyable`,
      { columns }
    );
  }

  async validateMarkKeys(table: string, rowKeys: string[]): Promise<string[]> {
    const data = await this.request<{ valid_keys: string[] }>(
      "POST",
      `/api/v1/data/tables/${encodeURIComponent(table)}/mark_keys/validate`,
      { row_keys: rowKeys }
    );
    return data.valid_keys;
  }
}

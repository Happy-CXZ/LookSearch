export type TableLayout = {
  columnWidths: Record<string, number>;
  hidden: string[];
  fixedThrough: string;
};

const PREFIX = "look_web_layout_";

export function layoutKey(schema: string, table: string): string {
  return `${PREFIX}${schema}::${table}`;
}

export function loadLayout(schema: string, table: string): TableLayout {
  try {
    const raw = localStorage.getItem(layoutKey(schema, table));
    if (!raw) return { columnWidths: {}, hidden: [], fixedThrough: "" };
    const data = JSON.parse(raw) as TableLayout;
    return {
      columnWidths: data.columnWidths || {},
      hidden: data.hidden || [],
      fixedThrough: data.fixedThrough || "",
    };
  } catch {
    return { columnWidths: {}, hidden: [], fixedThrough: "" };
  }
}

export function saveLayout(schema: string, table: string, layout: TableLayout): void {
  localStorage.setItem(layoutKey(schema, table), JSON.stringify(layout));
}

export function colLabel(col: { name: string; comment?: string }): string {
  const c = (col.comment || "").trim();
  return c || col.name;
}

export function parseColumnSearch(text: string): Record<string, string> | null {
  const t = text.trim();
  if (!t) return null;
  const out: Record<string, string> = {};
  for (const part of t.split(";")) {
    const p = part.trim();
    const eq = p.indexOf("=");
    if (eq <= 0) continue;
    const k = p.slice(0, eq).trim();
    const v = p.slice(eq + 1).trim();
    if (k && v) out[k] = v;
  }
  return Object.keys(out).length ? out : null;
}

export function resolveColumnSearch(
  columnQ: Record<string, string> | null,
  columns: { name: string; comment?: string }[]
): Record<string, string> | null {
  if (!columnQ) return null;
  const byComment: Record<string, string> = {};
  const names = new Set<string>();
  for (const c of columns) {
    names.add(c.name);
    const com = (c.comment || "").trim();
    if (com) byComment[com] = c.name;
  }
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(columnQ)) {
    if (names.has(k)) out[k] = v;
    else if (byComment[k]) out[byComment[k]] = v;
    else out[k] = v;
  }
  return Object.keys(out).length ? out : null;
}

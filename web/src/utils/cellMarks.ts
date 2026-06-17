/** 单元格/行颜色标记（localStorage 持久化，对齐桌面 cell_marks.py） */
export const ROW_KEY_FIELD = "__row_key__";

export const MARK_COLORS: { label: string; hex: string }[] = [
  { label: "明绿", hex: "#9eccab" },
  { label: "月灰", hex: "#b7ae8f" },
  { label: "螺甸紫", hex: "#74759b" },
  { label: "玫瑰红", hex: "#d2357d" },
  { label: "佛手黄", hex: "#fed71a" },
];

const VALID = new Set(MARK_COLORS.map((c) => c.hex.toLowerCase()));
const CELL_SEP = "\x1e";

export type MarkStore = { rowMarks: Record<string, string>; cellMarks: Record<string, string> };

export function isInternalField(name: string): boolean {
  return name === ROW_KEY_FIELD || name.startsWith("__");
}

function marksKey(schema: string, table: string): string {
  return `table_marks/${schema}/${table}`;
}

export function loadMarks(schema: string, table: string): MarkStore {
  try {
    const raw = localStorage.getItem(marksKey(schema, table));
    if (!raw) return { rowMarks: {}, cellMarks: {} };
    const data = JSON.parse(raw) as { row_marks?: Record<string, string>; cell_marks?: Record<string, string> };
    const rowMarks: Record<string, string> = {};
    const cellMarks: Record<string, string> = {};
    for (const [k, v] of Object.entries(data.row_marks || {})) {
      if (typeof v === "string" && VALID.has(v.toLowerCase())) rowMarks[k] = v;
    }
    for (const [k, v] of Object.entries(data.cell_marks || {})) {
      if (typeof v === "string" && VALID.has(v.toLowerCase())) cellMarks[k] = v;
    }
    return { rowMarks, cellMarks };
  } catch {
    return { rowMarks: {}, cellMarks: {} };
  }
}

export function saveMarks(schema: string, table: string, store: MarkStore): void {
  localStorage.setItem(
    marksKey(schema, table),
    JSON.stringify({ row_marks: store.rowMarks, cell_marks: store.cellMarks })
  );
}

export function cellPersistKey(rowKey: string, field: string): string {
  return `${rowKey}${CELL_SEP}${field}`;
}

export function rowKeyFromData(
  row: Record<string, unknown>,
  pkColumns: string[],
  allColumns: string[]
): string {
  const internal = row[ROW_KEY_FIELD];
  if (internal != null && String(internal).trim()) return String(internal).trim();
  const keys = pkColumns.length ? pkColumns : allColumns;
  const parts = keys.map((c) => (row[c] == null ? "" : String(row[c]).trim()));
  if (!parts.length || parts.some((p) => !p)) return "";
  return parts.join("\x1f");
}

export function markColorForCell(
  rowKey: string,
  field: string,
  store: MarkStore
): string | null {
  if (!rowKey) return null;
  const ck = cellPersistKey(rowKey, field);
  if (store.cellMarks[ck]) return store.cellMarks[ck];
  if (store.rowMarks[rowKey]) return store.rowMarks[rowKey];
  return null;
}

export function applyCellMark(store: MarkStore, rowKey: string, field: string, color: string): void {
  if (!rowKey) return;
  store.cellMarks[cellPersistKey(rowKey, field)] = color;
}

export function applyRowMark(store: MarkStore, rowKey: string, color: string): void {
  if (!rowKey) return;
  store.rowMarks[rowKey] = color;
  const prefix = `${rowKey}${CELL_SEP}`;
  for (const k of Object.keys(store.cellMarks)) {
    if (k.startsWith(prefix)) delete store.cellMarks[k];
  }
}

export function clearCellMark(store: MarkStore, rowKey: string, field: string): void {
  if (!rowKey) return;
  delete store.cellMarks[cellPersistKey(rowKey, field)];
}

export function clearRowMark(store: MarkStore, rowKey: string): void {
  if (!rowKey) return;
  delete store.rowMarks[rowKey];
  const prefix = `${rowKey}${CELL_SEP}`;
  for (const k of Object.keys(store.cellMarks)) {
    if (k.startsWith(prefix)) delete store.cellMarks[k];
  }
}

export function pruneStaleMarks(store: MarkStore, validRowKeys: Set<string>): boolean {
  let changed = false;
  for (const k of Object.keys(store.rowMarks)) {
    if (!validRowKeys.has(k)) {
      delete store.rowMarks[k];
      changed = true;
    }
  }
  for (const k of Object.keys(store.cellMarks)) {
    const rowKey = k.split(CELL_SEP)[0];
    if (!validRowKeys.has(rowKey)) {
      delete store.cellMarks[k];
      changed = true;
    }
  }
  return changed;
}

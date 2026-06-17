/// <reference types="vite/client" />

declare module "tabulator-tables" {
  export class TabulatorFull {
    constructor(el: HTMLElement | string, options?: Record<string, unknown>);
    getData(): Record<string, unknown>[];
    setData(data: unknown[]): void | Promise<void>;
    replaceData(data: unknown[]): void | Promise<void>;
    setColumns(columns: unknown[]): void;
    getColumns(): { getField(): string; getWidth(): number; updateDefinition(def: unknown): void }[];
    getRows(): {
      getData(): Record<string, unknown>;
      getElement(): HTMLElement;
      reformat(): void;
      normalizeHeight?: () => void;
    }[];
    destroy(): void;
    on(event: string, callback: (...args: unknown[]) => void): void;
    off(event: string, callback: (...args: unknown[]) => void): void;
    redraw(force?: boolean): void;
    getColumn(field: string): { getWidth(): number; setWidth(w: number): void; updateDefinition(def: unknown): void } | false;
    clearSort(): void;
    getSorters(): { field: string; dir: string }[];
  }
  export { TabulatorFull as Tabulator };
}

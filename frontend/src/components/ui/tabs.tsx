import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface TabItem<T extends string = string> {
  id: T;
  label: string;
  icon?: ReactNode;
  count?: number;
}

export function Tabs<T extends string>({ items, value, onChange, className }: {
  items: TabItem<T>[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div role="tablist" className={cn("flex items-center gap-1 border-b border-border", className)}>
      {items.map((item) => (
        <button key={item.id} role="tab" aria-selected={value === item.id} onClick={() => onChange(item.id)} className={cn("relative inline-flex h-11 items-center gap-2 px-3 text-xs font-medium transition-colors", value === item.id ? "text-foreground" : "text-muted-foreground hover:text-foreground")}>
          {item.icon}{item.label}{item.count !== undefined && <span className="mono rounded bg-secondary px-1.5 py-0.5 text-[10px]">{item.count}</span>}
          {value === item.id && <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-sky-400" />}
        </button>
      ))}
    </div>
  );
}

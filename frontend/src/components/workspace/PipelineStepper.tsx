import { Check, Circle, CircleAlert, LoaderCircle } from "lucide-react";
import type { PipelineStep } from "@/types/invoice";

const IconByStatus = {
  complete: Check,
  active: LoaderCircle,
  waiting: Circle,
  failed: CircleAlert,
};

export function PipelineStepper({ steps }: { steps: PipelineStep[] }) {
  return (
    <div className="flex min-h-[66px] shrink-0 items-center overflow-x-auto border-b border-border bg-card/35 px-3 sm:px-5">
      <div className="flex min-w-[590px] flex-1 items-center">
        {steps.map((step, index) => {
          const Icon = IconByStatus[step.status];
          const tone = step.status === "complete" ? "text-emerald-400 border-emerald-500/30 bg-emerald-500/10" : step.status === "active" ? "text-sky-300 border-sky-400/40 bg-sky-400/10 active-pulse" : step.status === "failed" ? "text-rose-400 border-rose-500/30 bg-rose-500/10" : "text-muted-foreground border-border bg-background";
          return <div key={step.id} className="flex min-w-0 flex-1 items-center">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className={`flex size-7 shrink-0 items-center justify-center rounded-full border ${tone}`}><Icon className={`size-3.5 ${step.status === "active" ? "animate-spin" : ""}`} /></span>
              <div className="min-w-0"><div className="flex items-center gap-1.5"><p className={`truncate text-[10px] font-medium ${step.status === "waiting" ? "text-muted-foreground" : "text-foreground"}`}>{index + 1}. {step.label}</p>{step.durationMs !== undefined && <span className="mono hidden text-[8px] text-muted-foreground 2xl:inline">{step.durationMs}ms</span>}</div><p className="mt-0.5 truncate text-[9px] text-muted-foreground">{step.detail}</p></div>
            </div>
            {index < steps.length - 1 && <span className={`mx-3 h-px min-w-4 flex-1 ${step.status === "complete" ? "bg-emerald-500/35" : "bg-border"}`} />}
          </div>;
        })}
      </div>
    </div>
  );
}

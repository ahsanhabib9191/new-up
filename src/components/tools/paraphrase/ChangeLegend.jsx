"use client";

import { cn } from "@/lib/utils";

export default function ChangeLegend({ className, show = true }) {
  if (!show) return null;

  return (
    <div className={cn("change-legend", className)}>
      <div className="change-legend-item">
        <span className="change-legend-dot low" />
        <span>Minimal changes</span>
      </div>
      <div className="change-legend-item">
        <span className="change-legend-dot medium" />
        <span>Moderate changes</span>
      </div>
      <div className="change-legend-item">
        <span className="change-legend-dot high" />
        <span>Significant changes</span>
      </div>
    </div>
  );
}

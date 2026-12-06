"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

interface SliderProps {
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (value: number) => void;
  className?: string;
  id?: string;
}

export function Slider({
  value,
  min,
  max,
  step = 1,
  onChange,
  className,
  id,
}: SliderProps) {
  const pct = max > min ? ((value - min) / (max - min)) * 100 : 0;

  return (
    <input
      id={id}
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      style={{
        background: `linear-gradient(to right, rgb(99 102 241) 0%, rgb(139 92 246) ${pct}%, rgba(255,255,255,0.1) ${pct}%, rgba(255,255,255,0.1) 100%)`,
      }}
      className={cn(
        "h-1.5 w-full appearance-none rounded-full cursor-pointer accent-indigo-500",
        className
      )}
    />
  );
}

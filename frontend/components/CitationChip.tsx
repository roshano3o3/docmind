"use client";

import { citationKey } from "@/lib/citations";

interface CitationChipProps {
  source: string;
  page: number;
  highlightedKey: string | null;
  onHover: (key: string | null) => void;
}

export default function CitationChip({ source, page, highlightedKey, onHover }: CitationChipProps) {
  const key = citationKey(source, page);
  const isHighlighted = highlightedKey === key;

  return (
    <span
      onMouseEnter={() => onHover(key)}
      onMouseLeave={() => onHover(null)}
      className={`font-data text-[11px] inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded border cursor-default transition-colors duration-150 ${
        isHighlighted
          ? "border-accent bg-accent/15 text-accent"
          : "border-border-bright text-accent/80 hover:border-accent"
      }`}
    >
      {source} p{page}
    </span>
  );
}

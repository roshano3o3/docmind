"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { getEval } from "@/lib/api";

export default function Nav() {
  const pathname = usePathname();
  const [faithfulness, setFaithfulness] = useState<number | null>(null);

  useEffect(() => {
    getEval()
      .then((data) => {
        if (data.available && data.full?.summary.faithfulness != null) {
          setFaithfulness(data.full.summary.faithfulness);
        }
      })
      .catch(() => {});
  }, []);

  const links = [
    { href: "/", label: "console" },
    {
      href: "/eval",
      label: faithfulness != null ? `eval · ${faithfulness.toFixed(3)} faithfulness` : "eval",
    },
    { href: "/about", label: "how this works" },
  ];

  return (
    <header className="flex items-center justify-between border-b border-border px-5 py-2.5 shrink-0">
      <div className="flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-accent animate-pulse-glow" aria-hidden="true" />
        <span className="font-data text-xs tracking-wide text-text-dim">docmind</span>
      </div>
      <nav className="flex items-center gap-1">
        {links.map((link) => {
          const active = pathname === link.href;
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`font-data text-xs px-3 py-1.5 rounded transition-colors duration-150 ${
                active
                  ? "bg-panel-raised text-accent border border-border-bright"
                  : "text-text-dim hover:text-text border border-transparent"
              }`}
            >
              {link.label}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}

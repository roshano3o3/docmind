"use client";

import { motion, useReducedMotion } from "motion/react";
import { useMemo, useState } from "react";
import type { NodeEvent, NodeName } from "@/lib/types";
import { EASE_MECHANICAL } from "@/lib/motion";
import { computeLayout, TITLE_FONT_SIZE, SUBLABEL_FONT_SIZE } from "@/lib/pipeline-layout";

const LAYOUT = computeLayout();
const { nodes: NODES, edges: EDGES, labelChips: LABEL_CHIPS, viewBox: VIEW_BOX } = LAYOUT;
const LABEL_CHIP_BY_EDGE = new Map(LABEL_CHIPS.map((c) => [c.edgeKey, c]));

const NODE_SEQUENCE: Record<NodeName, number> = {
  retrieve: 0,
  grade_documents: 2,
  rewrite_query: 2.6,
  generate: 4,
  check_hallucination: 6,
};

const IDLE_EDGE_COLOR = "#6b6b75";
const IDLE_LABEL_COLOR = "#a1a1aa";

interface PipelineGraphProps {
  events: NodeEvent[];
  isRunning: boolean;
}

export default function PipelineGraph({ events, isRunning }: PipelineGraphProps) {
  const reduceMotion = useReducedMotion();
  const [hoveredNode, setHoveredNode] = useState<NodeName | null>(null);
  const transition = reduceMotion ? { duration: 0 } : { duration: 0.3, ease: EASE_MECHANICAL };
  const slowTransition = reduceMotion ? { duration: 0 } : { duration: 0.55, ease: EASE_MECHANICAL };

  const idle = events.length === 0;

  const { visitCounts, lastEventByNode, activeNode, transitionKeys, latestTransitionKey } = useMemo(() => {
    const visitCounts = new Map<NodeName, number>();
    const lastEventByNode = new Map<NodeName, NodeEvent>();
    for (const e of events) {
      visitCounts.set(e.node, (visitCounts.get(e.node) ?? 0) + 1);
      lastEventByNode.set(e.node, e);
    }
    const transitionKeys = new Map<string, number>();
    for (let i = 1; i < events.length; i++) {
      const key = `${events[i - 1].node}->${events[i].node}`;
      transitionKeys.set(key, (transitionKeys.get(key) ?? 0) + 1);
    }
    const latestTransitionKey =
      events.length > 1 ? `${events[events.length - 2].node}->${events[events.length - 1].node}` : null;
    return {
      visitCounts,
      lastEventByNode,
      activeNode: events.length > 0 ? events[events.length - 1].node : null,
      transitionKeys,
      latestTransitionKey,
    };
  }, [events]);

  const hoveredSpec = hoveredNode ? NODES.find((n) => n.id === hoveredNode) : null;
  const [minX, minY, vbW, vbH] = VIEW_BOX.split(" ").map(Number);

  function ambientNodeAnimation(seq: number, isLoopBranch: boolean) {
    if (reduceMotion || !idle) return undefined;
    const cycle = isLoopBranch ? 4.6 : 3.4;
    return {
      opacity: [0.4, 1, 0.4],
      transition: {
        duration: 1.3,
        repeat: Infinity,
        repeatDelay: cycle - 1.3,
        delay: seq * 0.25,
        ease: "easeInOut" as const,
      },
    };
  }

  function ambientEdgeAnimation(seq: number, isLoopBranch: boolean) {
    if (reduceMotion || !idle) return undefined;
    const cycle = isLoopBranch ? 4.6 : 3.4;
    return {
      opacity: [0.15, 1, 0.15],
      transition: {
        duration: 1.1,
        repeat: Infinity,
        repeatDelay: cycle - 1.1,
        delay: seq * 0.25,
        ease: "easeInOut" as const,
      },
    };
  }

  return (
    <div className="relative rounded-2xl border border-border bg-panel/40 px-6 py-5 flex items-center justify-center">
      <svg
        viewBox={VIEW_BOX}
        className="w-full h-auto"
        style={{ maxHeight: "min(48vh, 400px)" }}
        role="img"
        aria-label="Corrective RAG pipeline graph"
      >
        <defs>
          <marker id="arrowhead" markerWidth="10" markerHeight="10" refX="7" refY="3.5" orient="auto">
            <path d="M0,0 L7,3.5 L0,7 Z" fill={IDLE_EDGE_COLOR} />
          </marker>
          <marker id="arrowhead-accent" markerWidth="10" markerHeight="10" refX="7" refY="3.5" orient="auto">
            <path d="M0,0 L7,3.5 L0,7 Z" fill="var(--color-accent)" />
          </marker>
          <filter id="node-glow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {EDGES.map((edge) => {
          const count = transitionKeys.get(edge.key) ?? 0;
          const traversed = count > 0;
          const isLatest = edge.key === latestTransitionKey;
          const isLoopBranch = edge.key.includes("rewrite_query");
          const ambient = ambientEdgeAnimation(edge.sequence, isLoopBranch);

          return (
            <g key={edge.key}>
              <motion.path
                key={`${edge.key}-${count}`}
                d={edge.d}
                fill="none"
                stroke={traversed ? "var(--color-accent)" : IDLE_EDGE_COLOR}
                strokeWidth={traversed ? 3 : 2}
                strokeDasharray={edge.dashed ? "6 4" : undefined}
                markerEnd={traversed ? "url(#arrowhead-accent)" : "url(#arrowhead)"}
                initial={{ pathLength: 0, opacity: idle ? 0.3 : 0.35 }}
                animate={
                  idle
                    ? ambient
                    : {
                        pathLength: 1,
                        opacity: traversed ? (isLatest ? 1 : 0.75) : 0.55,
                      }
                }
                transition={idle ? undefined : slowTransition}
              />
              {edge.label &&
                (() => {
                  const chip = LABEL_CHIP_BY_EDGE.get(edge.key)!;
                  return (
                    <g>
                      <rect
                        x={chip.x}
                        y={chip.y}
                        width={chip.width}
                        height={chip.height}
                        rx={4}
                        fill="var(--color-panel-raised)"
                        stroke="var(--color-border-bright)"
                        strokeWidth={1}
                      />
                      <text
                        x={edge.labelXY![0]}
                        y={edge.labelXY![1] + 3.5}
                        className="font-data"
                        fontSize="9.5"
                        fill={traversed ? "var(--color-accent)" : IDLE_LABEL_COLOR}
                        textAnchor="middle"
                      >
                        {edge.label}
                      </text>
                    </g>
                  );
                })()}
            </g>
          );
        })}

        {NODES.map((node) => {
          const visited = visitCounts.has(node.id);
          const isActive = node.id === activeNode && isRunning;
          const lastEvent = lastEventByNode.get(node.id);
          const visits = visitCounts.get(node.id) ?? 0;
          const isLoopBranch = node.id === "rewrite_query";
          const isHovered = hoveredNode === node.id;

          let ringColor = "var(--color-border-bright)";
          let statusLabel: string | null = null;
          if (node.id === "grade_documents" && lastEvent?.grade_relevant !== undefined) {
            ringColor = lastEvent.grade_relevant ? "var(--color-accent)" : "var(--color-fail)";
            statusLabel = lastEvent.grade_relevant ? "relevant" : "not relevant";
          } else if (node.id === "check_hallucination" && lastEvent?.hallucination_ok !== undefined) {
            ringColor = lastEvent.hallucination_ok ? "var(--color-accent)" : "var(--color-fail)";
            statusLabel = lastEvent.hallucination_ok ? "grounded" : "ungrounded";
          } else if (visited) {
            ringColor = "var(--color-accent)";
          } else if (isHovered) {
            ringColor = "var(--color-accent)";
          }

          const sublabel = statusLabel ?? node.possibleSublabels[0];
          const ambient = ambientNodeAnimation(NODE_SEQUENCE[node.id], isLoopBranch);

          return (
            <g
              key={node.id}
              filter={isActive || isHovered ? "url(#node-glow)" : undefined}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              className="cursor-help"
            >
              <motion.rect
                x={node.cx - node.w / 2}
                y={node.cy - node.h / 2}
                width={node.w}
                height={node.h}
                rx={9}
                fill={visited || isHovered ? "var(--color-panel-raised)" : "var(--color-panel)"}
                stroke={ringColor}
                initial={{ strokeWidth: 1.5, opacity: idle ? 0.6 : 0.55 }}
                animate={
                  idle
                    ? ambient
                    : {
                        strokeWidth: isActive ? 3 : visited ? 2 : isHovered ? 2.5 : 1.5,
                        opacity: visited ? 1 : isHovered ? 0.95 : 0.6,
                      }
                }
                transition={idle ? undefined : transition}
              />
              <text
                x={node.cx}
                y={node.cy - 3}
                textAnchor="middle"
                className="font-data"
                fontSize={TITLE_FONT_SIZE}
                fontWeight={500}
                fill={visited || isHovered ? "var(--color-text)" : "var(--color-text-dim)"}
              >
                {node.label}
              </text>
              <text
                x={node.cx}
                y={node.cy + 14}
                textAnchor="middle"
                className="font-data"
                fontSize={SUBLABEL_FONT_SIZE}
                fill={statusLabel ? ringColor : "#b4b4bd"}
              >
                {sublabel}
              </text>
              {node.id === "rewrite_query" && visits > 0 && (
                <text
                  x={node.cx + node.w / 2 - 8}
                  y={node.cy - node.h / 2 - 7}
                  textAnchor="end"
                  className="font-data"
                  fontSize="11"
                  fontWeight={600}
                  fill="var(--color-accent)"
                >
                  x{visits}
                </text>
              )}
            </g>
          );
        })}
      </svg>

      {hoveredSpec && (
        <div
          className="absolute z-10 pointer-events-none max-w-[240px] rounded-lg border border-border-bright bg-panel-raised px-3 py-2 shadow-xl"
          style={{
            left: `${((hoveredSpec.cx - minX) / vbW) * 100}%`,
            top: `${((hoveredSpec.cy - minY + hoveredSpec.h / 2 + 12) / vbH) * 100}%`,
            transform: "translateX(-50%)",
          }}
        >
          <p className="text-[11px] leading-relaxed text-text-dim">{hoveredSpec.tooltip}</p>
        </div>
      )}
    </div>
  );
}

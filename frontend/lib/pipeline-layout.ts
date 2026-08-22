// Framework-free pipeline graph geometry. Node sizes are DERIVED from actual
// text content -- JetBrains Mono is fixed-width (600/1000 em advance for
// every glyph including underscore/space/plus), so character-count-based
// measurement is exact, not a guess -- and positions are computed from a
// fixed inter-node gap rather than hand-picked coordinates. This is the
// single source of truth for both the PipelineGraph component and
// scripts/verify-pipeline-layout.ts, which asserts on every run that no
// label overflows its box and no label chip collides with a node.

export type NodeId = "retrieve" | "grade_documents" | "rewrite_query" | "generate" | "check_hallucination";

export const MONO_CHAR_WIDTH_RATIO = 0.6; // JetBrains Mono: 600 units / 1000 upm
export const TEXT_WIDTH_SAFETY_FACTOR = 1.08; // margin for kerning/subpixel rounding

export function textWidth(text: string, fontSize: number): number {
  return text.length * fontSize * MONO_CHAR_WIDTH_RATIO * TEXT_WIDTH_SAFETY_FACTOR;
}

export const TITLE_FONT_SIZE = 14;
export const SUBLABEL_FONT_SIZE = 11;
export const NODE_H_PADDING = 18; // per side
export const NODE_V_PADDING = 14; // per side
export const TITLE_SUBLABEL_GAP = 6;

export interface NodeContent {
  id: NodeId;
  label: string;
  /** Every string this node's sublabel can ever show (idle description + any pass/fail states) -- sizing must fit the longest one. */
  possibleSublabels: string[];
  tooltip: string;
}

export const NODE_CONTENT: NodeContent[] = [
  {
    id: "retrieve",
    label: "retrieve",
    possibleSublabels: ["hybrid dense+BM25+rerank"],
    tooltip:
      "Embeds the query for dense (semantic) search and runs BM25 keyword search in parallel, fuses both ranked lists with Reciprocal Rank Fusion, then reranks the fused candidates with a cross-encoder.",
  },
  {
    id: "grade_documents",
    label: "grade_documents",
    possibleSublabels: ["relevance check", "relevant", "not relevant"],
    tooltip:
      "Claude judges whether the retrieved chunks actually contain enough information to answer the question -- not just whether they're topically similar.",
  },
  {
    id: "rewrite_query",
    label: "rewrite_query",
    possibleSublabels: ["query reformulation"],
    tooltip:
      "If retrieval was graded irrelevant, Claude reformulates the question to be more retrievable and tries again -- capped at 2 attempts, then it proceeds to generate anyway.",
  },
  {
    id: "generate",
    label: "generate",
    possibleSublabels: ["grounded synthesis"],
    tooltip:
      "Claude answers using only the retrieved chunks, with inline citations like [source.pdf pN] -- explicitly instructed not to use outside knowledge.",
  },
  {
    id: "check_hallucination",
    label: "check_hallucination",
    possibleSublabels: ["hallucination check", "grounded", "ungrounded"],
    tooltip:
      "Claude re-checks every claim in the answer against the retrieved context. An ungrounded answer triggers one regeneration attempt; if it's still ungrounded, the answer ships with a low-confidence flag.",
  },
];

export interface NodeSize {
  w: number;
  h: number;
}

export function computeNodeSize(content: NodeContent): NodeSize {
  const titleW = textWidth(content.label, TITLE_FONT_SIZE);
  const maxSublabelW = Math.max(...content.possibleSublabels.map((s) => textWidth(s, SUBLABEL_FONT_SIZE)));
  const contentW = Math.max(titleW, maxSublabelW);
  const w = Math.ceil(contentW + NODE_H_PADDING * 2);
  const h = Math.ceil(TITLE_FONT_SIZE + TITLE_SUBLABEL_GAP + SUBLABEL_FONT_SIZE + NODE_V_PADDING * 2);
  return { w, h };
}

export interface NodeBox extends NodeContent, NodeSize {
  cx: number;
  cy: number;
}

export const SPINE_GAP = 48; // horizontal gap between box edges on the main spine
export const BRANCH_VERTICAL_GAP = 46; // vertical gap between the spine and rewrite_query
export const VIEWBOX_PADDING = 28;

export const LABEL_FONT_SIZE = 9.5;
export const LABEL_H_PADDING = 5;
export const LABEL_V_PADDING = 4.5;
export const LABEL_CHIP_HEIGHT = LABEL_FONT_SIZE + LABEL_V_PADDING * 2;
export const LABEL_CLEARANCE_MARGIN = 8;

export interface EdgeSpec {
  key: string;
  d: string;
  label?: string;
  labelXY?: [number, number];
  sequence: number;
  dashed?: boolean;
}

export interface LabelChip {
  edgeKey: string;
  label: string;
  x: number; // left
  y: number; // top
  width: number;
  height: number;
}

export function computeLabelChip(edgeKey: string, label: string, centerX: number, centerY: number): LabelChip {
  const textW = textWidth(label, LABEL_FONT_SIZE);
  const width = textW + LABEL_H_PADDING * 2;
  const height = LABEL_FONT_SIZE + LABEL_V_PADDING * 2;
  return { edgeKey, label, x: centerX - width / 2, y: centerY - height / 2, width, height };
}

interface EdgePoint {
  x: number;
  y: number;
}

function edgePoint(node: NodeBox, side: "top" | "bottom" | "left" | "right", offsetFrac = 0): EdgePoint {
  switch (side) {
    case "left":
      return { x: node.cx - node.w / 2, y: node.cy + offsetFrac * node.h };
    case "right":
      return { x: node.cx + node.w / 2, y: node.cy + offsetFrac * node.h };
    case "top":
      return { x: node.cx + offsetFrac * node.w, y: node.cy - node.h / 2 };
    case "bottom":
      return { x: node.cx + offsetFrac * node.w, y: node.cy + node.h / 2 };
  }
}

export interface LayoutResult {
  nodes: NodeBox[];
  edges: EdgeSpec[];
  labelChips: LabelChip[];
  viewBox: string;
}

export function computeLayout(): LayoutResult {
  const sizes = new Map<NodeId, NodeSize>();
  for (const c of NODE_CONTENT) sizes.set(c.id, computeNodeSize(c));

  const spineOrder: NodeId[] = ["retrieve", "grade_documents", "generate", "check_hallucination"];
  const spineY = 0;

  let runningX = 0;
  const positions = new Map<NodeId, { cx: number; cy: number }>();
  for (const id of spineOrder) {
    const size = sizes.get(id)!;
    const cx = runningX + size.w / 2;
    positions.set(id, { cx, cy: spineY });
    runningX += size.w + SPINE_GAP;
  }

  const retrievePos = positions.get("retrieve")!;
  const gradePos = positions.get("grade_documents")!;
  const rewriteSize = sizes.get("rewrite_query")!;
  const spineNodeH = sizes.get("retrieve")!.h;
  const rewriteCx = retrievePos.cx + (gradePos.cx - retrievePos.cx) * 0.42;
  const rewriteCy = spineY - spineNodeH / 2 - BRANCH_VERTICAL_GAP - rewriteSize.h / 2;
  positions.set("rewrite_query", { cx: rewriteCx, cy: rewriteCy });

  const nodes: NodeBox[] = NODE_CONTENT.map((c) => ({ ...c, ...sizes.get(c.id)!, ...positions.get(c.id)! }));
  const nodeById = new Map(nodes.map((n) => [n.id, n]));
  const retrieve = nodeById.get("retrieve")!;
  const grade = nodeById.get("grade_documents")!;
  const rewrite = nodeById.get("rewrite_query")!;
  const generate = nodeById.get("generate")!;
  const check = nodeById.get("check_hallucination")!;

  const edges: EdgeSpec[] = [];
  const labelChips: LabelChip[] = [];

  function straightEdge(key: string, from: NodeBox, to: NodeBox, label: string | undefined, sequence: number) {
    const start = edgePoint(from, "right");
    const end = edgePoint(to, "left");
    const d = `M${start.x},${start.y} L${end.x},${end.y}`;
    let labelXY: [number, number] | undefined;
    if (label) {
      const midX = (start.x + end.x) / 2;
      // Clear of every node's rectangle regardless of X: placed below the
      // shared spine height, not just offset from the line, since a chip
      // wider than the node gap would otherwise still overlap the nodes.
      const halfHeight = Math.max(from.h, to.h) / 2;
      const labelY = start.y + halfHeight + LABEL_CHIP_HEIGHT / 2 + LABEL_CLEARANCE_MARGIN;
      labelXY = [midX, labelY];
      labelChips.push(computeLabelChip(key, label, midX, labelY));
    }
    edges.push({ key, d, label, labelXY, sequence });
  }

  straightEdge("retrieve->grade_documents", retrieve, grade, undefined, 1);
  straightEdge("grade_documents->generate", grade, generate, "relevant", 3);
  straightEdge("generate->check_hallucination", generate, check, undefined, 5);

  // Curved branch: grade_documents (top edge) -> rewrite_query (bottom edge)
  {
    const start = edgePoint(grade, "top", -0.25);
    const end = edgePoint(rewrite, "bottom", 0.2);
    const midY = (start.y + end.y) / 2;
    const d = `M${start.x},${start.y} C${start.x},${midY} ${end.x},${midY} ${end.x},${end.y}`;
    const labelX = (start.x + end.x) / 2;
    labelChips.push(computeLabelChip("grade_documents->rewrite_query", "not relevant", labelX, midY));
    edges.push({
      key: "grade_documents->rewrite_query",
      d,
      label: "not relevant",
      labelXY: [labelX, midY],
      sequence: 2.5,
      dashed: true,
    });
  }

  // Curved loop-back: rewrite_query (bottom edge) -> retrieve (top edge)
  {
    const start = edgePoint(rewrite, "bottom", -0.3);
    const end = edgePoint(retrieve, "top", 0.15);
    const midY = (start.y + end.y) / 2;
    const d = `M${start.x},${start.y} C${start.x},${midY} ${end.x},${midY} ${end.x},${end.y}`;
    const labelX = (start.x + end.x) / 2;
    labelChips.push(computeLabelChip("rewrite_query->retrieve", "loop, max 2x", labelX, midY));
    edges.push({
      key: "rewrite_query->retrieve",
      d,
      label: "loop, max 2x",
      labelXY: [labelX, midY],
      sequence: 2.7,
      dashed: true,
    });
  }

  const allX: number[] = [];
  const allY: number[] = [];
  for (const n of nodes) {
    allX.push(n.cx - n.w / 2, n.cx + n.w / 2);
    allY.push(n.cy - n.h / 2, n.cy + n.h / 2);
  }
  for (const chip of labelChips) {
    allX.push(chip.x, chip.x + chip.width);
    allY.push(chip.y, chip.y + chip.height);
  }

  const minX = Math.min(...allX) - VIEWBOX_PADDING;
  const minY = Math.min(...allY) - VIEWBOX_PADDING;
  const maxX = Math.max(...allX) + VIEWBOX_PADDING;
  const maxY = Math.max(...allY) + VIEWBOX_PADDING;

  return { nodes, edges, labelChips, viewBox: `${minX} ${minY} ${maxX - minX} ${maxY - minY}` };
}

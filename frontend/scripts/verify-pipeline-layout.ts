// Geometric regression guard for the pipeline graph. Run directly with:
//   node scripts/verify-pipeline-layout.ts
// Re-derives text widths and box collisions independently from the layout
// module's own output -- this is a check ON computeLayout()'s result, not a
// re-statement of its logic, so a bug in computeNodeSize/computeLabelChip
// would still be caught here.

import {
  computeLayout,
  textWidth,
  NODE_CONTENT,
  NODE_H_PADDING,
  SUBLABEL_FONT_SIZE,
  TITLE_FONT_SIZE,
  type NodeBox,
  type LabelChip,
} from "../lib/pipeline-layout.ts";

interface Check {
  name: string;
  pass: boolean;
  detail: string;
}

const checks: Check[] = [];

function rectsIntersect(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
): boolean {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
}

const { nodes, labelChips, viewBox } = computeLayout();
const nodeById = new Map<string, NodeBox>(nodes.map((n) => [n.id, n]));

// 1. Every node's title AND every possible sublabel must fit inside its box.
for (const content of NODE_CONTENT) {
  const node = nodeById.get(content.id)!;
  const availableWidth = node.w - NODE_H_PADDING * 2;

  const titleW = textWidth(content.label, TITLE_FONT_SIZE);
  checks.push({
    name: `${content.id}: title "${content.label}" fits`,
    pass: titleW <= availableWidth,
    detail: `title width ${titleW.toFixed(1)}px <= available ${availableWidth.toFixed(1)}px (box w=${node.w})`,
  });

  for (const sublabel of content.possibleSublabels) {
    const subW = textWidth(sublabel, SUBLABEL_FONT_SIZE);
    checks.push({
      name: `${content.id}: sublabel "${sublabel}" fits`,
      pass: subW <= availableWidth,
      detail: `sublabel width ${subW.toFixed(1)}px <= available ${availableWidth.toFixed(1)}px (box w=${node.w})`,
    });
  }
}

// 2. No label chip may intersect any node's bounding box.
function nodeRect(n: NodeBox) {
  return { x: n.cx - n.w / 2, y: n.cy - n.h / 2, width: n.w, height: n.h };
}

for (const chip of labelChips) {
  for (const node of nodes) {
    const intersects = rectsIntersect(chip, nodeRect(node));
    checks.push({
      name: `label "${chip.label}" (${chip.edgeKey}) clear of node "${node.id}"`,
      pass: !intersects,
      detail: intersects
        ? `OVERLAP: chip[${chip.x.toFixed(1)},${chip.y.toFixed(1)},${chip.width.toFixed(1)}x${chip.height.toFixed(1)}] vs node[${node.id} ${nodeRect(node).x.toFixed(1)},${nodeRect(node).y.toFixed(1)},${node.w}x${node.h}]`
        : "clear",
    });
  }
}

// 3. No two nodes may overlap each other.
for (let i = 0; i < nodes.length; i++) {
  for (let j = i + 1; j < nodes.length; j++) {
    const a = nodeRect(nodes[i]);
    const b = nodeRect(nodes[j]);
    const intersects = rectsIntersect(a, b);
    checks.push({
      name: `node "${nodes[i].id}" clear of node "${nodes[j].id}"`,
      pass: !intersects,
      detail: intersects ? "OVERLAP" : "clear",
    });
  }
}

// 4. viewBox must actually contain every node and label chip (nothing clips).
const [vbX, vbY, vbW, vbH] = viewBox.split(" ").map(Number);
for (const node of nodes) {
  const r = nodeRect(node);
  const contained = r.x >= vbX && r.y >= vbY && r.x + r.width <= vbX + vbW && r.y + r.height <= vbY + vbH;
  checks.push({
    name: `node "${node.id}" within viewBox`,
    pass: contained,
    detail: contained ? "contained" : `CLIPPED: node rect [${r.x},${r.y},${r.width}x${r.height}] vs viewBox ${viewBox}`,
  });
}
for (const chip of labelChips) {
  const contained = chip.x >= vbX && chip.y >= vbY && chip.x + chip.width <= vbX + vbW && chip.y + chip.height <= vbY + vbH;
  checks.push({
    name: `label "${chip.label}" within viewBox`,
    pass: contained,
    detail: contained ? "contained" : `CLIPPED vs viewBox ${viewBox}`,
  });
}

const failed = checks.filter((c) => !c.pass);

console.log(`Pipeline layout verification -- ${checks.length} checks`);
console.log(`viewBox: ${viewBox}\n`);

for (const c of checks) {
  const mark = c.pass ? "PASS" : "FAIL";
  console.log(`[${mark}] ${c.name} -- ${c.detail}`);
}

console.log(`\n${checks.length - failed.length}/${checks.length} passed`);

if (failed.length > 0) {
  console.error(`\n${failed.length} CHECK(S) FAILED`);
  process.exit(1);
} else {
  console.log("\nAll geometry checks passed.");
}

const CITATION_PATTERN = /\[([^[\]]+?\.pdf) p(\d+)\]/g;

export interface CitationSegment {
  type: "citation";
  source: string;
  page: number;
  raw: string;
}

export interface TextSegment {
  type: "text";
  value: string;
}

export type AnswerSegment = CitationSegment | TextSegment;

export function parseAnswerCitations(answer: string): AnswerSegment[] {
  const segments: AnswerSegment[] = [];
  let lastIndex = 0;

  for (const match of answer.matchAll(CITATION_PATTERN)) {
    const [raw, source, pageStr] = match;
    const index = match.index ?? 0;
    if (index > lastIndex) {
      segments.push({ type: "text", value: answer.slice(lastIndex, index) });
    }
    segments.push({ type: "citation", source, page: Number(pageStr), raw });
    lastIndex = index + raw.length;
  }

  if (lastIndex < answer.length) {
    segments.push({ type: "text", value: answer.slice(lastIndex) });
  }

  return segments;
}

export function citationKey(source: string, page: number): string {
  return `${source}||${page}`;
}

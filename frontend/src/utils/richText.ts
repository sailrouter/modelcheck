// SR.Intelligence's answers: blank-line paragraphs, "- " lists and **bold**,
// turned into blocks the page draws as elements (never as raw HTML).

export interface Span {
  text: string;
  bold: boolean;
}

export interface Block {
  list: boolean;
  // One entry per line (a paragraph's lines or a list's items).
  lines: Span[][];
}

const LIST_LINE = /^\s*[-•]\s+/;
const BOLD = /\*\*(.+?)\*\*/g;
const PARAGRAPH_BREAK = /\n\s*\n/;

export function spans(line: string): Span[] {
  // A line split into plain and **bold** parts.
  const out: Span[] = [];
  let last = 0;
  for (const match of line.matchAll(BOLD)) {
    const at = match.index ?? 0;
    if (at > last) out.push({ text: line.slice(last, at), bold: false });
    out.push({ text: match[1] ?? "", bold: true });
    last = at + match[0].length;
  }
  if (last < line.length) out.push({ text: line.slice(last), bold: false });
  return out;
}

export function richBlocks(text: string): Block[] {
  const out: Block[] = [];
  for (const block of text.trim().split(PARAGRAPH_BREAK)) {
    const lines = block.split("\n");
    const list = lines.every(isListLine);
    out.push({ list, lines: lines.map(list ? listItem : spans) });
  }
  return out;
}

function isListLine(line: string): boolean {
  return LIST_LINE.test(line);
}

function listItem(line: string): Span[] {
  return spans(line.replace(LIST_LINE, ""));
}

// What a chart's hover shows: a heading, one line per model (or the
// measurement), and either a vertical line or a ring on a picked point.

export interface TipRow {
  // The model the line is about (its swatch), or null for the measurement.
  model: string | null;
  label: string;
  // The main number.
  value: string;
  // Drawn bold (every value, except the not-picked models in the scatter's list).
  strong: boolean;
  // Smaller text after it (an error, an interval, n).
  note?: string;
}

export interface Tip {
  head: string;
  rows: TipRow[];
  // Lines without a swatch (the Taylor diagram's numbers).
  facts?: { label: string; value: string }[];
  // A column's vertical line: x and its top and height, or null.
  cursor: { x: number; top: number; height: number } | null;
  // The picked point (a ring is drawn round it), or null.
  mark: [number, number] | null;
  // Where the box goes: beside x, from y down.
  anchor: [number, number];
}

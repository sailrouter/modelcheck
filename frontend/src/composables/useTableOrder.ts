// The ranking list's order: the server's ranking, or the column the user
// sorted by. The list shows its rows in it; the chart's legend and hover boxes
// list the models in it too.

import { computed } from "vue";

import type { ScoreRow } from "../api/client";
import type { CellContext } from "../utils/cells";
import { allColumns, columnByKey, compareRows, headColumns, positions } from "../utils/ranking";
import { useComparison } from "./useComparison";
import { useSelection } from "./useSelection";
import { useText } from "./useText";

export function chooseVariable(id: string): void {
  // Show another quantity. A sort by a column the new quantity lacks falls back to the ranking.
  const selection = useSelection();
  if (id === selection.variable.value) return;
  selection.variable.value = id;
  const columns = headColumns(selection.isSci.value, selection.isWind.value, selection.isDirection.value);
  if (!columnByKey(allColumns(columns, selection.isSci.value), selection.sort.value.key)) {
    selection.sort.value = { key: null, desc: false };
  }
}

export function useTableOrder() {
  const selection = useSelection();
  const { rows } = useComparison();
  const { locale } = useText();

  const columns = computed(() => headColumns(selection.isSci.value, selection.isWind.value, selection.isDirection.value));
  const sortColumn = computed(() => columnByKey(allColumns(columns.value, selection.isSci.value), selection.sort.value.key));
  const sorted = computed(() => {
    const col = sortColumn.value;
    if (!col) return rows.value;
    return [...rows.value].sort((a, b) => compareRows(a, b, col, selection.sort.value.desc, locale.value));
  });
  // The model ids, in the list's order.
  const order = computed(() => sorted.value.map((row) => row.model));
  // What a cell needs to write its number (null until the quantity is known).
  const context = computed<CellContext | null>(() => {
    const v = selection.currentVar.value;
    return v ? { wind: selection.isWind.value, direction: selection.isDirection.value, v, unit: selection.unit.value } : null;
  });

  const positionOf = computed(() => positions(rows.value));

  function rankOf(row: ScoreRow): number | string {
    // Scientific view: the shared rank (equal within the noise); else the position.
    return (selection.isSci.value ? row.rank : positionOf.value.get(row.model)) ?? "";
  }

  return { columns, sorted, order, context, rankOf };
}

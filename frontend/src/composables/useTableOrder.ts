// The ranking list's order: the server's ranking, or the column the user
// sorted by. The list shows its rows in it; the chart's legend and hover boxes
// list the models in it too.

import { computed } from "vue";

import { allColumns, columnByKey, compareRows, headColumns } from "../utils/ranking";
import { useComparison } from "./useComparison";
import { useSelection } from "./useSelection";
import { useText } from "./useText";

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

  return { columns, sorted, order };
}

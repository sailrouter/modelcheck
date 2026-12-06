// How each model is shown: colour, dash (scientific view), name, tooltip.
// A model keeps its colour per station: its place in the station's model list.

import { computed } from "vue";

import type { Cell, ModelOut } from "../api/client";
import {
  CELL_NEAR_KM, CSS_OBS, CSS_OBS_SCI, DAY_S, GROUP_ATMOS, HOUR_S, PALETTE_BRIGHT, PALETTE_DARK, SCI_DASHES, SCI_PALETTE,
} from "../config";
import { useComparison } from "./useComparison";
import { useSelection } from "./useSelection";
import { useText } from "./useText";
import { useTheme } from "./useTheme";

const HOURS_PER_DAY = DAY_S / HOUR_S;

function leadText(hours: number): string {
  const { t } = useText();
  if (hours >= 2 * HOURS_PER_DAY) return t("model.days", { n: Math.round(hours / HOURS_PER_DAY) });
  return t("model.hours", { n: hours });
}

function areaText(domain: number[] | null): string {
  // domain: [lat_min, lat_max, lon_min, lon_max], or null for the whole world.
  const { t, hemi } = useText();
  const [s, n, w, e] = domain ?? [];
  if (s === undefined || n === undefined || w === undefined || e === undefined) return t("model.world");
  return t("model.areaBox", { south: hemi(s, "N", "S"), north: hemi(n, "N", "S"),
    west: hemi(w, "E", "W"), east: hemi(e, "E", "W") });
}

function cellText(m: ModelOut, cell: Cell): string {
  // Where the model is read, and (atmospheric models) the height its temperatures are corrected to.
  const { t, tOr, coordText } = useText();
  let text = cell.km < CELL_NEAR_KM
    ? t("model.cellNear")
    : t("model.cellFar", { km: cell.km.toFixed(1), dir: tOr(`compass.${cell.compass}`, cell.compass),
      pos: coordText(cell.lat, cell.lon) });
  if (m.group === GROUP_ATMOS && cell.elevation_m !== null) {
    text += t("model.tempCorrected", { m: Math.round(cell.elevation_m) });
  }
  return text;
}

function tooltipOf(m: ModelOut | null, cell: Cell | undefined): string {
  // The model's facts, one per line, and where it is read for the station.
  if (!m) return "";
  const { t } = useText();
  const lines = [m.label];
  if (m.provider) lines.push(`${t(`provider.${m.provider}`)} · ${t(`modelKind.${m.kind}`)}`);
  lines.push(t("model.grid", { km: m.resolution_km, lead: leadText(m.max_lead_h) }));
  lines.push(t("model.area", { area: areaText(m.domain) }));
  lines.push(cell ? cellText(m, cell) : t("model.cellLoading"));
  return lines.join("\n");
}

export function useModels() {
  const selection = useSelection();
  const { modelCells } = useComparison();
  const { isDark, cssColor } = useTheme();

  const index = computed(() => {
    const out = new Map<string, number>();
    selection.station.value?.models.forEach((m, i) => out.set(m.id, i));
    return out;
  });
  const palette = computed(() => (selection.isSci.value ? SCI_PALETTE : (isDark.value ? PALETTE_DARK : PALETTE_BRIGHT)));
  const obsColor = computed(() => cssColor(selection.isSci.value ? CSS_OBS_SCI : CSS_OBS));

  function colorFor(id: string): string {
    const list = palette.value;
    return list[(index.value.get(id) ?? 0) % list.length] ?? "";
  }

  function dashFor(id: string): string {
    // Scientific view: once the colours run out, the next lines are dashed.
    if (!selection.isSci.value) return "";
    return SCI_DASHES[Math.floor((index.value.get(id) ?? 0) / SCI_PALETTE.length) % SCI_DASHES.length] ?? "";
  }

  function modelOf(id: string): ModelOut | null {
    return selection.station.value?.models.find((m) => m.id === id) ?? null;
  }

  function labelFor(id: string): string {
    return modelOf(id)?.label ?? id;
  }

  function modelTooltip(id: string): string {
    return tooltipOf(modelOf(id), modelCells.value[id]);
  }

  return { colorFor, dashFor, labelFor, modelOf, modelTooltip, obsColor };
}

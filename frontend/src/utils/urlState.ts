// The selection in the address (?station=&var=&days=&lead=&view=), so a
// copied link opens the same view.

import { URL_DAYS, URL_LEAD, URL_STATION, URL_VAR, URL_VIEW } from "../config";

export interface UrlState {
  station: string | null;
  variable: string | null;
  days: number | null;
  bucket: number | null;
  view: string | null;
}

function numberOrNull(text: string | null): number | null {
  const value = Number(text);
  return text && Number.isFinite(value) && value > 0 ? value : null;
}

export function readUrlState(search: string): UrlState {
  // The selection named in the address (values are checked where used).
  const params = new URLSearchParams(search);
  return {
    station: params.get(URL_STATION),
    variable: params.get(URL_VAR),
    days: numberOrNull(params.get(URL_DAYS)),
    bucket: numberOrNull(params.get(URL_LEAD)),
    view: params.get(URL_VIEW),
  };
}

export function urlSearch(state: { station: string; variable: string; days: number; bucket: number; view: string }): string {
  const params = new URLSearchParams();
  params.set(URL_STATION, state.station);
  params.set(URL_VAR, state.variable);
  params.set(URL_DAYS, String(state.days));
  params.set(URL_LEAD, String(state.bucket));
  params.set(URL_VIEW, state.view);
  return `?${params.toString()}`;
}

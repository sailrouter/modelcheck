// What the collector is loading: polled often while busy, rarely when idle,
// and not at all while the tab is hidden (it asks again once it is shown).
// A finished run reloads the station's data.

import { ref, shallowRef, watch } from "vue";


import { fetchStatus, type Status } from "../api/client";
import { STATUS_POLL_BUSY_MS, STATUS_POLL_IDLE_MS } from "../config";
import { loadingStarted } from "./useSelection";

const status = shallowRef<Status | null>(null);
// `finished_at` of the last run the page has data from.
const finishedAt = ref<number | null>(null);
let timer: number | null = null;

export function useStatus() {
  return { status, finishedAt };
}

async function poll(onFinished: () => void): Promise<void> {
  let busy = false;
  try {
    const body = await fetchStatus();
    busy = body.busy;
    status.value = body;
    // A run just ended: reload the station, the list and the chart.
    if (finishedAt.value !== null && body.finished_at !== finishedAt.value) onFinished();
    finishedAt.value = body.finished_at;
  } catch {
    status.value = null;
  }
  // A hidden tab stops here; showing it again resumes (resumeWhenShown).
  if (!document.hidden) schedule(onFinished, busy ? STATUS_POLL_BUSY_MS : STATUS_POLL_IDLE_MS);
}

function schedule(onFinished: () => void, delay: number): void {
  if (timer !== null) window.clearTimeout(timer);
  timer = window.setTimeout(poll, delay, onFinished);
}

function resumeWhenShown(onFinished: () => void): void {
  // Asks at once: a run that finished meanwhile reloads the station.
  if (!document.hidden) schedule(onFinished, 0);
}

export function installStatus(onFinished: () => void): void {
  // Starts polling, and asks at once when opening a station started a load.
  void poll(onFinished);
  watch(loadingStarted, () => schedule(onFinished, 0));
  document.addEventListener("visibilitychange", () => resumeWhenShown(onFinished));
}

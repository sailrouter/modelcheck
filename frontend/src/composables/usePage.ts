// Which page is shown: the comparison or the about page (<base>about). A
// real address, so the about page can be linked to and the back button works.

import { computed, ref } from "vue";

import { PAGE_ABOUT, PAGE_MAIN, type Page } from "../config";

const BASE = import.meta.env.BASE_URL;

function pageOf(pathname: string): Page {
  return pathname === `${BASE}${PAGE_ABOUT}` ? PAGE_ABOUT : PAGE_MAIN;
}

const page = ref<Page>(pageOf(location.pathname));
// The comparison's address query (?station=…), so going back restores the selection.
let comparisonSearch = location.search;

function onPopState(): void {
  page.value = pageOf(location.pathname);
}

window.addEventListener("popstate", onPopState);

export function rememberSearch(search: string): void {
  comparisonSearch = search;
}

export function usePage() {
  const isAbout = computed(() => page.value === PAGE_ABOUT);

  function go(next: Page): void {
    const path = next === PAGE_ABOUT ? `${BASE}${PAGE_ABOUT}` : `${BASE}${comparisonSearch}`;
    history.pushState(null, "", path);
    page.value = next;
    window.scrollTo(0, 0);
  }

  return { isAbout, go };
}

// An element's width and height in pixels, kept up to date.

import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

export function useElementSize(target: Ref<HTMLElement | null>) {
  const width = ref(0);
  const height = ref(0);
  let observer: ResizeObserver | null = null;

  function measure(): void {
    const box = target.value?.getBoundingClientRect();
    width.value = Math.round(box?.width ?? 0);
    height.value = Math.round(box?.height ?? 0);
  }

  onMounted(() => {
    measure();
    observer = new ResizeObserver(measure);
    if (target.value) observer.observe(target.value);
  });
  onBeforeUnmount(() => observer?.disconnect());

  return { width, height };
}

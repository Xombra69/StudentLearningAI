import { useEffect } from "react";

let forms = 0; // how many forms on the page have changes that are not saved

/** Warns before a refresh, closing the tab or another page throws changes away. */
export function useUnsaved(changed: boolean) {
  useEffect(() => {
    if (!changed) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    forms++;
    window.addEventListener("beforeunload", ask);
    return () => {
      forms--;
      window.removeEventListener("beforeunload", ask);
    };
  }, [changed]);
}

export function mayLeave() {
  return forms === 0 || window.confirm("You have changes that are not saved. Leave without saving?");
}

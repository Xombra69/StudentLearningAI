/** Where this browser keeps the chosen theme. */
export const SAVED = "theme";

/** Runs before the page is first painted, so that nobody sees a flash of the other theme. */
export const APPLY_THEME = `try{if(localStorage.getItem("${SAVED}")==="light")document.documentElement.dataset.theme="light"}catch{}`;

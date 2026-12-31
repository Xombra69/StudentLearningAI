import type { HandInFile } from "./api";

const PIXELS = 1600; // the width of a drawn PDF page: sharp enough to zoom in
const LARGEST_PAGE = 16_000_000; // pixels. Phones refuse larger drawings

/** One page. `show` puts it in the box, which is only done when it comes into view. */
export type Sheet = { ratio: number | null; show: (box: HTMLElement) => Promise<() => void> };
export type Opened = { sheets: Sheet[]; close: () => void };

async function openPhoto(data: Blob): Promise<Opened> {
  const url = URL.createObjectURL(data);
  const photo = new Image();
  photo.src = url;
  await photo.decode();
  const show = async (box: HTMLElement) => {
    box.replaceChildren(photo);
    return () => {};
  };
  return {
    sheets: [{ ratio: photo.naturalWidth / photo.naturalHeight, show }],
    close: () => URL.revokeObjectURL(url),
  };
}

async function openPdf(data: Blob): Promise<Opened> {
  // The "legacy" one also works in browsers that are a few years old
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/legacy/build/pdf.worker.min.mjs",
    import.meta.url,
  ).toString();
  const loading = pdfjs.getDocument({
    data: await data.arrayBuffer(),
    // Some scanners need these. They are copied from node_modules/pdfjs-dist/wasm: copy them
    // again after an update. Our security policy does not allow the faster kind
    wasmUrl: "/pdfjs/",
    useWasm: false,
  });
  try {
    const pdf = await loading.promise;
    const sheets: Sheet[] = [];
    for (let number = 1; number <= pdf.numPages; number++) {
      const page = await pdf.getPage(number);
      const size = page.getViewport({ scale: 1 });
      const scale = Math.min(PIXELS / size.width, Math.sqrt(LARGEST_PAGE / (size.width * size.height)));
      sheets.push({
        ratio: size.width / size.height,
        show: async (box) => {
          const canvas = document.createElement("canvas");
          const viewport = page.getViewport({ scale });
          canvas.width = Math.floor(viewport.width);
          canvas.height = Math.floor(viewport.height);
          box.replaceChildren(canvas);
          const drawing = page.render({ canvas, viewport });
          drawing.promise.catch(() => {}); // stopped, because the page was closed
          return () => {
            drawing.cancel();
            canvas.width = 0; // gives the memory back at once
          };
        },
      });
    }
    return { sheets, close: () => void loading.destroy() };
  } catch (error) {
    loading.destroy();
    throw error;
  }
}

let documents = 0;

async function openWord(data: Blob): Promise<Opened> {
  const { renderAsync } = await import("docx-preview");
  const body = document.createElement("div");
  const styles = document.createElement("div");
  await renderAsync(data, body, styles, {
    className: `word${++documents}`, // so that two documents do not change each other
    inWrapper: false,
    ignoreLastRenderedPageBreak: false,
    useBase64URL: true,
    renderAltChunks: false,
  });
  // A student wrote this file: keep what can be read, and nothing that can do something
  body.querySelectorAll("script, iframe, object, embed, form, link, meta").forEach((part) => part.remove());
  body.querySelectorAll("*").forEach((part) => {
    for (const { name, value } of [...part.attributes]) {
      const isLink = /(^|:)href$/i.test(name) && !value.startsWith("data:image/") && !value.startsWith("#");
      if (isLink || /^on/i.test(name) || name === "srcdoc") part.removeAttribute(name);
    }
  });
  const pages = [...body.children].filter((part): part is HTMLElement => part instanceof HTMLElement && part.tagName !== "STYLE");
  return {
    sheets: pages.map((page) => ({
      ratio: null,
      show: async (box) => {
        const holder = document.createElement("div");
        page.style.overflow = "hidden";
        holder.append(styles.cloneNode(true), page);
        box.replaceChildren(holder);
        // Always laid out at the size of the paper and only then made smaller or larger, so that
        // lines break in the same places on every screen and marks stay where they were put.
        // CSS zoom would lay the text out again for each size
        holder.style.width = "max-content";
        holder.style.transformOrigin = "0 0";
        holder.style.textRendering = "geometricPrecision"; // letters are as wide on every screen
        const fit = () => {
          const scale = box.clientWidth / page.offsetWidth;
          holder.style.transform = `scale(${scale})`;
          box.style.height = `${page.offsetHeight * scale}px`;
        };
        const watch = new ResizeObserver(fit);
        watch.observe(box);
        watch.observe(page); // it grows when its pictures appear
        fit();
        return () => {
          watch.disconnect();
          box.style.height = "";
        };
      },
    })),
    close: () => {},
  };
}

/** Opens a photo, PDF or Word file inside the page, without leaving the browser. */
export function openDocument(kind: HandInFile["kind"], data: Blob): Promise<Opened> {
  if (kind === "pdf") return openPdf(data);
  return kind === "docx" ? openWord(data) : openPhoto(data);
}

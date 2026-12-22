/**
 * Lazy-loaded, progressive Mermaid v11 renderer for GitHub Pages (jekyll-theme-primer).
 *
 * Swap MERMAID_MODULE_URL to a self-hosted ESM bundle under assets/vendor/mermaid/
 * for zero-third-party/air-gapped deployments (Option R2).
 */
const MERMAID_MODULE_URL =
  "https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.esm.min.mjs";

const CODE_SELECTOR = "div.language-mermaid pre code, pre > code.language-mermaid";

function collectMermaidTargets(root = document) {
  const seen = new Set();
  const targets = [];

  for (const codeEl of root.querySelectorAll(CODE_SELECTOR)) {
    const container = codeEl.closest("div.language-mermaid") || codeEl.closest("pre");
    if (!container || seen.has(container)) {
      continue;
    }
    const source = (codeEl.textContent || "").trim();
    if (!source) {
      continue;
    }
    seen.add(container);
    targets.push({ container, source });
  }

  return targets;
}

function getOrCreateLightbox() {
  let dialog = document.querySelector("dialog.mermaid-lightbox");
  if (dialog) {
    return dialog;
  }

  dialog = document.createElement("dialog");
  dialog.className = "mermaid-lightbox";
  dialog.setAttribute("aria-label", "Expanded diagram view");

  const header = document.createElement("div");
  header.className = "mermaid-lightbox-header";

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "mermaid-lightbox-close";
  closeBtn.setAttribute("aria-label", "Close expanded diagram");
  closeBtn.textContent = "Close";
  closeBtn.addEventListener("click", () => dialog.close());

  const body = document.createElement("div");
  body.className = "mermaid-lightbox-body";

  header.append(closeBtn);
  dialog.append(header, body);

  // Light-dismiss on backdrop click without affecting inner content clicks.
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) {
      dialog.close();
    }
  });

  dialog.addEventListener("close", () => {
    body.replaceChildren();
  });

  document.body.append(dialog);
  return dialog;
}

function openLightbox(sourceSvg) {
  if (!sourceSvg || typeof HTMLDialogElement === "undefined") {
    return;
  }
  const dialog = getOrCreateLightbox();
  const body = dialog.querySelector(".mermaid-lightbox-body");
  if (!body) {
    return;
  }
  const clone = sourceSvg.cloneNode(true);
  clone.removeAttribute("style");
  clone.classList.add("mermaid-lightbox-svg");
  body.replaceChildren(clone);
  dialog.showModal();
}

function cleanupMermaidTempNodes(id) {
  for (const tempId of [id, `d${id}`]) {
    const el = document.getElementById(tempId);
    if (el && !el.closest("figure.mermaid-diagram")) {
      el.remove();
    }
  }
}

async function initMermaid() {
  const targets = collectMermaidTargets();
  if (targets.length === 0) {
    return;
  }

  let mermaid;
  try {
    const mod = await import(MERMAID_MODULE_URL);
    mermaid = mod.default || mod;
  } catch {
    // Offline, blocked CDN, or network error: leave readable source blocks intact.
    return;
  }

  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    theme: "default",
    flowchart: { useMaxWidth: true, htmlLabels: true },
  });

  for (let index = 0; index < targets.length; index += 1) {
    const { container, source } = targets[index];
    const diagramId = `mermaid-diagram-${index}`;

    try {
      const { svg, bindFunctions } = await mermaid.render(diagramId, source);

      const figure = document.createElement("figure");
      figure.className = "mermaid-diagram";
      figure.setAttribute("data-mermaid-rendered", "true");

      const canvas = document.createElement("div");
      canvas.className = "mermaid-canvas";
      canvas.innerHTML = svg;

      if (typeof bindFunctions === "function") {
        bindFunctions(canvas);
      }

      const expandBtn = document.createElement("button");
      expandBtn.type = "button";
      expandBtn.className = "mermaid-expand-btn";
      expandBtn.setAttribute("aria-label", "Expand diagram");
      expandBtn.textContent = "Expand";
      expandBtn.addEventListener("click", () => {
        openLightbox(canvas.querySelector("svg"));
      });

      figure.append(expandBtn, canvas);
      container.replaceWith(figure);
    } catch {
      cleanupMermaidTempNodes(diagramId);
      // Leave original fenced source block intact if this diagram fails to parse.
    }
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initMermaid, { once: true });
} else {
  initMermaid();
}

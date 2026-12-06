interface Window {
  __pioneerAppBaseUrl?: string;
}

interface Document {
  finishPioneerThemeBootstrap?: (replay: boolean) => void;
  revealPioneerTheme?: () => void;
}

(() => {
  const direct = window.parent === window;
  if (direct && typeof window.__pioneerAppBaseUrl !== "string") return;
  if (document.finishPioneerThemeBootstrap) return;

  const root = document.documentElement;
  root.dataset.pioneerThemePending = "";
  const reveal = () => delete root.dataset.pioneerThemePending;
  const fallback = setTimeout(reveal, 3000);

  let latest: MessageEvent<unknown> | undefined;

  const capture = (event: MessageEvent<unknown>) => {
    if (event.source !== window.parent || (direct && event.origin !== location.origin)) return;
    const { data } = event;
    if (typeof data === "object" && data !== null && "type" in data && data.type === "pioneer.theme") {
      latest = event;
    }
  };

  window.addEventListener("message", capture);
  document.finishPioneerThemeBootstrap = (replay) => {
    window.removeEventListener("message", capture);
    if (replay && latest) {
      const { data, origin, source } = latest;
      window.dispatchEvent(new MessageEvent("message", { data, origin, source }));
    }
    latest = undefined;
  };
  document.revealPioneerTheme = () => {
    clearTimeout(fallback);
    reveal();
  };
})();

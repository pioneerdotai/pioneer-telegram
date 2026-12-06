import reflex as rx
from reflex.utils.imports import ImportVar


def theme_bootstrap() -> rx.Component:
    return rx.el.script(
        """
(() => {
  const direct = window.parent === window;
  if (direct && typeof window.__pioneerAppBaseUrl !== "string") return;
  if (document.finishPioneerThemeBootstrap) return;

  const root = document.documentElement;
  root.dataset.pioneerThemePending = "";
  const reveal = () => delete root.dataset.pioneerThemePending;
  const fallback = setTimeout(reveal, 3000);
  let latest;
  const capture = (event) => {
    if (event.source !== window.parent || (direct && event.origin !== location.origin)) return;
    if (event.data?.type === "pioneer.theme") latest = event;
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
"""
    )


class PioneerTheme(rx.Fragment):
    def add_imports(self):
        return {
            "@pioneercompany/app-sdk/client": [
                ImportVar("THEME_COLOR_KEYS", install=False),
            ],
            "react": ["useContext", "useEffect"],
            "$/utils/context": "ColorModeContext",
        }

    def add_hooks(self) -> list[str]:
        return [
            """
const { setColorMode: setPioneerColorMode } = useContext(ColorModeContext);
useEffect(() => {
  let active = true;
  let unsubscribe;
  getPioneerClient()?.then((app) => {
    if (!active) return;
    if (app) {
      document.finishPioneerThemeBootstrap?.(!app.theme.current);
      unsubscribe = app.theme.subscribe(({ mode, colors }) => {
        const root = document.documentElement;
        for (const key of THEME_COLOR_KEYS) {
          root.style.setProperty(`--pioneer-${key.replaceAll("_", "-")}`, colors[key]);
        }
        root.style.colorScheme = mode;
        root.dataset.pioneerTheme = mode;
        setPioneerColorMode(mode);
        document.revealPioneerTheme?.();
      });
    } else {
      document.finishPioneerThemeBootstrap?.(false);
      document.revealPioneerTheme?.();
    }
  });
  return () => {
    active = false;
    unsubscribe?.();
  };
}, [setPioneerColorMode]);
"""
        ]

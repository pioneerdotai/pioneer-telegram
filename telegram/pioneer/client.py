import reflex as rx
from reflex.utils.imports import ImportVar


class PioneerClient(rx.Fragment):
    """Provide one shared browser connection to the Pioneer SDK."""

    def add_imports(self):
        return {"@pioneercompany/app-sdk/client": [ImportVar("connectApp", install=False)]}

    def add_custom_code(self) -> list[str]:
        return [
            """
let pioneerClient;
function getPioneerClient() {
  if (typeof window === "undefined") return null;
  return pioneerClient ??= connectApp(
    window.__pioneerAppBaseUrl || document.querySelector("base[href]")
      ? undefined
      : { baseUrl: "/" }
  ).catch((error) => {
    console.error("Could not connect to Pioneer", error.code);
    return null;
  });
}
"""
        ]

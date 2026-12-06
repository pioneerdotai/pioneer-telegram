import { connectApp, THEME_COLOR_KEYS, type AppPlacement } from "@pioneercompany/app-sdk/client";
import { useContext, useEffect } from "react";
import { getClientState, setClientState } from "$/utils/client_state";
import { ColorModeContext } from "$/utils/context";

declare global {
  interface Window {
    telegramAppView?: {
      move(placement: AppPlacement): Promise<void>;
      close(): Promise<void>;
    };
    requestTelegramDevIdentity?: (token: string) => Promise<string>;
  }
}

let client: ReturnType<typeof connectApp> | undefined;

function getPioneerClient() {
  const hasAppBase = window.__pioneerAppBaseUrl || document.querySelector("base[href]");
  return client ??= connectApp(hasAppBase ? undefined : { baseUrl: "/" });
}

async function move(placement: AppPlacement): Promise<void> {
  if (
    getClientState("telegramViewMoving") ||
    getClientState("telegramViewPlacement") === placement
  ) return;

  setClientState("telegramViewMoving", true);
  setClientState("telegramViewError", "");
  try {
    const app = await getPioneerClient();
    await app.view.setPlacement(placement);
    setClientState("telegramViewPlacement", placement);
  } catch {
    setClientState("telegramViewError", "Could not move the app in Pioneer.");
  } finally {
    setClientState("telegramViewMoving", false);
  }
}

async function close(): Promise<void> {
  setClientState("telegramViewError", "");
  try {
    const app = await getPioneerClient();
    app.view.close();
  } catch {
    setClientState("telegramViewError", "Could not close the app in Pioneer.");
  }
}

async function requestDevIdentity(token: string): Promise<string> {
  if (!window.__pioneerAppBaseUrl) return "";
  try {
    const app = await getPioneerClient();
    const url = new URL(app.url("/api/pioneer/identity"));
    url.searchParams.set("reflex_token", token);
    const response = await fetch(url, { credentials: "omit", cache: "no-store" });
    if (!response.ok) return "";
    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null || !("proof" in body)) return "";
    return typeof body.proof === "string" ? body.proof : "";
  } catch {
    return "";
  }
}

export function PioneerBrowser() {
  const { setColorMode } = useContext(ColorModeContext);

  useEffect(() => {
    window.telegramAppView = { move, close };
    window.requestTelegramDevIdentity = requestDevIdentity;

    let active = true;
    let unsubscribe: (() => void) | undefined;
    void getPioneerClient().then((app) => {
      if (!active) return;
      document.finishPioneerThemeBootstrap?.(!app.theme.current);
      unsubscribe = app.theme.subscribe(({ mode, colors }) => {
        const root = document.documentElement;
        for (const key of THEME_COLOR_KEYS) {
          root.style.setProperty(`--pioneer-${key.replaceAll("_", "-")}`, colors[key]);
        }
        root.style.colorScheme = mode;
        root.dataset.pioneerTheme = mode;
        setColorMode(mode);
        document.revealPioneerTheme?.();
      });
    }).catch((failure: unknown) => {
      if (!active) return;
      document.finishPioneerThemeBootstrap?.(false);
      document.revealPioneerTheme?.();
      console.error("Could not connect to Pioneer", failure);
    });

    return () => {
      active = false;
      unsubscribe?.();
      delete window.telegramAppView;
      delete window.requestTelegramDevIdentity;
    };
  }, [setColorMode]);

  return null;
}

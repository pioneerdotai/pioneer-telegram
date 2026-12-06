// Interfaces used from Reflex's generated modules.
declare module "$/utils/context" {
  export const ColorModeContext: import("react").Context<{
    setColorMode(mode: "light" | "dark"): void;
  }>;
}

declare module "$/utils/client_state" {
  interface ClientState {
    telegramViewMoving: boolean;
    telegramViewPlacement: import("@pioneercompany/app-sdk/client").AppPlacement;
    telegramViewError: string;
  }
  export function getClientState<K extends keyof ClientState>(name: K): ClientState[K] | undefined;
  export function setClientState<K extends keyof ClientState>(name: K, value: ClientState[K]): void;
}

import json

import reflex as rx


PLACEMENTS = (
    ("bottom", "Move app to bottom", "panel-bottom"),
    ("right", "Move app to right", "panel-right"),
    ("fullscreen", "Expand app", "maximize-2"),
)


class AppViewBridge(rx.Fragment):
    def add_custom_code(self) -> list[str]:
        return [
            """
if (typeof window !== "undefined") {
  window.telegramAppView = {
    async move(placement) {
      try {
        const app = await getPioneerClient();
        if (!app) return "";
        await app.view.setPlacement(placement);
        return placement;
      } catch {
        return "";
      }
    },
    async close() {
      try {
        const app = await getPioneerClient();
        if (!app) return false;
        app.view.close();
        return true;
      } catch {
        return false;
      }
    },
  };
}
"""
        ]


class AppViewState(rx.State):
    placement: str = "fullscreen"
    moving: bool = False
    error: str = ""

    @rx.event
    def move(self, placement: str):
        if self.moving or placement == self.placement or placement not in (
            "bottom", "right", "fullscreen",
        ):
            return
        self.moving = True
        self.error = ""
        return rx.call_script(
            f"window.telegramAppView.move({json.dumps(placement)})",
            callback=AppViewState.move_finished,
        )

    @rx.event
    def move_finished(self, placement: str):
        self.moving = False
        if placement in ("bottom", "right", "fullscreen"):
            self.placement = placement
        else:
            self.error = "Could not move the app in Pioneer."

    @rx.event
    def close_finished(self, success: bool):
        self.error = "" if success else "Could not close the app in Pioneer."


def app_view_bar() -> rx.Component:
    return rx.el.header(
        rx.hstack(
            rx.dropdown_menu.root(
                rx.dropdown_menu.trigger(
                    rx.icon_button(
                        rx.icon("ellipsis", size=16, aria_hidden="true"),
                        aria_label="App placement",
                        variant="ghost",
                        margin="0",
                        padding="var(--space-1)",
                        disabled=AppViewState.moving,
                    ),
                    as_child=True,
                ),
                rx.dropdown_menu.content(
                    *(
                        rx.dropdown_menu.item(
                            rx.icon(icon, size=12, aria_hidden="true"),
                            label,
                            rx.cond(
                                AppViewState.placement == placement,
                                rx.icon("check", size=12, margin_left="auto", aria_hidden="true"),
                            ),
                            on_select=AppViewState.move(placement),
                        )
                        for placement, label, icon in PLACEMENTS
                    ),
                    align="start",
                ),
            ),
            rx.icon_button(
                rx.icon("x", size=16, aria_hidden="true"),
                aria_label="Close app",
                variant="ghost",
                margin="0",
                padding="var(--space-1)",
                on_click=rx.call_script(
                    "window.telegramAppView.close()", callback=AppViewState.close_finished,
                ),
            ),
            spacing="1",
            align="center",
            justify="end",
            padding="var(--space-1) var(--space-2)",
            border_bottom="1px solid var(--pioneer-border, var(--gray-a5))",
        ),
        rx.cond(
            AppViewState.error != "",
            rx.callout(AppViewState.error, color_scheme="red", role="alert"),
        ),
        width="100%",
    )

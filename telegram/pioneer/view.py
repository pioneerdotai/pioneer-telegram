import json

import reflex as rx
from reflex_base.vars.function import FunctionStringVar


PLACEMENTS = (
    ("bottom", "Move app to bottom", "panel-bottom"),
    ("right", "Move app to right", "panel-right"),
    ("fullscreen", "Expand app", "maximize-2"),
)

placement = rx.client_state("fullscreen", name="telegramViewPlacement")
moving = rx.client_state(False, name="telegramViewMoving")
error = rx.client_state("", name="telegramViewError")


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
                        disabled=moving.value,
                    ),
                    as_child=True,
                ),
                rx.dropdown_menu.content(
                    *(
                        rx.dropdown_menu.item(
                            rx.icon(icon, size=12, aria_hidden="true"),
                            label,
                            rx.cond(
                                placement.value == value,
                                rx.icon("check", size=12, margin_left="auto", aria_hidden="true"),
                            ),
                            disabled=moving.value,
                            on_select=FunctionStringVar.create(
                                f"() => window.telegramAppView?.move({json.dumps(value)})"
                            ),
                        )
                        for value, label, icon in PLACEMENTS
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
                on_click=FunctionStringVar.create("() => window.telegramAppView?.close()"),
            ),
            spacing="1",
            align="center",
            justify="end",
            padding="var(--space-1) var(--space-2)",
            border_bottom="1px solid var(--pioneer-border, var(--gray-a5))",
        ),
        rx.cond(error.value != "", rx.callout(error.value, color_scheme="red", role="alert")),
        width="100%",
    )

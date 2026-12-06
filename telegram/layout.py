import reflex as rx

from telegram.pioneer.client import PioneerBrowser
from telegram.pioneer.view import app_view_bar


def layout(content: rx.Component) -> rx.Component:
    return rx.vstack(
        PioneerBrowser.create(),
        app_view_bar(),
        rx.hstack(
            rx.el.main(
                content,
                display="flex",
                flex_direction="column",
                flex="1",
                min_width="0",
                padding="var(--space-4)",
            ),
            width="100%",
            flex="1",
            align="stretch",
            spacing="0",
        ),
        width="100%",
        min_height="100dvh",
        spacing="0",
    )

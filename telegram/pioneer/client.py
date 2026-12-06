import reflex as rx


class PioneerBrowser(rx.Component):
    """Mount the browser-side SDK bridge without rendering UI."""

    library = "$/pioneer/browser"
    tag = "PioneerBrowser"

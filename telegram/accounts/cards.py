import reflex as rx

from telegram.accounts.repository import AccountRow
from telegram.accounts.state import AccountsState


def account_card(account: rx.Var[AccountRow]) -> rx.Component:
    def item(label: str, icon: str, action: str) -> rx.Component:
        return rx.context_menu.item(
            rx.icon(icon, size=16, aria_hidden="true"),
            label,
            on_select=AccountsState.account_action(account["id"], action),
            disabled=AccountsState.busy,
            color_scheme="red" if action == "delete" else None,
        )

    return rx.context_menu.root(
        rx.context_menu.trigger(
            rx.card(
                rx.flex(
                    rx.text(account["phone"], size="4", weight="bold"),
                    rx.badge(
                        account["status"],
                        radius="full",
                        color_scheme=rx.match(
                            account["status"],
                            ("Connected", "green"),
                            ("Reconnect required", "red"),
                            ("MCP disabled", "blue"),
                            "gray",
                        ),
                    ),
                    width="100%",
                    align="start",
                    justify="between",
                ),
                rx.text(
                    account["display_name"],
                    rx.cond(account["username"] != "", " / @" + account["username"], ""),
                    size="1",
                    margin_top="var(--space-4)",
                ),
                tab_index=0,
            ),
            display="grid",
        ),
        rx.context_menu.content(
            rx.cond(
                account["can_reconnect"],
                item("Reconnect", "refresh-cw", "reconnect"),
                rx.cond(~account["connected"], item("Sign in", "log-in", "sign_in")),
            ),
            rx.cond(
                account["connected"],
                rx.fragment(
                    item("Sign out", "log-out", "sign_out"),
                    rx.cond(
                        account["mcp_enabled"],
                        item("Disable for MCP", "eye-off", "disable"),
                        item("Enable for MCP", "eye", "enable"),
                    ),
                ),
            ),
            rx.context_menu.separator(),
            item("Delete account", "trash-2", "delete"),
        ),
        key=account["id"],
    )


def empty_accounts() -> rx.Component:
    return rx.vstack(
        rx.icon_button(
            rx.icon("plus", size=20, aria_hidden="true"),
            type="button",
            aria_label="Add account",
            on_click=AccountsState.set_dialog_open(True),
            variant="solid",
            radius="full",
            size="3",
            width="40px",
            height="40px",
            cursor="pointer",
            margin_bottom="var(--space-2)",
        ),
        rx.heading("No accounts connected", as_="h1", size="3"),
        rx.text(
            "Connect a Telegram account to use it in Pioneer.",
            size="2",
            color=rx.color("gray", 11),
        ),
        align="center",
        justify="center",
        text_align="center",
        spacing="2",
        width="100%",
        flex="1",
    )


def add_account_card() -> rx.Component:
    return rx.card(
        rx.el.button(
            rx.el.span(
                rx.icon("plus", size=20, aria_hidden="true"),
                display="inline-flex",
                align_items="center",
                justify_content="center",
                width="var(--space-6)",
                height="var(--space-6)",
                border_radius="50%",
                background_color="var(--accent-9)",
                color="var(--accent-contrast)",
            ),
            type="button",
            aria_label="Add account",
            on_click=AccountsState.set_dialog_open(True),
            display="flex",
            align_items="center",
            justify_content="center",
            cursor="pointer",
            width="100%",
        ),
        as_child=True,
        style={
            "&::after": {
                "border": "1px dashed var(--gray-8)",
                "box_shadow": "none",
            },
        },
    )

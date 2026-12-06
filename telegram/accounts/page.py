import reflex as rx

from telegram.accounts.cards import account_card, add_account_card, empty_accounts
from telegram.accounts.dialog import account_dialog
from telegram.accounts.state import AccountsState
from telegram.layout import layout


def index() -> rx.Component:
    return layout(
        rx.vstack(
            account_dialog(),
            rx.cond(
                AccountsState.action_error != "",
                rx.callout(
                    AccountsState.action_error, color_scheme="red", role="alert", width="100%",
                ),
            ),
            rx.cond(
                AccountsState.list_error != "",
                rx.callout(AccountsState.list_error, color_scheme="red", role="alert", width="100%"),
                rx.cond(
                    AccountsState.accounts.length() > 0,
                    rx.grid(
                        rx.foreach(AccountsState.accounts, account_card),
                        add_account_card(),
                        columns=rx.breakpoints(initial="1", sm="2", lg="4"),
                        spacing="4",
                        width="100%",
                    ),
                    empty_accounts(),
                )
            ),
            width="100%",
            flex="1",
            gap="var(--space-4)",
        )
    )

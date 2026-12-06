import reflex as rx

from telegram.accounts.state import AccountsState


def login_form(
    field: str, label: str, input_type: str, autocomplete: str, action: str
) -> rx.Component:
    return rx.form(
        rx.vstack(
            rx.vstack(
                rx.text(label, as_="label", html_for=f"telegram-{field}", size="1"),
                rx.input(
                    id=f"telegram-{field}",
                    name=field,
                    type=input_type,
                    auto_complete=autocomplete,
                **({"default_value": AccountsState.login_phone} if field == "phone" else {}),
                    required=True,
                    disabled=AccountsState.busy,
                    width="100%",
                ),
                 width="100%",
                 gap="var(--space-2)"
            ),
            rx.cond(
                AccountsState.error != "",
                rx.callout(AccountsState.error, color_scheme="red", role="alert"),
            ),
            rx.hstack(
                rx.button(
                    "Cancel",
                    type="button",
                    variant="soft",
                    disabled=AccountsState.busy,
                    on_click=AccountsState.set_dialog_open(False),
                ),
                rx.button(action, type="submit", loading=AccountsState.busy),
                justify="end",
                width="100%",
            ),
            width="100%",
            padding_top="var(--space-4)",
            gap="var(--space-4)"
        ),
        on_submit=AccountsState.submit_login,
        key=field,
    )


def account_dialog() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Connect account"),
            rx.dialog.description(
                rx.match(
                    AccountsState.stage,
                    ("code", "Enter the code Telegram sent you."),
                    ("password", "Enter your Telegram two-step verification password."),
                    "Enter your Telegram phone number with its country code.",
                ),
                margin_bottom="4",
                color=rx.color("gray", 11, alpha=True),
            ),
            rx.match(
                AccountsState.stage,
                ("code", login_form("code", "Code", "text", "one-time-code", "Verify")),
                (
                    "password",
                    login_form("password", "Password", "password", "current-password", "Connect"),
                ),
                login_form("phone", "Phone number", "tel", "tel", "Send code"),
            ),
        ),
        open=AccountsState.dialog_open,
        on_open_change=AccountsState.set_dialog_open,
    )

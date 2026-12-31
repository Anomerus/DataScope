import streamlit as st

COLORS = {
    "Dark": ("#101216", "#181c23", "#f1f3f7", "#303642", "#6c8cff"),
    "Light": ("#f5f7fb", "#ffffff", "#172339", "#d4ddea", "#365dcc"),
}


def resolve(choice):
    if choice == "Windows":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                return (
                    "Light"
                    if winreg.QueryValueEx(key, "AppsUseLightTheme")[0]
                    else "Dark"
                )
        except (ImportError, OSError):
            return "Dark"
    return choice if choice in COLORS else "Dark"


def apply_theme(choice):
    mode = resolve(choice)
    opts = [
        "backgroundColor",
        "secondaryBackgroundColor",
        "textColor",
        "borderColor",
        "primaryColor",
    ]
    for key, value in zip(["base", *opts], [mode.lower(), *COLORS[mode]], strict=True):
        if st.config.get_option("theme." + key) != value:
            st.config.set_option("theme." + key, value)
    return mode


def light():
    return st.config.get_option("theme.base") == "light"


def styled(fig):
    if light():
        fig.update_layout(
            paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", font_color="#273652"
        )
        fig.update_xaxes(gridcolor="#e1e7f2")
        fig.update_yaxes(gridcolor="#e1e7f2")
    return fig

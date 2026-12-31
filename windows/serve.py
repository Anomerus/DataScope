"""Keep the loopback server alive only while the launcher owns its input pipe."""

import _thread
import _winapi
import msvcrt
import os
import sys
import threading
import time


def watch_launcher():
    handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    while True:
        try:
            _winapi.PeekNamedPipe(handle, 0)
        except BrokenPipeError:
            break
        time.sleep(0.35)
    _thread.interrupt_main()
    time.sleep(8)
    os._exit(0)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.stdin.isatty():
        raise SystemExit("Use the DataScope desktop launcher.")
    secret = sys.stdin.readline(66).strip()
    if len(secret) != 64 or not secret.isalnum():
        raise SystemExit("Missing desktop session.")
    port = int(sys.argv[1])
    threading.Thread(target=watch_launcher, daemon=True).start()
    sys.path.insert(0, os.getcwd())

    import numpy  # noqa: F401
    import pyarrow  # noqa: F401
    import scipy.stats  # noqa: F401
    import streamlit as st
    import uvicorn
    from starlette.middleware import Middleware

    from app import desktop_workspace
    from core.desktop import DesktopSession
    from database.db import pref
    from ui.theme import apply_theme

    # The embedded runtime lives outside site-packages. Serve the bundled UI
    # assets even when Streamlit infers a development checkout from this path.
    st.config.set_option("global.developmentMode", False)
    st.config.set_option("server.address", "127.0.0.1")
    st.config.set_option("server.port", port)
    st.config.set_option("server.headless", True)
    st.config.set_option("browser.gatherUsageStats", False)
    apply_theme(pref("prefs", {}).get("theme", "Dark"))
    app = st.App(
        desktop_workspace,
        middleware=[Middleware(DesktopSession, secret=secret, port=port)],
    )
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        proxy_headers=False,
        access_log=False,
        log_level="warning",
    )

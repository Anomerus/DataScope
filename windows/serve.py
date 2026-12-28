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
    # Initialize the native numerical libraries on the main thread.
    import numpy  # noqa: F401
    import pyarrow  # noqa: F401
    import scipy.stats  # noqa: F401

    threading.Thread(target=watch_launcher, daemon=True).start()
    from streamlit.web.cli import main

    sys.argv = [
        "streamlit",
        "run",
        "app.py",
        "--global.developmentMode=false",
        "--server.headless=true",
        "--server.address=127.0.0.1",
        "--browser.serverAddress=127.0.0.1",
        "--browser.gatherUsageStats=false",
        "--server.fileWatcherType=none",
        "--server.enableCORS=true",
        "--server.enableXsrfProtection=true",
        "--server.port=" + str(int(sys.argv[1])),
    ]
    main()

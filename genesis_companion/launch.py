"""Run the local Studio and open a browser. No service installation."""
import webbrowser
from http.server import ThreadingHTTPServer
from threading import Timer
from studio import Handler

def main():
    try:
        server=ThreadingHTTPServer(("127.0.0.1",8765),Handler)
    except OSError as exc:
        raise SystemExit("Cannot start Studio on port 8765: "+str(exc)) from exc
    print("Genesis Companion Studio: http://127.0.0.1:8765 (Ctrl+C to stop)",flush=True)
    opener=Timer(0.2,lambda: webbrowser.open("http://127.0.0.1:8765"))
    opener.daemon=True
    opener.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        opener.cancel()
        server.server_close()

if __name__=="__main__":
    main()

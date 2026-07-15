import sys
import os
import threading
import time
import webview

sys.path.insert(0, os.path.dirname(__file__))

def start_server():
    import uvicorn
    from server import app
    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="error")

if __name__ == "__main__":
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()
    
    time.sleep(2)
    
    window = webview.create_window(
        "J.A.R.V.I.S.",
        "http://localhost:8080",
        width=1200,
        height=800,
        min_size=(800, 600),
        background_color="#0a0a0f"
    )
    
    webview.start(debug=False)
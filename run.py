"""
Lance le prototype en une commande : l'API (et son collecteur Digitraffic), puis l'interface.

    python run.py          puis ouvre http://localhost:8501      (Ctrl+C pour tout arrêter)
"""
import subprocess
import sys
import time

import requests

api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api:app", "--port", "8000"])
for _ in range(30):  # l'API démarre en quelques secondes
    try:
        requests.get("http://localhost:8000/status", timeout=2)
        break
    except requests.RequestException:
        time.sleep(1)
ui = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "ui.py", "--server.port", "8501"])
print("\nMaritime Watch : http://localhost:8501   (API : http://localhost:8000/docs)\n")
try:
    ui.wait()
except KeyboardInterrupt:
    pass
finally:
    ui.terminate()
    api.terminate()

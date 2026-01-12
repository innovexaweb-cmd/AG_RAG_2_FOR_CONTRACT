import subprocess
import threading
import time
import sys
import os

def run_backend():
    print("Starting FastAPI backend...")
    subprocess.run([sys.executable, "main.py"])

def run_frontend():
    print("Starting React frontend...")
    # Change to frontend directory
    os.chdir("frontend")
    # Check if node_modules exists, if not install
    if not os.path.exists("node_modules"):
        print("Installing frontend dependencies...")
        subprocess.run(["npm", "install"], shell=True)
    
    subprocess.run(["npm", "run", "dev"], shell=True)

if __name__ == "__main__":
    # Start backend in a separate thread
    backend_thread = threading.Thread(target=run_backend)
    backend_thread.daemon = True
    backend_thread.start()

    # Wait a bit for backend to initialize
    time.sleep(2)

    # Start frontend in the main thread (blocking)
    try:
        run_frontend()
    except KeyboardInterrupt:
        print("\nStopping Legal Detective...")
        sys.exit(0)

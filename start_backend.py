#!/usr/bin/env python3
"""
Start the FastAPI backend server separately.
Run this in a separate terminal window.
"""
import uvicorn

if __name__ == "__main__":
    print("Starting Legal Detective API backend...")
    print("Backend will be available at: http://localhost:8000")
    print("API docs available at: http://localhost:8000/docs")
    print("\nPress Ctrl+C to stop the server\n")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

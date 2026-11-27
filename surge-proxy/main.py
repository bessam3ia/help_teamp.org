"""
Entrypoint for Surge Buffer Proxy
"""
import uvicorn
from proxy_app import app

if __name__ == "__main__":
    uvicorn.run("proxy_app:app", host="0.0.0.0", port=8000, reload=True)

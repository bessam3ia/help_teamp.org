"""
Surge Buffer Proxy FastAPI App Entrypoint
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proxy_app import app

__all__ = ["app"]

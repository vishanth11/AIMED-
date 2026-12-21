"""Run the production Starlette app in process for Chrome tests without localhost sockets."""

import json
from pathlib import Path
import sys
import tempfile

from starlette.testclient import TestClient

from backend.app import create_app
from backend.config import get_backend_config


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        app = create_app(get_backend_config(root / "browser.db", root / "assets"))
        try:
            with TestClient(app) as client:
                for line in sys.stdin:
                    call = json.loads(line)
                    result = client.request(call["method"], call["resource"],
                                            content=call.get("body"), headers={"content-type": "application/json"})
                    print(json.dumps({"id": call["id"], "status": result.status_code,
                                      "type": result.headers.get("content-type"), "body": result.text}),
                          flush=True)
        finally:
            app.state.ctx.conn.close()


if __name__ == "__main__":
    main()

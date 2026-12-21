import json
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_BODY_BYTES = 1_048_576


class ReceiverHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/alerts":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY_BYTES:
            self.send_response(413)
            self.end_headers()
            return
        body = self.rfile.read(length)
        try:
            payload = json.loads(body)
            alerts = payload.get("alerts", [])
            print(
                json.dumps(
                    {
                        "receiver": "local",
                        "alert_count": len(alerts),
                        "statuses": sorted(
                            {alert.get("status") for alert in alerts}
                        ),
                    },
                    ensure_ascii=True,
                ),
                flush=True,
            )
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"received":true}')

    def log_message(self, _: str, *args: object) -> None:
        return


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), ReceiverHandler).serve_forever()

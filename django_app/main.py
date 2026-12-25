"""Entry point on AppSail, which tells the app the port to listen on."""
import os

from waitress import serve

from config.wsgi import application

if __name__ == "__main__":
    serve(
        application,
        host="0.0.0.0",
        port=int(os.getenv("X_ZOHO_CATALYST_LISTEN_PORT", "9000")),
        threads=16,
        # AppSail sends bodies in chunks, without Content-Length. Django reads such a
        # body as empty. Waitress collects it first and adds the length, up to this size.
        # The limit of Django is smaller, see DATA_UPLOAD_MAX_MEMORY_SIZE.
        max_request_body_size=256 * 1024,
    )

"""Run Measura as a local web application."""

from waitress import serve

from app import app


if __name__ == "__main__":
    print("Measura is running locally.")
    print("Open http://127.0.0.1:5000 in your browser.")
    print("Press Ctrl+C to stop the server.")

    serve(
        app,
        host="127.0.0.1",
        port=5000,
        threads=4,
    )
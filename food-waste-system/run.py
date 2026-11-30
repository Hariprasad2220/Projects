"""Start the Food Waste Reduction System:  python run.py"""
import os

from backend import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Food Waste Reduction System -> http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")

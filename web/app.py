"""
Flask Web 应用入口

启动方式:
    cd ai程序
    python -m quant_a_share.web.app
"""
import sys
import os

# Ensure the project root (ai程序/) is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import Flask, render_template
from .api import api_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.register_blueprint(api_bp)

    @app.route("/")
    def index():
        return render_template("index.html")

    return app


if __name__ == "__main__":
    import webbrowser

    app = create_app()
    port = 5000
    url = f"http://127.0.0.1:{port}"

    print(f"""
============================================
  A-Share Quant Backtest Web UI
  Open: {url}
============================================
""")
    webbrowser.open(url)
    app.run(host="127.0.0.1", port=port, debug=False)

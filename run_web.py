"""
启动 Web 界面

用法:
    python run_web.py              # 默认 http://127.0.0.1:5000
    python run_web.py --port 8080  # 指定端口
    python run_web.py --debug      # 调试模式
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from web.app import create_app


def main():
    parser = argparse.ArgumentParser(description="A股量化回测系统 - Web 界面")
    parser.add_argument("--port", "-p", type=int, default=5000, help="端口 (默认: 5000)")
    parser.add_argument("--host", default="127.0.0.1", help="主机 (默认: 127.0.0.1)")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    app = create_app()

    print(f"""
+--------------------------------------------------+
|   A-Share Quantitative Backtest System           |
|                                                  |
|   Address: http://{args.host}:{args.port}       |
|   Press Ctrl+C to stop                          |
+--------------------------------------------------+
    """)

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()

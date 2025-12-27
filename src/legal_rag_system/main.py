# src/legal_rag_system/main.py
import os
import subprocess
import sys


def run_ui():
    """Streamlitアプリ(UI)を起動する"""
    # app.py の絶対パスを取得
    current_dir = os.path.dirname(os.path.abspath(__file__))
    app_path = os.path.join(current_dir, "ui", "app.py")

    print(f"🚀 Launching Legal RAG System UI...\nPath: {app_path}")

    # "streamlit run ..." をサブプロセスで実行
    subprocess.run(["streamlit", "run", app_path] + sys.argv[1:])


def run_watcher():
    """Kintone監視ツールを起動する"""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    watcher_path = os.path.join(current_dir, "core", "watcher.py")

    print(f"👀 Starting Watcher...\nPath: {watcher_path}")
    subprocess.run([sys.executable, watcher_path])


if __name__ == "__main__":
    # 引数なしならUI起動、"watcher"なら監視起動
    if len(sys.argv) > 1 and sys.argv[1] == "watcher":
        run_watcher()
    else:
        run_ui()

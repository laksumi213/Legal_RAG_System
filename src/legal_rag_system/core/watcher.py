# src/legal_rag_system/core/watcher.py
import json
import os
import time

import pyperclip

# --- パス設定 (修正済み) ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
DB_FILE = os.path.join(BASE_DIR, "db", "master_data", "cases_db.json")


def main():
    # 保存先ディレクトリの存在確認
    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)

    print(f"👀 Kintone監視中... (保存先: {DB_FILE})")
    print("終了は Ctrl+C")

    last_paste = ""
    while True:
        try:
            content = pyperclip.paste()
            # JSONっぽい文字列がコピーされたら処理
            if content != last_paste and content.strip().startswith("{"):
                try:
                    data = json.loads(content)
                    # Kintoneからの転送データか確認（app_sourceタグ等を想定）
                    if data.get("app_source") == "kintone_transfer":
                        db = {}
                        if os.path.exists(DB_FILE):
                            with open(DB_FILE, "r", encoding="utf-8") as f:
                                db = json.load(f)

                        # IDをキーにして保存
                        db[str(data["id"])] = data
                        with open(DB_FILE, "w", encoding="utf-8") as f:
                            json.dump(db, f, ensure_ascii=False, indent=2)

                        print(f"✅ 受信: ID {data['id']} | {data['heir_name']} 様")
                        last_paste = content
                except json.JSONDecodeError:
                    pass
                except Exception as e:
                    print(f"Error processing data: {e}")
            time.sleep(1)
        except KeyboardInterrupt:
            break
        except Exception:
            time.sleep(1)


if __name__ == "__main__":
    main()

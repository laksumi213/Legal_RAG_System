# src/legal_rag_system/tools/coord_tool.py
import os

import streamlit as st
from pdf2image import convert_from_bytes
from streamlit_image_coordinates import streamlit_image_coordinates

# --- パス設定 ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
COORD_FILE_PATH = os.path.join(BASE_DIR, "db", "master_data", "pdf_coordinates.json")

st.set_page_config(layout="wide", page_title="座標調べツール")
st.title("📍 PDF座標取得ツール")
st.info(
    f"PDFをアップロードしてクリックすると、座標が表示されます。\n(保存用のJSONパス: {COORD_FILE_PATH})"
)

# PDFアップロード
uploaded_file = st.file_uploader("PDFをアップロード", type="pdf")

if uploaded_file:
    try:
        # 1ページ目を画像に変換
        images = convert_from_bytes(uploaded_file.read())
        img = images[0]

        st.write("▼ 記入したい箇所をクリックしてください")

        # 画像を表示してクリック座標を取得
        value = streamlit_image_coordinates(img, key="pil")

        if value:
            x = value["x"]
            y = value["y"]

            st.success("👇 以下のJSONを `pdf_coordinates.json` に追記してください")

            # コピペ用コード生成
            file_name = uploaded_file.name
            code_text = f'"{file_name}": {{\n  "field_name": {{"page": 0, "x": {x}, "y": {y}, "size": 11}}\n}}'
            st.code(code_text, language="json")

    except Exception as e:
        st.error(f"エラーが発生しました: {e}")
        st.warning(
            "※ エラーの場合: Popplerがインストールされているか確認してください。"
        )

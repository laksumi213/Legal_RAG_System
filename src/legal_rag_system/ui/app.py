# src/legal_rag_system/ui/app.py

import base64
import json
import os
import unicodedata
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from streamlit.components.v1 import html

# --- .env読み込み ---
current_dir = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# --- パス設定 ---
DB_DIR = os.path.join(BASE_DIR, "db", "chroma", "local_rag_db")
MASTER_DATA_DIR = os.path.join(BASE_DIR, "db", "master_data")
DATA_DIR = os.path.join(BASE_DIR, "data")
TEMPLATE_DIR = os.path.join(DATA_DIR, "templates")
RULE_FILE = os.path.join(MASTER_DATA_DIR, "admin_rules.txt")
CASES_FILE = os.path.join(MASTER_DATA_DIR, "cases_db.json")

os.makedirs(TEMPLATE_DIR, exist_ok=True)

# 先生ご指定のモデル候補
GOOGLE_MODEL_NAME = "models/gemini-2.5-flash-lite"

# --- UI設定 (最速表示) ---
st.set_page_config(page_title="相続業務支援RAG", page_icon="⚖️", layout="wide")

# ライブラリ
import fitz
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_ollama import ChatOllama


# --- JavaScriptフォーカス ---
def set_chat_focus():
    focus_script = """
    <script>
    function focusChatInput() {
        const textareas = parent.document.querySelectorAll('textarea[data-testid="stChatInputTextArea"]');
        if (textareas.length > 0) { textareas[0].focus(); }
    }
    setTimeout(focusChatInput, 500);
    setTimeout(focusChatInput, 1500);
    </script>
    """
    html(focus_script, height=0)


# --- ユーティリティ ---
@st.cache_resource(show_spinner=False)
def load_all_engines():
    try:
        import torch

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        embeddings = HuggingFaceEmbeddings(
            model_name="intfloat/multilingual-e5-small", model_kwargs={"device": device}
        )
        vectorstore = Chroma(persist_directory=DB_DIR, embedding_function=embeddings)
        llm_local = ChatOllama(model="llama3.2:1b", temperature=0)

        keys_str = os.getenv("GOOGLE_API_KEYS", "")
        api_keys = [k.strip() for k in keys_str.split(",") if k.strip()]
        if not api_keys:
            return None

        # 複数キー対応 & 2.5-flash-lite 使用
        llm_instances = [
            ChatGoogleGenerativeAI(
                model=GOOGLE_MODEL_NAME,
                google_api_key=k,
                temperature=0,
                convert_system_message_to_human=True,
            )
            for k in api_keys
        ]
        llm_cloud = (
            llm_instances[0].with_fallbacks(llm_instances[1:])
            if len(llm_instances) > 1
            else llm_instances[0]
        )

        return {"vs": vectorstore, "local": llm_local, "cloud": llm_cloud}
    except Exception as e:
        st.error(f"システム起動エラー: {e}")
        return None


def extract_content(file_bytes):
    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            if len(doc) == 0:
                return None
            text = doc[0].get_text().strip()
            if len(text) > 50:
                return {"type": "text", "content": text}
            pix = doc[0].get_pixmap(dpi=150)
            return {
                "type": "image",
                "content": base64.b64encode(pix.tobytes("png")).decode("utf-8"),
            }
    except:
        return None


def get_pdf_preview(file_bytes):
    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            if len(doc) > 0:
                return doc[0].get_pixmap(dpi=100).tobytes("png")
    except:
        return None


# --- メインロジック ---
def main():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "upload_stage" not in st.session_state:
        st.session_state.upload_stage = []

    with st.sidebar:
        st.header("⚖️ 相続RAGシステム")
        if os.path.exists(CASES_FILE):
            cases = json.load(open(CASES_FILE, "r", encoding="utf-8"))
            case_options = {
                k: f"{v.get('heir_name', '不明')} 様" for k, v in cases.items()
            }
            st.selectbox(
                "案件選択",
                options=list(case_options.keys()),
                format_func=lambda x: case_options[x],
            )

    st.title("⚖️ 相続業務支援アシスタント")

    if "eng" not in st.session_state:
        st.warning("⏳ AIモデル準備中 (gemini-2.5-flash)...約30秒お待ち下さい")
        res = load_all_engines()
        if res:
            st.session_state.eng = res
            st.rerun()
        return

    eng = st.session_state.eng
    tab1, tab2, tab3 = st.tabs(["💬 実務相談", "📝 書類作成", "📂 資料登録"])

    # === TAB 1: 実務相談 ===
    with tab1:
        for m in st.session_state.messages:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])

        if prompt := st.chat_input("質問を入力してください..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                msg_placeholder = st.empty()
                try:
                    docs = eng["vs"].as_retriever(search_kwargs={"k": 3}).invoke(prompt)
                    context = "\n\n".join([d.page_content for d in docs])
                    template = "あなたは行政書士法人のAI。挨拶不要。結論のみ。\n資料:{context}\n質問:{question}"
                    # クラウドモデル(2.5)で回答
                    res = (
                        ChatPromptTemplate.from_template(template)
                        | eng["cloud"]
                        | StrOutputParser()
                    ).invoke({"context": context, "question": prompt})
                    msg_placeholder.markdown(res)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": res}
                    )
                except Exception as e:
                    msg_placeholder.error(f"エラー: {e}")
            set_chat_focus()

    # === TAB 3: 資料登録 ===
    with tab3:
        st.subheader("📂 雛形・記入例の登録")
        s_norm, s_sec = st.tabs(["🟦 一般雛形", "🟥 記入例(PIIあり)"])

        with s_norm:
            files_n = st.file_uploader(
                "PDFアップロード (一般)", accept_multiple_files=True, key="up_n"
            )
            if files_n and st.button("🔍 AI解析(一般)", key="btn_n"):
                st.session_state.upload_stage = []
                for f in files_n:
                    fb = f.read()
                    cd = extract_content(fb)
                    sn = ""  # 不明時は空欄
                    try:
                        p = "書類名(銀行名_書類名)のみ。日付不要。不明なら『不明』。"
                        if cd and cd["type"] == "text":
                            sn = (
                                eng["cloud"]
                                .invoke(f"{p}\n{cd['content'][:2000]}")
                                .content
                            )
                        elif cd and cd["type"] == "image":
                            msg = HumanMessage(
                                content=[
                                    {"type": "text", "text": p},
                                    {
                                        "type": "image_url",
                                        "image_url": {
                                            "url": f"data:image/png;base64,{cd['content']}"
                                        },
                                    },
                                ]
                            )
                            sn = eng["cloud"].invoke([msg]).content
                        if "不明" in sn:
                            sn = ""
                    except:
                        sn = ""  # 429エラー時も空欄で進める
                    st.session_state.upload_stage.append(
                        {"old": f.name, "new": sn.strip(), "data": fb}
                    )
                st.rerun()

        with s_sec:
            file_s = st.file_uploader(
                "PDFアップロード (機密)", accept_multiple_files=False, key="up_s"
            )
            if file_s:
                fb_s = file_s.read()
                preview = get_pdf_preview(fb_s)
                if preview:
                    st.image(preview, caption="内容確認", width=400)
                if st.checkbox(
                    "個人情報の含まれる【記入例】であることを確認しました",
                    key="check_s",
                ):
                    if st.button("🔒 ローカル解析実行", key="btn_s"):
                        st.session_state.upload_stage = []
                        cd_s = extract_content(fb_s)
                        sn_s = ""
                        if cd_s and cd_s["type"] == "text":
                            try:
                                # 機密はローカル(Llama)で安全に
                                sn_s = (
                                    eng["local"]
                                    .invoke(
                                        f"書類名を識別。末尾に『_記入例』を付与。形式: 銀行名_書類名_記入例。\n{cd_s['content'][:2000]}"
                                    )
                                    .content
                                )
                                if "不明" in sn_s:
                                    sn_s = ""
                            except:
                                pass
                        st.session_state.upload_stage.append(
                            {"old": file_s.name, "new": sn_s.strip(), "data": fb_s}
                        )
                        st.rerun()

        # 共通保存フォーム
        if st.session_state.upload_stage:
            st.divider()
            with st.form("save"):
                configs = []
                for i, item in enumerate(st.session_state.upload_stage):
                    c1, c2 = st.columns([1, 2])
                    c1.caption(f"元: {item['old']}")
                    configs.append(
                        {
                            "name": st.text_input(
                                "保存名案 (日付は自動付与)",
                                value=item["new"],
                                key=f"f_{i}",
                            ),
                            "data": item["data"],
                        }
                    )
                if st.form_submit_button("💾 上書き保存確定"):
                    for c in configs:
                        if not c["name"]:
                            continue
                        base = unicodedata.normalize("NFC", c["name"])
                        path = os.path.join(
                            TEMPLATE_DIR,
                            f"{base}_{datetime.now().strftime('%Y%m%d')}.pdf",
                        )
                        with open(path, "wb") as f:
                            f.write(c["data"])
                        st.success(f"保存: {path}")
                    st.session_state.upload_stage = []
                    st.rerun()

    set_chat_focus()


if __name__ == "__main__":
    main()

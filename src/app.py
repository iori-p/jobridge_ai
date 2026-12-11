from flask import Flask, jsonify, render_template, request
from pathlib import Path
# FAQ検索クラス
from faq_search import FaqSearcher
# プロジェクトルート
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# テンプレートフォルダまでのパス
app = Flask(
    __name__,
    template_folder=str(PROJECT_ROOT / "templates"),
    static_folder=str(PROJECT_ROOT / "static"),
)
# データベースのパス
DB_NAME = "faq.db"
DB_PATH = PROJECT_ROOT / DB_NAME

##########################################
# 画面表示とメイン動作
##########################################
# FAQ検索インスタンス生成
searcher = FaqSearcher(db_path=DB_PATH)
# トップページ画面表示
@app.route("/")
def index():
    return render_template("index.html")
# 質問が送られてきたら
@app.post("/api/chat")
def api_chat():
    # 初期値の設定
    answer = ""
    question = ""
    matched_id = None
    score = None
    # JSON形式のリクエストを取得する
    data = request.get_json(silent=True) or {}
    # リクエストから「質問」を抽出する
    question = (data.get("question") or "").strip()
    # 空ならここで終わり 
    if not question:
        return jsonify({"error": "質問が入力されていません。"}), 400
    # 
    try:
        # 類似度を計算し、最高スコアのものを選ぶ
        matched_id, answer, score = searcher.search(question)
        # JSON形式で返す
        return jsonify({
            "answer": answer,
            "matched_id" : matched_id,
            "score": round(score, 4), 
        })
    # 
    except Exception as e:
        #例外用
        print(f"[/api/chat] 検索エラー: {e}")
        return jsonify({
            "answer" : "回答を検索できませんでした。時間をおいて再度お試しください。"
        }),500
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

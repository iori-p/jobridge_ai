from flask import Flask, jsonify, render_template, request
from pathlib import Path
import sys
# プロジェクトルートに接続
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
# 設定を読み込む
from config import DB_PATH
# 管理画面を読み込む
from src.admin_routes import admin_bp
# ベクトル化・検索クラス
from src.faq_search import FaqSearcher
# テンプレートフォルダまでのパス
app = Flask(
    __name__,
    template_folder=str(ROOT_DIR / "templates"),
    static_folder=str(ROOT_DIR / "static"),
)
# 管理画面を登録
app.register_blueprint(admin_bp)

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
    # 検索処理を実行
    try:
        # 類似度を計算し、最高スコアのものを選ぶ
        matched_id, answer, score = searcher.search(question)
        # JSON形式で返す
        return jsonify({
            "answer": answer,
            "matched_id" : matched_id,
            "score": round(score, 4), 
        })
    except Exception as e:
        #例外用
        print(f"[/api/chat] 検索エラー: {e}")
        return jsonify({
            "answer" : "回答を検索できませんでした。時間をおいて再度お試しください。"
        }),500
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

from flask import Flask, render_template, request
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
@app.route("/", methods=["GET","POST"])
def index():
    # 初期値の設定
    answer = ""
    question = ""
    matched_id = None
    score = None
    # 質問が送信されたら
    if request.method == "POST":
        # 質問を受け取る
        question = request.form.get("question", "").strip()
        # 空じゃなければ
        if question:
            # 類似度を計算し、最高スコアのものを選ぶ
            matched_id, answer, score = searcher.search(question)
            # 動作確認用
            score_text = f"{score:.4f}" if score is not None else "None"
            print(f"[DEBUG] q={question} -> id={matched_id}, score={score_text}")
        else:
            answer = "質問を入力してください。"
    return render_template(
                "index.html",
                answer=answer,
                #動作確認用
                question=question,
                matched_id=matched_id,
                score=score, 
            )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

import sqlite3
import sys
from pathlib import Path
from flask import Blueprint, render_template, request

# プロジェクトルートをパスに追加
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
# 設定を読み込む
from config import DB_PATH
# 要約生成と類似度判定を行う専用クラス
from scripts.summarizer import LlamaFaqSummarizer, SummaryResult
# ベクトル化・検索クラス
from src.faq_search import FaqSearcher
# ベクトルとノルムの計算・保存クラス
from src.embedding_builder import FaqEmbeddingBuilder
# 管理画面のオブジェクトを生成
admin_bp = Blueprint("admin", __name__)
#########################################
# データベースの読み書き専用クラス
#########################################
class FaqAdminRepository:
    # インスタンス生成時の初期化
    def __init__(self,db_path: Path = DB_PATH) -> None:
        self.db_path = db_path  # データベースのパス
    #########################################
    # データベース接続を取得する（列名アクセス）
    #########################################
    def _get_connection(self) -> sqlite3.Connection:
        # データベースに接続
        conn = sqlite3.connect(self.db_path)
        # 列名でアクセスする
        conn.row_factory = sqlite3.Row
        return conn
    #########################################
    # FAQテーブルをID昇順で全件取得する
    #########################################
    def fetch_all(self) -> list[sqlite3.Row]:
        # データベース接続（列名アクセス）
        conn = self._get_connection()
        try:
            # データを全件取得（ ベクトルとノルムを除く ）
            return conn.execute(
                "SELECT id, summary, answer FROM faqs ORDER BY id ASC"
            ).fetchall()
        finally:
            # データベースをとじる
            conn.close()
    #########################################
    # 指定したIDのFAQを1件取得する
    #########################################
    def fetch_by_id(self, faq_id: str) -> sqlite3.Row | None:
        # ID指定がなければ、ここで終わり
        if not faq_id or not faq_id.isdigit():
            return None
        # データベース接続（列名アクセス）
        conn = self._get_connection()
        try:
            # SQLを生成して、指定したIDのデータを取得する
            return conn.execute(
                "SELECT id, summary, answer FROM faqs WHERE id = ?",
                (int(faq_id),),
            ).fetchone()
        finally:
            # データベースを閉じる
            conn.close()
    #########################################
    # FAQを新規登録または更新し、対象IDを返す
    #########################################
    def save_faq(self, faq_id: str, summary: str, answer: str) -> int:
        # データベース接続
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            # 既存のIDが指定されていれば更新
            if faq_id and faq_id.isdigit():
                target_id = int(faq_id)
                cur.execute(
                    "UPDATE faqs SET summary = ?, answer = ? WHERE id = ?",
                    (summary, answer, target_id),
                )
                conn.commit()
                return target_id
            # ID指定がなければ新規登録して採番されたIDを返す
            cur.execute(
                "INSERT INTO faqs (summary, answer) VALUES (?, ?)",
                (summary, answer),
            )
            conn.commit()
            # IDを返す
            return int(cur.lastrowid)
        finally:
            # データベースを閉じる
            conn.close()

# 各クラスのインスタンスを生成
faq_repo = FaqAdminRepository(DB_PATH)
faq_searcher = FaqSearcher(db_path=DB_PATH, load_on_init=False)
faq_summarizer = LlamaFaqSummarizer(searcher=faq_searcher)
embedding_builder = FaqEmbeddingBuilder(searcher=faq_searcher)

#########################################
# 管理画面（/admin）のルーティング
#########################################
@admin_bp.route("/admin", methods=["GET", "POST"])
def admin_index():
    faq_id = ""             # 編集対象のID（新規なら空）
    question = ""           # 入力された質問
    answer = ""             # 入力された回答
    summary = ""            # 要約（手直し・表示用）
    message: str | None = None                  # 画面上部に表示するメッセージ
    summary_result: SummaryResult | None = None # 要約・スコア判定の結果
    # 「送信」が押されたら
    if request.method == "POST":

        # 値を取得して前後の空白を除去する
        faq_id = request.form.get("faq_id", "").strip()
        question = request.form.get("question", "").strip()
        answer = request.form.get("answer", "").strip()
        manual_summary = request.form.get("summary", "").strip()

        # 質問と回答が入力されていれば
        if question and answer:
            # 要約の生成と基準値チェックを行う
            summary_result = faq_summarizer.summarize_with_check(question, answer)
           
            # 結果判定（ passed = True：成功 / False：失敗 ）
            if summary_result.passed:
                # AIが新しく生成した要約で上書きする
                summary = summary_result.summary

                # 要約文と回答をDBに保存
                saved_id = faq_repo.save_faq(
                    faq_id=faq_id,
                    summary=summary,
                    answer=answer
                )
                faq_id = str(saved_id)

                # もう一度、ベクトル化とノルムの計算して保存する
                embedding_builder.build_by_ids([saved_id])
                # メモリ上の検索データも最新の状態にする
                faq_searcher.reload()
                # 結果メッセージ
                message = (
                    f"保存しました（passed={summary_result.passed} / "
                    f"試行{summary_result.attempts}回 / スコア: {summary_result.score:.4f}）"
                )

            # 失敗
            else:
                summary = manual_summary or summary_result.summary
                # 結果メッセージ
                message = (
                    f"基準スコア未満のため保存しませんでした（passed={summary_result.passed} / "
                    f"試行{summary_result.attempts}回 / スコア: {summary_result.score:.4f}）"
                )
        # 入力されていない場合
        else:
            summary = manual_summary
            message = "質問と回答を入力してください。"

    else:
        # 編集が押されたら、対象のIDを取得
        edit_id = request.args.get("edit_id", "")
        if edit_id:
            row = faq_repo.fetch_by_id(edit_id)
            if row:
                faq_id = str(row["id"])
                summary = row["summary"] or ""
                answer = row["answer"] or ""

    # 最新のFAQ一覧を取得する
    faqs = faq_repo.fetch_all()
    return render_template(
        "admin.html",   
        faqs=faqs,
        faq_id=faq_id,
        question=question,
        answer=answer,
        summary=summary,
        message=message,
        summary_result=summary_result,
    )
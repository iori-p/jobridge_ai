import json
import sqlite3
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
# 設定
from config import DB_PATH
# ベクトル化・検索クラス
from src.faq_search import FaqSearcher
# ベクトル演算を行うユーティリティクラス
from src.vector_math import VectorMath
#########################################
# ベクトルとノルムの計算して保存するクラス
#########################################
class FaqEmbeddingBuilder:
    # インスタンス生成時の初期化
    def __init__(self, searcher: FaqSearcher) -> None:
        self.searcher = searcher
    ##########################################
    # 列名があるか、なければつくる
    ##########################################
    def _ensure_column(self, conn: sqlite3.Connection) -> None:
        cur = conn.cursor()
        # テーブル情報を問い合わせる
        cur.execute("PRAGMA table_info(faqs)")
        columns = {row[1] for row in cur.fetchall()}
        # ベクトルとノルムの列がなければ追加する
        if "embedding" not in columns:
            cur.execute("ALTER TABLE faqs ADD COLUMN embedding TEXT")
        if "norm" not in columns:
            cur.execute("ALTER TABLE faqs ADD COLUMN norm REAL")
        conn.commit()
    ##########################################
    # ベクトル化とノルムの計算して保存する
    ##########################################
    def _save_rows(
        self,
        conn: sqlite3.Connection,
        rows: list[tuple[int, str, str]],
    ) -> int:
        cur = conn.cursor()
        for faq_id, summary, answer in rows:
            # 要約をベクトル化する
            vec = self.searcher.get_embedding(summary)
            # ノルムを計算する
            norm = VectorMath.calc_norm(vec)
            # データベースに上書きする（ ベクトルは「JSON形式」で保存する）
            cur.execute(
                "UPDATE faqs SET embedding = ?, norm = ? WHERE id = ?",
                (json.dumps(vec), norm, faq_id),
            )
        conn.commit()
        return len(rows)
    ##########################################
    # 指定したSQLで対象行を取得して保存する共通処理
    ##########################################
    def _build_from_query(self, sql: str, params: tuple | list = ()) -> int:
        # データベースに接続
        conn = sqlite3.connect(self.searcher.db_path)
        try:
            # 列名があるか、なければつくる
            self._ensure_column(conn)
            cur = conn.cursor()
            # データを取得
            cur.execute(sql, params)
            rows = cur.fetchall()
            # ベクトル化とノルムの計算して保存する
            return self._save_rows(conn, rows)
        finally:
            # データベースを閉じる
            conn.close()
    ##########################################
    # 指定したIDだけをベクトル化とノルムの計算して保存する
    ##########################################
    def build_by_ids(self, faq_ids: list[int]) -> int:
        # ID指定がなければ、ここで終わり
        if not faq_ids:
            return 0
        # SQLを生成
        placeholders = ",".join("?" for _ in faq_ids)
        sql = f"SELECT id, summary, answer FROM faqs WHERE id IN ({placeholders}) ORDER BY id ASC"
        # 指定したSQLで対象行を取得して保存する共通処理
        return self._build_from_query(sql, faq_ids)
    ##########################################
    # 未計算の行だけベクトル化とノルムの計算して保存する
    ##########################################
    def build_missing(self) -> int:
        # SQLを生成
        sql = (
            "SELECT id, summary, answer FROM faqs "
            "WHERE embedding IS NULL OR norm IS NULL ORDER BY id ASC"
        )
        # 指定したSQLで対象行を取得して保存する共通処理
        return self._build_from_query(sql)
    ##########################################
    # 全件ベクトル化とノルムの計算して保存する
    ##########################################
    def build_all(self) -> int:
        # SQLを生成
        sql = "SELECT id, summary, answer FROM faqs ORDER BY id ASC"
        # 指定したSQLで対象行を取得して保存する共通処理
        return self._build_from_query(sql)

if __name__ == "__main__":
    searcher = FaqSearcher(db_path=DB_PATH, load_on_init=False)
    builder = FaqEmbeddingBuilder(searcher=searcher)
    # コマンドライン引数が渡されたら
    if len(sys.argv) > 1:
        # 文字列を整数のリストに変換する
        target_ids = [int(arg) for arg in sys.argv[1:]]
        # 指定したIDだけをベクトル化して保存する
        count = builder.build_by_ids(target_ids)
        print(f"指定ID {target_ids}（{count}件）のベクトルとノルムの保存が完了しました。")
    else:
        # 全件ベクトル化とノルム計算をして保存する
        count = builder.build_all()
        print(f"全件 {count}件のベクトルとノルムの保存が完了しました。")
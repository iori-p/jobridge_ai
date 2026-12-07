
import json
import sqlite3
import sys
from pathlib import Path
import math
# プロジェクトルート
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# データベースのパス
DB_NAME = "faq.db"
DB_PATH = PROJECT_ROOT / DB_NAME
# ソースコードフォルダのパス
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
# FAQ検索クラス
from faq_search import FaqSearcher
#########################################
# データベース「embedding」「norm」の計算用クラス
#########################################
class FaqEmbeddingBuilder:
    # インスタンス生成時の初期化
    def __init__(self,searcher: FaqSearcher) -> None:
        self.searcher = searcher        
    ##########################################
    # 列名があるか、なければつくる
    ##########################################
    def _ensure_column(self,conn: sqlite3.Connection) -> None:
        cur = conn.cursor()
        # 「faqs」テーブル情報を問い合わせる
        cur.execute("PRAGMA table_info(faqs)")
        # 「列名」だけを集めて重複のないコレクションにする
        columns = {row[1] for row in cur.fetchall()}
        # 「embedding」がなければ、つくる
        if "embedding" not in columns:
            cur.execute("ALTER TABLE faqs ADD COLUMN embedding TEXT")
        # 「norm」がなければ、つくる
        if "norm" not in columns:
            cur.execute("ALTER TABLE faqs ADD COLUMN norm REAL")
        conn.commit()
    ##########################################
    # 「embedding」「norm」にベクトル化して保存する
    ##########################################
    def build_all(self) -> int:
        # データベースに接続
        conn = sqlite3.connect(self.searcher.db_path)
        try:
            # 列名があるか、なければつくる
            self._ensure_column(conn)
            cur = conn.cursor()
            # 「id」「summary」「answer」をid順で取得する
            cur.execute("SELECT id,summary,answer FROM faqs ORDER BY id ASC")
            rows = cur.fetchall()
            for faq_id, summary, answer in rows:
                target_text = f"{summary}\n{answer}"
                # AIに文章をベクトル化させる
                vec = self.searcher.get_embedding(target_text)
                # ベクトルの長さを計算する（ 各要素を2乗して足し、平方根をとる ）
                norm = math.sqrt(sum(x * x for x in vec))
                # データベースに上書きする
                cur.execute(
                    "UPDATE faqs SET embedding = ?, norm = ? WHERE id = ?",
                    # 「embedding」はJSON形式にする
                    (json.dumps(vec), norm, faq_id),
                )
            # データベースに反映
            conn.commit()
            return len(rows)
        finally:
            # データベースを閉じる
            conn.close()
if __name__ == "__main__":
    searcher = FaqSearcher(db_path=DB_PATH)
    builder = FaqEmbeddingBuilder(searcher=searcher)
    count = builder.build_all()
    print(f"{count}件のベクトルとノルムの保存が完了しました。")
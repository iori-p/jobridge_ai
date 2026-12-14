import ollama
import sqlite3
from pathlib import Path
import json
import sys
# プロジェクトルートに接続
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
# 設定を読み込む
from config import (
    SIMILARITY_THRESHOLD,   # 類似度しきい値
    EMBEDDING_MODEL,        # OLLAMA ベクトル化専用のモデル
    NO_MATCH_MESSAGE,       # しきい値未満だった場合のメッセージ
    OLLAMA_KEEP_ALIVE,      # メモリの保持時間
)
# ベクトル演算を行うユーティリティクラス
from src.vector_math import VectorMath
#########################################
# ベクトル化・検索クラス
#########################################
class FaqSearcher:
    # インスタンス生成時の初期化
    def __init__(
        self,
        db_path: Path,
        model: str = EMBEDDING_MODEL,
        threshold: float = SIMILARITY_THRESHOLD,
        no_match_message: str = NO_MATCH_MESSAGE,
        load_on_init:bool = True,
    ) -> None:
        self.db_path = db_path
        self.model = model
        self.threshold = threshold
        self.no_match_message = no_match_message
        self._faq_items: list[tuple[int, str, list[float], float]] = []
        # インスタンス生成時（True）ならデータを取得する
        if load_on_init:
            self.reload()
    # FAQデータの再読み込み
    def reload(self) -> int:
        self._faq_items = self._load_faqs_from_db()
        return len(self._faq_items)
    # FAQデータが何件あるか
    @property
    def faq_count(self) -> int:
        return len(self._faq_items)
    
    #########################################
    # 文章をベクトル化する
    #########################################
    def get_embedding(self,text: str) -> list[float]:
        res = ollama.embed(model=self.model, input=text, keep_alive=OLLAMA_KEEP_ALIVE)
        return res["embeddings"][0]
    ##########################################
    # FAQテーブルを取得する
    # 戻り値：タプル[ID,回答,ベクトル,ノルム]
    ##########################################
    def _load_faqs_from_db(self) -> list[tuple[int, str, list[float], float]]:
        # データベースに接続
        conn = sqlite3.connect(self.db_path)
        try:
            cur = conn.cursor()
            # ID順で取得する
            cur.execute("SELECT id, answer, embedding, norm FROM faqs WHERE embedding IS NOT NULL ORDER BY id ASC")
            # すべて取得する
            rows = cur.fetchall()
            # 戻り値の配列を宣言
            items: list[tuple[int, str, list[float],float]] = []
            # 配列を整える
            for faq_id, answer, emb_json,norm in rows:
                # JSON形式からリストにもどす
                vec = json.loads(emb_json)
                # 戻り値に追加
                items.append((faq_id, answer, vec, float(norm or 0.0)))
            return items
        finally:
            conn.close()
    ##########################################
    # 類似度を計算し、最高スコアのものを選ぶ
    ##########################################
    def search(self,question: str,) -> tuple[int | None, str, float]:
        # 質問文をベクトル化する
        q_vec = self.get_embedding(question)
        # 初期値を設定
        best_id: int | None = None
        best_answer: str = self.no_match_message
        best_score: float = -1.0
        for faq_id, answer, faq_vec, norm_b in self._faq_items:
            # 質問と回答のベクトルの近さを測る
            score = VectorMath.cosine_similarity_with_norm(q_vec, faq_vec, norm_b)
            # ベストスコアより大きければ、格納する
            if score > best_score:
                best_score = score
                best_id = faq_id
                best_answer = answer
        #しきい値未満なら「該当なし」
        if best_id is None or best_score < self.threshold:
            return None, self.no_match_message, best_score

        return best_id, best_answer, best_score
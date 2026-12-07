import ollama
import sqlite3
from pathlib import Path
import math
import json

# モデル名
DEFAULT_MODEL = "embeddinggemma"
# 類似度しきい値
DEFAULT_THRESHOLD = 0.35
# 該当なしメッセージ
DEFAULT_MESSAGE = (
    "ご質問に合う回答が見つかりませんでした。"
    "お手数ですが、お電話またはLINEにてお問い合わせください。"
)
class FaqSearcher:
    # インスタンス生成時の初期化
    def __init__(
        self,
        db_path: Path,
        model: str = DEFAULT_MODEL,
        threshold: float = DEFAULT_THRESHOLD,
        no_match_message: str = DEFAULT_MESSAGE,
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
    # AIに文章をベクトル化させる
    #########################################
    def get_embedding(self,text: str) -> list[float]:
        res = ollama.embed(model=self.model, input=text, keep_alive="30m")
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
    # 質問と回答のベクトルの近さを測る
    ##########################################
    @staticmethod
    def cosine_similarity_with_norm(
        vec_a: list[float],
        vec_b: list[float],
        norm_b: float,
    ) -> float:
        # 2つのベクトルの内積（ 2つの配列を前から順番にペアにして掛け算し、全部合計する ）
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        # 質問のベクトルの長さ（ 各要素を2乗して足し、平方根をとる ）
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        # ゼロの除算防止
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        # ベクトルの向きの近さ
        return dot / (norm_a * norm_b)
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
            score = self.cosine_similarity_with_norm(q_vec, faq_vec, norm_b)
            # ベストスコアより大きければ、格納する
            if score > best_score:
                best_score = score
                best_id = faq_id
                best_answer = answer
        #しきい値未満なら「該当なし」
        if best_id is None or best_score < self.threshold:
            return None, self.no_match_message, best_score

        return best_id, best_answer, best_score
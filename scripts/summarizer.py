from dataclasses import dataclass
import sys
from pathlib import Path
import ollama

# プロジェクトルートに接続
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
# 設定を読み込む
from config import (
    EMBEDDING_MODEL,        # Ollama 埋め込み専用モデル
    SUMMARY_MODEL,          # Ollama 要約専用のモデル
    MAX_SUMMARY_RETRIES,    # 最大試行回数
    MIN_SUMMARY_SCORE,      # 類似度しきい値
    OLLAMA_KEEP_ALIVE,      # メモリの保持時間
)
# ベクトル演算を行うユーティリティクラス
from src.vector_math import VectorMath
# ベクトル化・検索クラス
from src.faq_search import FaqSearcher
@dataclass
class SummaryResult:
    summary: str    # 要約文
    score: float    # 類似度
    passed: bool    # 合格フラグ（ True：合格 / False：不合格 ）
    attempts: int   # 実際に試行した回数
#########################################
# 要約生成と類似度判定を行う専用クラス
#########################################
class LlamaFaqSummarizer:
    # インスタンス生成時の初期化
    def __init__(
            self,
            searcher: FaqSearcher,
            model: str = SUMMARY_MODEL,                 # Ollama 要約専用のモデル
            min_score: float = MIN_SUMMARY_SCORE,       # 類似度しきい値
            max_retries: int = MAX_SUMMARY_RETRIES,     # 最大試行回数
    ) -> None:
        self.searcher = searcher
        self.model = model
        self.min_score = min_score
        self.max_retries = max_retries
    
    #########################################
    # 要約を生成する
    #########################################
    def generate_summary(self, question: str, answer: str) -> str:
        # プロンプト
        prompt = (
            "以下の質問と回答をもとに、よくある質問（FAQ）の検索・一覧用の簡潔な要約を作成してください。\n"
            "余計な前置きや説明文は出力せず、要約文のみを出力してください。\n\n"
            f"質問: {question}\n"
            f"回答: {answer}"
        )
        res = ollama.chat(
            model=self.model,
            messages=[{"role":"user", "content": prompt}],
            keep_alive=OLLAMA_KEEP_ALIVE
        )
        # 空白を取り除いて、要約文を返す
        return res["message"]["content"].strip()
    #########################################
    # 質問と要約の類似度スコアを算出する
    #########################################
    def calculate_score(self, question: str, summary: str) -> float:
        # 質問をベクトル化する
        q_vec = self.searcher.get_embedding(question)
        # 要約をベクトル化する
        s_vec = self.searcher.get_embedding(summary)
        # 質問と要約のベクトルの近さを測る
        return VectorMath.cosine_similarity(q_vec, s_vec)
    #########################################
    # 基準値チェック
    #########################################
    def summarize_with_check(self, question: str, answer: str) -> SummaryResult:
        latest_summary = ""     # 最新の要約
        latest_score = 0.0      # 最新の類似度
        for attempt in range(1, self.max_retries + 1):
            # 要約を生成する
            latest_summary = self.generate_summary(question, answer)
            # 類似度スコアを算出する
            latest_score = self.calculate_score(question, latest_summary)
            # しきい値 以上なら、ここで終わり
            if latest_score >= self.min_score:
                return SummaryResult (
                    summary=latest_summary,
                    score=latest_score,         
                    passed=True,                # 合格
                    attempts=attempt,
                )
        # 最大試行回数まで基準値を合格できなかった場合
        return SummaryResult (
            summary=latest_summary,
            score=latest_score,         
            passed=False,                # 不合格
            attempts=self.max_retries,  # 最大試行回数
        )
            
import sys
from pathlib import Path

# プロジェクトルート（jobridge_ai フォルダ）のパス
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# データベースファイルのパス
DB_PATH = PROJECT_ROOT / "faq.db"
# ソースコードフォルダのパス
SRC_DIR = PROJECT_ROOT / "src"

# src フォルダをインポートパスに追加する
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from faq_search import DEFAULT_THRESHOLD, FaqSearcher


#########################################
# 上位候補とスコア差を確認するテスト用検索関数
#########################################
def search_multi(
    searcher: FaqSearcher,
    question: str,
    threshold: float = DEFAULT_THRESHOLD,
    gap: float = 0.05,
    max_items: int = 2,
):
    # 質問文をベクトル化する
    q_vec = searcher.get_embedding(question)
    scored: list[tuple[float, int, str]] = []

    # 全FAQとのコサイン類似度を計算する
    for faq_id, answer, faq_vec, norm_b in searcher._faq_items:
        score = searcher.cosine_similarity_with_norm(q_vec, faq_vec, norm_b)
        scored.append((score, faq_id, answer))

    # スコアが高い順に並べる
    scored.sort(key=lambda x: x[0], reverse=True)

    # しきい値以上の候補だけを抽出する
    above = [item for item in scored if item[0] >= threshold]
    if not above:
        return [], scored[:3]

    # 1位を採用し、スコア差が gap 以内の2位以降があれば追加する
    top_score = above[0][0]
    selected = [above[0]]
    for item in above[1:max_items]:
        if top_score - item[0] <= gap:
            selected.append(item)

    return selected, scored[:3]


if __name__ == "__main__":
    searcher = FaqSearcher(db_path=DB_PATH)

    # 動作確認したい質問リスト
    test_questions = [
        "アクセス方法を教えてください",
        "アクセスを教えてください",
        "最寄り駅はどこですか？",
        "開所時間は？",
        "どのような訓練や支援を受けられますか？",
        "わっしょい",
    ]

    threshold = 0.45
    gap = 0.05

    for q in test_questions:
        selected, top3 = search_multi(searcher, q, threshold=threshold, gap=gap)
        top3_str = ", ".join([f"ID{fid}:{sc:.3f}" for sc, fid, _ in top3])
        print("=" * 60)
        print(f"質問: {q}")
        print(f"上位3件スコア: {top3_str}")
        if not selected:
            print("-> 該当なし（フォールバック案内）")
        else:
            for rank, (sc, fid, ans) in enumerate(selected, start=1):
                first_line = ans.splitlines()[0]
                print(f"-> 採用{rank} [ID {fid}, {sc:.3f}]: {first_line}")
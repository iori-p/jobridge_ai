import sqlite3
import sys
from pathlib import Path

# プロジェクトルート（jobridge_ai フォルダ）のパス
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# データベースファイルのパス
DB_PATH = PROJECT_ROOT / "faq.db"
# ソースコードフォルダのパス
SRC_DIR = PROJECT_ROOT / "src"
# スクリプトフォルダのパス
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# インポートできるようにパスを追加する
for p in (SRC_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from faq_search import DEFAULT_THRESHOLD, FaqSearcher
from embedding_builder import FaqEmbeddingBuilder


#########################################
# 次に使うID（現在の最大ID + 1）を決める
#########################################
def get_next_id(conn: sqlite3.Connection) -> int:
    cur = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM faqs")
    return int(cur.fetchone()[0])


#########################################
# 既存IDのデータ（summary, answer）を取得する
#########################################
def get_existing_faq(db_path: Path, faq_id: int) -> tuple[str, str] | None:
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT summary, answer FROM faqs WHERE id = ?",
            (faq_id,),
        ).fetchone()
        if row is None:
            return None
        return str(row[0]), str(row[1])
    finally:
        conn.close()


#########################################
# 質問文から初期下書きをつくる
#########################################
def draft_faq_from_question(question: str) -> tuple[str, str]:
    clean_q = question.strip().rstrip("？?")
    answer = (
        f"{clean_q}についての案内文をここに入力してください。\n\n"
        "ご不明な点がございましたら、お気軽にお問い合わせください。"
    )
    return clean_q, answer


#########################################
# DBに保存して、対象IDだけベクトルとノルムを更新する
#########################################
def upsert_faq_and_embed(
    summary: str,
    answer: str,
    faq_id: int | None = None,
    db_path: Path = DB_PATH,
) -> int:
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            target_id = faq_id if faq_id is not None else get_next_id(conn)
            conn.execute(
                """
                INSERT INTO faqs (id, summary, answer, embedding, norm)
                VALUES (?, ?, ?, NULL, NULL)
                ON CONFLICT(id) DO UPDATE SET
                    summary = excluded.summary,
                    answer = excluded.answer,
                    embedding = NULL,
                    norm = NULL
                """,
                (target_id, summary, answer),
            )
    finally:
        conn.close()

    # 対象IDだけベクトルとノルムを再計算する
    searcher = FaqSearcher(db_path=db_path)
    builder = FaqEmbeddingBuilder(searcher=searcher)
    builder.build_by_ids([target_id])
    return target_id


#########################################
# 対象質問に対するスコア・順位・上位候補を表示する
#########################################
def preview_similarity(
    question: str,
    target_id: int,
    db_path: Path = DB_PATH,
    threshold: float = DEFAULT_THRESHOLD,
) -> None:
    searcher = FaqSearcher(db_path=db_path)
    q_vec = searcher.get_embedding(question)

    scored: list[tuple[float, int, str]] = []
    for faq_id, answer, faq_vec, norm_b in searcher._faq_items:
        score = searcher.cosine_similarity_with_norm(q_vec, faq_vec, norm_b)
        scored.append((score, faq_id, answer))

    scored.sort(key=lambda x: x[0], reverse=True)

    target_rank = None
    target_score = None
    for idx, (sc, fid, _) in enumerate(scored, start=1):
        if fid == target_id:
            target_rank = idx
            target_score = sc
            break

    print("\n=== 類似度チェック結果 ===")
    print(f"確認した質問: {question}（しきい値: {threshold:.3f}）")
    if target_score is not None:
        mark = "OK（しきい値以上）" if target_score >= threshold else "要注意（しきい値未満）"
        print(f"対象ID {target_id}: {target_rank}位 / スコア {target_score:.3f} -> {mark}")
    else:
        print(f"対象ID {target_id}: 結果が見つかりませんでした")

    top3_str = ", ".join([f"ID{fid}:{sc:.3f}" for sc, fid, _ in scored[:3]])
    print(f"全体の上位3件: {top3_str}")


#########################################
# 複数行テキストを入力する（最後の行が「END」で終了）
#########################################
def read_multiline_until_end() -> list[str]:
    lines: list[str] = []
    while True:
        line = input()
        if line.strip() == "END":
            break
        lines.append(line)
    return lines


#########################################
# 対話形式で作成・保存・類似度確認・再修正を行う
#########################################
if __name__ == "__main__":
    print("=== FAQ作成・DB保存・単件ベクトル更新・類似度確認 ===")

    while True:
        question = input("\nヒットさせたい質問（空Enterで終了）: ").strip()
        if not question:
            print("完了しました！")
            break

        id_input = input("上書きするID（新規なら空Enter）: ").strip()
        target_id = int(id_input) if id_input else None

        existing = get_existing_faq(DB_PATH, target_id) if target_id is not None else None
        if existing is not None:
            current_summary, current_answer = existing
        else:
            current_summary, current_answer = draft_faq_from_question(question)

        should_continue_outer = False

        while True:
            print("\n--- 現在の summary ---")
            print(current_summary)
            user_summary = input("summary を変更する場合は入力（そのままなら空Enter）: ").strip()
            if user_summary:
                current_summary = user_summary

            print("\n--- 現在の answer ---")
            print(current_answer)
            print("answer を書き換える場合は入力し、最後に「END」とだけ打ってEnter（そのままなら最初の行で「END」だけ入力）:")
            custom_lines = read_multiline_until_end()
            if custom_lines:
                current_answer = "\n".join(custom_lines)

            saved_id = upsert_faq_and_embed(
                summary=current_summary,
                answer=current_answer,
                faq_id=target_id,
                db_path=DB_PATH,
            )
            target_id = saved_id
            print(f"\nID {saved_id} の保存とベクトル更新が完了しました。")

            preview_similarity(question=question, target_id=saved_id, db_path=DB_PATH)

            next_action = input(
                "\n次はどうしますか？ (y: このIDを微調整 / n: 別のID・質問へ / Enterで終了): "
            ).strip().lower()

            if next_action == "y":
                continue
            elif next_action == "n":
                should_continue_outer = True
                break
            else:
                should_continue_outer = False
                break

        if not should_continue_outer:
            print("完了しました！")
            break
# jobridge_ai
梅田の就労移行支援ジョブリッジ
[https://jobridge.info/](https://jobridge.info/)
サイト内に実装を想定したQ&Aチャットアプリです。
※本リポジトリはソースコードおよび設計構成の閲覧用として公開しています。
ローカル環境で動作するAIモデル（LLM・Embedding）およびデータファイルは除外しています。

## 概要
ユーザーが入力した質問に対し、データベースから関連度の高い回答を提示するWebシステムです。

## 使用技術
- **バックエンド:** Python / Flask
- **データベース:** SQLite
- **検索・AI処理:** Ollama / Embeddingモデルを用いたコサイン類似度検索
- **フロントエンド:** HTML / CSS

## ディレクトリ構成
```text
jobridge_ai/
├── src/
│   ├── app.py              # Flask本体（画面表示・リクエスト受付）
│   └── faq_search.py       # FAQ検索処理（類似度計算・回答抽出）
├── scripts/
│   └── save_embeddings.py  # 事前計算処理（FAQデータのベクトル化・DB保存）
├── templates/              # HTMLテンプレート
├── static/                 # CSS
└── README.md               # 本ドキュメント

## 工夫した点

**責務の分離:** Web画面・ルーティング（`src/app.py`）、検索ロジック（`src/faq_search.py`）、事前ベクトル化（`scripts/save_embeddings.py`）を分け、修正や機能追加をしやすくしています。
**事前ベクトル化による処理効率化:** FAQのベクトルを事前に保存しておくことで、質問ごとの計算負荷を抑える構成にしています。

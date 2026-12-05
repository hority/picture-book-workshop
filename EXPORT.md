# 公開版のファイル範囲

| 元のパス | 公開版に含めたもの |
|---|---|
| `LICENSE` | MIT ライセンスと原著作権表示（無変更） |
| `src/server/services/story_service.py` | 構造化生成と応答検証（無変更） |
| `src/server/services/picturebook_prompts.py` | 物語・画像プロンプト（無変更） |
| `src/server/services/ai_media.py` | OpenAI のメディアクライアント（無変更。公開版には画像生成のみ接続）|
| `src/server/print_service.py` | PDF 組版。DB 読み出しを削除して引数化し、セッションと同梱フォントの依存を除去 |

それ以外は公開版の追加ファイルです。元の DB、参加者アカウント、QR ログイン・共有、登録画像、動画、レビュー・同意記録、管理ルート、実際のイベント情報、運用スクリプト、デプロイ設定、過去のコミットは含みません。

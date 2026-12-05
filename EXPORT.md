# 公開版のファイル範囲

| 元のパス | 公開版に含めたもの |
|---|---|
| `LICENSE` | MIT ライセンスと原著作権表示（無変更） |
| `src/server/services/story_service.py` | 構造化生成と応答検証（無変更） |
| `src/server/services/picturebook_prompts.py` | 物語・画像プロンプト（無変更） |
| `src/server/services/ai_media.py` | OpenAI のメディアクライアント（無変更。公開版には画像生成のみ接続）|
| `src/server/print_service.py` | PDF 組版。DB 読み出しを削除して引数化し、セッションと同梱フォントの依存を除去 |

それ以外は公開版の追加ファイルです。元の DB、参加者アカウント、QR ログイン・共有、登録画像、動画、レビュー・同意記録、管理ルート、実際のイベント情報、運用スクリプト、デプロイ設定、過去のコミットは含みません。

## React 編集画面

元アプリの先端の `src/client/ts/` から、`components/{newbookform,titleEditModal,storyEditor,imageGenerationModal}.tsx`、`states/{pictureBooksState,viewState,recoilKeys,languageState}.ts` と `i18n.ts` を `client/src/` に抽出しています。最も単純な本文エディターを選び、キーボード操作・文字数制限を追加。運用用の管理・利用者・チャット状態は外しています。描画・製本に不要なアセットは同梱していません。

`client/src/index.tsx` は公開版の起動口、`client/src/services/pictureBookService.ts` は公開版の API アダプターです。元のアプリ起動口・メイン画面・管理／ログイン・画像一覧／アップロード・QR・読み上げ連携・動画は持ち込みません。絵本・文章・絵は編集中にブラウザのメモリだけに保持します。

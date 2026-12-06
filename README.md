# えほんづくりナビゲーター

子ども向け絵本づくりワークショップで使用した React / Flask アプリの公開用スナップショットです。元の編集 UI、アカウントとワークショップ QR、参加者による利用同意、AI 生成、PDF・動画の機能を残し、環境固有の値と実際の参加者データは含めていません。

## 構成

IX-Party の絵本制作ワークショップで運用しているアプリから切り出した公開版です。参加者はワークショップ QR で入場し、利用同意の登録後に絵本を編集します。管理者はアカウント・開催期間・生成モデルなどを管理します。

ブラウザーの React 18 / TypeScript UI を webpack でビルドし、Flask が静的ファイルと JSON API を配信します。SQLAlchemy / Alembic で SQLite のデータとスキーマを管理し、AI 呼び出しはサーバー側のアダプターを経由します。PDF は ReportLab、動画は ffmpeg を使います。

```text
src/client/          React / TypeScript / CSS と webpack 設定
src/server/          Flask API・テンプレート・モデル・AI サービス
src/migrations/      Alembic マイグレーション
src/tests/           既存の Python テスト
src/manage.py        DB 初期化・アカウント管理 CLI
config/ai.yaml       外部モデルとプロバイダーの設定
scripts/            通信を遮断するオフラインテスト実行器
```

公開版と実運用版の差分は [EXPORT.md](EXPORT.md) を参照してください。実データや運用用デプロイ設定は含みません。

## ローカル起動

Python 3.11 以降、Node.js 22 以降、ffmpeg（動画出力のみ）が必要です。

```sh
git clone https://github.com/hority/picture-book-workshop.git
cd picture-book-workshop/src
sh setup.sh
# src/.env の SECRET_KEY に、端末で生成したランダムな値を設定する
.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))'
.venv/bin/python manage.py init-db
.venv/bin/python run_dev.py
```

`setup.sh` は Python 仮想環境の作成、Python 依存関係の導入、`src/client` での `npm ci` と本番ビルド、`.env` の初回コピーを行います。管理者パスワードは12文字以上を入力してください。

`http://127.0.0.1:5000` を開き、`admin` と初期化時に端末入力した管理者パスワードでログインします。初期化は空 DB 専用で既存データを削除しません。追加の個別アカウントは `manage.py create-users --user-count N` で作れます。出力される個別パスワードは安全に扱い、ログやリポジトリに保存しないでください。

API キーが空でも DB 初期化、ログイン、通常の編集・保存は利用できます。AI による文章・画像・音声生成には外部 API が必要です。OpenAI / Groq / Stability AI の設定は `.env.example` と `config/ai.yaml` を参照してください。動画はローカルの ffmpeg に加え、素材の生成時には外部 API を使います。

AI と画像・音声は元の API アダプターを実行します。必要なサービスキーだけを `src/.env` に設定してください。キーを設定すると入力や画像が選んだサービスに送られ、料金が発生することがあります。公開データを使う場合も本人の同意と組織の運用ルールを確認してください。

## 運用設定

- `src/.env.example` の項目を参照してください。SQLite が既定です。PostgreSQL を使う場合は対応ドライバーを別途導入し、自分の `DATABASE_URL` を設定します。
- 文字・画像・音声の既定値は `config/ai.yaml` にあり、キーは環境変数で渡します。モデルの利用可否はサービス側の権限に依存します。
- PDF の日本語フォントは同梱していません。必要なら `PDF_FONT_PATH` に利用許諾済みの TTF を指定してください。未指定時は ReportLab の日本語 CID フォントを使います。
- 動画には ffmpeg と日本語フォントを用意し、必要に応じて `FONTS_DIR` と `SUBTITLE_FONT_NAME` を設定してください。
- ローカル用サーバーはループバックのみ、デバッガーなしで起動します。ネットに公開する運用は別途 TLS、アクセス制御、データ保存と監査、外部 API 予算制限を設計してください。定期的なログや DB の持ち込みは不要です。

## テスト

```sh
cd src
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python ../scripts/run_offline_tests.py
(cd client && npm run build:prod)
```

オフラインテストは一時 DB と通信を止めた Python 環境で動きます。MIT ライセンスは `LICENSE` を参照してください。

GitHub Actions の [Build and offline tests](https://github.com/hority/picture-book-workshop/actions/workflows/verify.yml) でも本番ビルドと同じオフラインテストを実行します。API キーは不要です。

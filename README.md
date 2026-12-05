# えほんづくりナビゲーター

子ども向け絵本づくりワークショップで使用した React / Flask アプリの公開用スナップショットです。元の編集 UI、アカウントとワークショップ QR、参加者による利用同意、AI 生成、PDF・動画の機能を残し、環境固有の値と実際の参加者データは含めていません。

## ローカル起動

Python 3.11 以降、Node.js 22 以降、ffmpeg（動画出力のみ）が必要です。

```sh
cd src
sh setup.sh
# src/.env の SECRET_KEY に、端末で生成したランダムな値を設定する
.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))'
.venv/bin/python manage.py init-db
.venv/bin/python run_dev.py
```

`http://127.0.0.1:5000` を開き、`admin` と初期化時に端末入力した管理者パスワードでログインします。初期化は空 DB 専用で既存データを削除しません。追加の個別アカウントは `manage.py create-users --user-count N` で作れます。出力される個別パスワードは安全に扱い、ログやリポジトリに保存しないでください。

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

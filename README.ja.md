# DD Monitor

[繁體中文](README.md) | **日本語** | [English](README.en.md)

Eventernote をすっきり見るための Web アプリです。参加予定のイベントと、フォロー中の声優・アーティストの今後のイベントを一画面で確認できます。Eventernote の ID を入力するだけで使え、アカウントを作成すると複数の端末で同期できます。

    スマホ ─HTTPS:8443→ Tailscale Funnel → 127.0.0.1:8070 → コンテナ ─共有キャッシュ／順番待ち→ Eventernote
                                                              └ ./data（アカウント、リスト、キャッシュ）

画面は繁体字中国語・日本語・英語に対応しています。ブラウザの言語に合わせて自動で選ばれ、右上から切り替えることもできます。

## デプロイ

Docker（Compose を含む）と、Funnel を有効にした Tailscale が必要です。
    cp .env.example .env   # DD_PUBLIC_URL を自分の URL に変更

    mkdir -p data && sudo chown 1000:1000 data   # コンテナは UID 1000 でデータを書き込みます
    docker compose up -d
    sudo tailscale funnel --bg --https=8443 8070
    docker compose exec dd-monitor python server.py link admin   # 管理者のパスワードを設定するリンクを発行

- 一般の利用者：ページを開いて Eventernote の ID を入力すると、ゲストとして使えます。あとからリストを残したままアカウントを作成できます
- 招待アカウント（任意）：取得枠が一般の利用者とは別になります。admin でログインし、「設定・フォロー」→「招待リンクを作成」から発行します
- 利用者がパスワードを忘れた場合：同じ画面の「パスワード再設定」でリンクを発行し、本人に送ります
- 管理者がパスワードを忘れた場合：上記の `link admin` をもう一度実行します
- バージョンの更新：`git pull && docker compose pull && docker compose up -d`
- 自分で変更したコードを使う場合：`docker compose up -d --build`
- ログの確認：`docker compose logs -f`
- 外部公開の停止：`sudo tailscale funnel --https=8443 off`（`reset` はほかのサービスの公開も止めてしまうため、使わないでください）
- バックアップ：`data/dd.sqlite3`（`data/config.json` は旧シングルユーザー版のデータで、初回起動時にのみ取り込まれます）

## アクセス制限

| 対象 | 制限 | 設定場所 |
|---|---|---|
| Eventernote へのアクセス | 全体で毎秒1回、1日5000回まで | `eventernote.py` |
| キャッシュ | 全利用者で共有し、3時間有効。「更新」を押しても、取得から10分以内のデータは再取得しません。お気に入りは1分間で、「更新」を押すとすぐに反映されます | `eventernote.py` |
| 利用者ごとの取得枠 | 連続150回、以降は10秒に1回。同時待機は4件まで（全体で30件） | `eventernote.py` |
| Eventernote が 403／429／503 を返したとき、または失敗が続いたとき | 取得を自動で一時停止。失敗が続くほど長くなり（最長1時間）、その間は以前のデータを表示 | `eventernote.py` |
| ゲストと自己登録アカウントの合計 | 連続300回、以降は43秒に1回（1日約2000回）。同時待機は20件まで | `eventernote.py` |
| ゲスト | 取得枠は IP 単位。作成は IP ごとに10件まで、以降は10分に1件。90日間アクセスがなければ削除 | `server.py`、`store.py` |
| IP ごと | 連続300回、以降は毎秒4回。ログインは10回、以降は1分に1回 | `server.py` |
| アカウントごと | 連続200回、以降は毎秒2回。フォローは100組まで | `server.py` |
| 全体 | 同時接続64件。招待30件、自己登録200件、ゲスト2000件まで。コンテナは 1 CPU、256 MB | `server.py`、`compose.yaml` |

回数はメモリ上で数えているため、再起動するとリセットされます。Eventernote の仕様変更でデータを読み取れなくなった場合は、`eventernote.py` の解析処理を修正してください。

## 翻訳

画面の文言とエラーメッセージはすべて `static/i18n.js` にあり、各項目は繁体字中国語、日本語、英語の順に並んでいます。サーバーはエラーコードだけを返し、`e_<コード>` の文言が表示されます。

## 開発とリリース

コミットメッセージは [Conventional Commits](https://www.conventionalcommits.org/ja/) に従ってください。最初に `npm install` を実行すると（Node.js 26.13 以上が必要）、以降はコミットのたびに形式が自動でチェックされます。`main` に push すると、GitHub Actions 上の semantic-release がバージョンを決定し、タグと GitHub Release を作成します。新しいバージョンが出ると、Docker イメージ（amd64、arm64）も自動でビルドされ、`latest`、`1`、`1.1`、`1.1.0` のようなタグで `ghcr.io/l-law1iet/dd-monitor` に公開されます。

| コミット | リリース |
|---|---|
| `fix: ...` | パッチ (1.0.0 → 1.0.1) |
| `feat: ...` | マイナー (1.0.0 → 1.1.0) |
| `feat!: ...` / `BREAKING CHANGE:` | メジャー (1.0.0 → 2.0.0) |
| `docs:` `chore:` `ci:` `refactor:` `test:` … | なし |

## ライセンス

[MIT](LICENSE)

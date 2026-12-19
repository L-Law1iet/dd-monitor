# DD Monitor

[繁體中文](README.md) | **日本語** | [English](README.en.md)

[Eventernote](https://www.eventernote.com/) をすっきり見るための Web アプリです。参加予定のイベントと、フォロー中の声優・アーティストの今後のイベントを一画面で確認できます。自分でホストして、友だちと一緒に使えます。

## 機能

- **4つのタブ**：参加予定・フォロー中・参加実績・統計をそれぞれ別のページに分けています。URL に今のタブが残ります（`#mine`、`#feed`、`#history`、`#stats`）。
- **参加予定のイベント**：Eventernote で参加登録した今後のイベントを、残り日数、開場・開演時間、会場とあわせて表示します。年または月で絞り込めます。
- **フォロー中の出演イベント**：フォロー中の出演者のイベントを一本のタイムラインにまとめます。出演者・年・月・キーワードで絞り込めるほか、参加登録済みのイベントや同じ日の予定も表示します。
- **お気に入りの同期**：Eventernote のお気に入りの追加・削除は自動で反映されます。このサイトで検索して、ほかの出演者をフォローすることもできます。
- **参加実績**：参加したイベントの一覧です。最初は今年の分を表示し、すべて・年・年月に切り替えられます。
- **統計**：参加数・会場数・チケット代合計などの概要と、フォロー中の出演者ごとの参加回数、会場トップ10、出演者ごとのチケット代のランキングを表示します。年・月で絞り込めます。
- **チケット記録**：アカウントでログインすると、参加予定・参加実績のイベントに座席・チケット代・メモを記録できます。統計ページにはチケット代の合計と出演者ごとの内訳を表示し、CSV でダウンロードすることもできます。
- **登録不要**：Eventernote の ID を入力するだけで使えます。ほかの端末でも使いたくなったら、アカウントを作成するか Google でログインできます。
- **3言語対応**：繁体字中国語・日本語・英語。ブラウザの言語に合わせて自動で選ばれ、手動でも切り替えられます。

データは Eventernote の公開ページから取得するため、Eventernote のパスワードは不要です。このサイトは閲覧専用で、参加登録は Eventernote で行ってください。

## 構成

    ブラウザ ─HTTPS→ リバースプロキシ（例：Tailscale Funnel）→ 127.0.0.1:8070 → コンテナ ─共有キャッシュ／順番待ち→ Eventernote
                                                                             └ ./data（アカウント、リスト、キャッシュ、設定）

Python の標準ライブラリだけで動き、データは SQLite に保存します。

## インストール

Docker（Compose を含む）と、HTTPS を提供するリバースプロキシが必要です。以下は [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) を使う例です。

```sh
git clone https://github.com/L-Law1iet/dd-monitor.git
cd dd-monitor
cp .env.example .env                          # DD_PUBLIC_URL を公開 URL に変更
mkdir -p data && sudo chown 1000:1000 data    # コンテナは UID 1000 でデータを書き込みます
docker compose up -d
sudo tailscale funnel --bg --https=8443 8070
docker compose exec dd-monitor python server.py link admin   # 管理者のパスワードを設定するリンクを発行
```

リンクを開いてパスワードを設定すると、`admin` でログインできます。

### Google ログイン（任意）

設定しなければ Google ログインのボタンは表示されず、ほかの機能はそのまま使えます。

1. [Google Cloud Console](https://console.cloud.google.com/) でプロジェクトを作成し、「Google Auth Platform」を開きます。
2. 「ブランディング」にアプリ名とサポートメールを入力します。「対象」で「外部」を選び、「アプリを公開」で本番環境にします。ログインに必要な `openid` と `email` だけを使うため、Google の審査は不要です。「テスト」のままだと、テストユーザーに追加した人しかログインできません。
3. 「クライアント」→「クライアントを作成」で種類に「ウェブ アプリケーション」を選び、「承認済みのリダイレクト URI」に `DD_PUBLIC_URL` + `/auth/google/callback`（例：`https://your-machine.your-tailnet.ts.net:8443/auth/google/callback`）を入力します。
4. クライアント ID とシークレットを `.env` の `DD_GOOGLE_CLIENT_ID`、`DD_GOOGLE_CLIENT_SECRET` に入力し、`docker compose up -d` を実行します。

このサイトが受け取るのは Google アカウントの識別子とメールアドレスだけで、メールアドレスは本人の設定画面にのみ表示されます。

## 日常の運用

| 作業 | コマンド・操作 |
|---|---|
| 最新版に更新 | `git pull && docker compose pull && docker compose up -d` |
| 自分で変更したコードを使う | `docker compose up -d --build` |
| ログの確認 | `docker compose logs -f` |
| 友だちを招待 | admin でログイン →「設定・フォロー」→「招待リンクを作成」 |
| 利用者がパスワードを忘れた | 同じ画面の「パスワード再設定」でリンクを発行し、本人に送る |
| 管理者がパスワードを忘れた | `docker compose exec dd-monitor python server.py link admin` |
| バックアップ | `data/dd.sqlite3` をコピー（アカウント・リスト・チケット記録はすべてこの中。`data/cache/` は不要） |
| 外部公開の停止 | `sudo tailscale funnel --https=8443 off`（`reset` はほかのサービスの公開も止めるため使わない） |

## アカウント

| 種類 | 作り方 | 説明 |
|---|---|---|
| ゲスト | Eventernote の ID を入力 | その端末でのみ使えます。長期間使わないと削除されます |
| 自己登録 | ゲストが「アカウントを作成」 | 今のリストを残したまま、複数の端末でログインできます |
| Google | 「Google でログイン」を押す | 自己登録の枠に含まれます。ゲストが Google でログインすると今のリストを引き継ぎます。既存のアカウントは「設定・フォロー」で Google と連携できます |
| 招待 | 管理者の招待リンク | 取得枠がゲスト・自己登録とは別なので、ほかの利用者が使い切っても影響を受けません |
| 管理者 | 初回起動時に作成 | 招待、パスワード再設定、アカウント削除、取得状況の確認ができます |

チケット記録はゲストでは使えません。いずれかのアカウントでログインすると使えます。

## アクセス制限の設定

アクセス制限の値はすべて [`config.default.toml`](config.default.toml) にあり、項目ごとに説明があります。このファイルは直接編集せず、変更したい項目だけを `data/config.toml` に書いてください。例：

```toml
[eventernote]
daily_max = 2000                            # Eventernote への問い合わせは1日2000回まで

[requests]
per_ip = { burst = 100, every = 0.5 }       # IP ごとに連続100回、以降は0.5秒に1回
```

変更後は `docker compose restart` を実行します。名前の間違いや不正な値があるとサーバーは起動せず、理由をログに出力します。`docker compose logs` で確認してください。

| セクション | 内容 |
|---|---|
| `[eventernote]` | Eventernote へのアクセス：間隔、1日の上限、待機数の上限、利用者ごと・ゲスト全体の取得枠 |
| `[cache]` | 全員で共有するキャッシュの有効期間と、「更新」を押しても再取得しない期間 |
| `[requests]` | このサイトへのアクセス：接続数、IP・アカウントごとの頻度、ログインとゲスト作成の回数 |
| `[accounts]` | 種類ごとのアカウント数の上限、フォロー数の上限、ゲストの保存日数、アカウントごとのチケット記録の上限 |

次の保護は固定で、設定ファイルにはありません。

- Eventernote が 403・429・503 を返したときや失敗が続いたときは、取得を自動で一時停止します。失敗が続くほど長くなり（最長1時間）、その間は以前のデータを表示します。
- 回数はメモリ上で数えているため、再起動するとリセットされます。
- コンテナの CPU とメモリの上限は `compose.yaml` にあります。

## トラブルシューティング

- **Eventernote のデータを取得できない**：Eventernote の仕様が変わった可能性があります。`eventernote.py` の解析処理を修正してください。
- **Eventernote でお気に入りを変えたのに反映されない**：「更新」を押してください。普通にページを開いた場合は、最大1分遅れます。

## 翻訳

画面の文言とエラーメッセージはすべて [`static/i18n.js`](static/i18n.js) にあり、各項目は繁体字中国語、日本語、英語の順に並んでいます。サーバーはエラーコードだけを返し、`e_<コード>` の文言が表示されます。

## 開発とリリース

コミットメッセージは [Conventional Commits](https://www.conventionalcommits.org/ja/) に従ってください。最初に `npm install` を実行すると（Node.js 26.13 以上が必要）、以降はコミットのたびに形式が自動でチェックされます。

`main` に push すると、GitHub Actions がコミットの形式と構文をチェックし、semantic-release がバージョンを決めてタグと GitHub Release を作成します。新しいバージョンが出ると、Docker イメージ（amd64、arm64）もビルドされ、`latest`、`1`、`1.3`、`1.3.0` のようなタグで `ghcr.io/l-law1iet/dd-monitor` に公開されます。

| コミット | バージョン |
|---|---|
| `fix: ...` | 1.0.0 → 1.0.1 |
| `feat: ...` | 1.0.0 → 1.1.0 |
| `feat!: ...` または本文に `BREAKING CHANGE:` | 1.0.0 → 2.0.0 |
| `docs:`、`chore:`、`ci:`、`refactor:`、`test:` など | リリースなし |

## ライセンス

[MIT](LICENSE)

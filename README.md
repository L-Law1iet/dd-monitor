# DD Monitor

**繁體中文** | [日本語](README.ja.md) | [English](README.en.md)

Eventernote 的簡潔檢視介面：我的活動＋關注的聲優／歌手近期活動。輸入 Eventernote ID 即可使用，也可以建立帳號跨裝置同步。

    手機 ─HTTPS:8443→ Tailscale Funnel → 127.0.0.1:8070 → 容器 ─共用快取／排隊→ Eventernote
                                                            └ ./data（帳號、清單、快取）

介面支援繁體中文、日文和英文，依瀏覽器語言自動選擇，也可以在右上角切換。

## 部署

需要 Docker（含 Compose）和已啟用 Funnel 的 Tailscale。
    cp .env.example .env   # 把 DD_PUBLIC_URL 改成你自己的網址

    mkdir -p data && sudo chown 1000:1000 data   # 容器以 UID 1000 寫入資料
    docker compose up -d
    sudo tailscale funnel --bg --https=8443 8070
    docker compose exec dd-monitor python server.py link admin   # 取得管理員設定密碼的連結

- 一般使用者：開網頁輸入 Eventernote ID 即成為訪客，之後可自行建立帳號並保留清單
- 受邀帳號（選用）：查詢額度與陌生人分開。以 admin 登入 →「設定與關注」→「產生邀請連結」
- 朋友忘記密碼：同一處按「重設密碼」，把連結傳給對方
- 管理員忘記密碼：重新執行上面的 `link admin`
- 更新版本：`git pull && docker compose pull && docker compose up -d`
- 使用自己修改的程式：`docker compose up -d --build`
- 看紀錄：`docker compose logs -f`
- 停止對外：`sudo tailscale funnel --https=8443 off`（不要用 `reset`，會連其他服務一起關掉）
- 備份：`data/dd.sqlite3`（`data/config.json` 是單人版舊資料，只在第一次啟動時匯入）

## 流量控管

| 位置 | 限制 | 設定處 |
|---|---|---|
| 對 Eventernote | 全站每秒 1 次、每日 5000 次 | `eventernote.py` |
| 快取 | 全站共用 3 小時；「重新整理」最快 10 分鐘更新一次；お気に入り快取 1 分鐘，按「重新整理」時立即更新 | `eventernote.py` |
| 每人對外額度 | 連續 150 次，之後每 10 秒 1 次；最多同時排隊 4 個（全站 30） | `eventernote.py` |
| Eventernote 回 403／429／503 或連續失敗 | 自動暫停，失敗越多停越久（最長 1 小時），期間顯示舊資料 | `eventernote.py` |
| 訪客＋自行註冊者合計 | 連續 300 次，之後每 43 秒 1 次（約每日 2000 次）；最多同時排隊 20 個 | `eventernote.py` |
| 訪客 | 對外額度按 IP 計算；每個 IP 可建立 10 個，之後每 10 分鐘 1 個；90 天未使用即刪除 | `server.py`、`store.py` |
| 每個 IP | 連續 300 次，之後每秒 4 次；登入 10 次後每分鐘 1 次 | `server.py` |
| 每個帳號 | 連續 200 次，之後每秒 2 次；最多關注 100 位 | `server.py` |
| 全站 | 64 條連線；受邀 30、自行註冊 200、訪客 2000 個；容器 1 CPU、256 MB | `server.py`、`compose.yaml` |

計數存在記憶體，重啟後歸零。若 Eventernote 改版導致讀不到資料，需修改 `eventernote.py` 的解析規則。

## 翻譯

所有介面文字和錯誤訊息都在 `static/i18n.js`，每項依序為繁中、日文、英文。伺服器只回傳錯誤代碼，對應其中的 `e_<代碼>`。

## 開發與發版

Commit message 須符合 [Conventional Commits](https://www.conventionalcommits.org/)。先執行一次 `npm install`（需要 Node.js 26.13 以上），之後每次 commit 都會自動檢查格式。推送到 `main` 後，GitHub Actions 會用 semantic-release 決定版本號，並建立 tag 和 GitHub Release。有新版本時，也會自動建置 Docker image（amd64、arm64）並推送到 `ghcr.io/l-law1iet/dd-monitor`，標籤為 `latest`、`1`、`1.1`、`1.1.0` 這類格式。

| Commit | 發版 |
|---|---|
| `fix: ...` | 修訂版 (1.0.0 → 1.0.1) |
| `feat: ...` | 次版本 (1.0.0 → 1.1.0) |
| `feat!: ...` / `BREAKING CHANGE:` | 主版本 (1.0.0 → 2.0.0) |
| `docs:` `chore:` `ci:` `refactor:` `test:` … | 不發版 |

## 授權

[MIT](LICENSE)

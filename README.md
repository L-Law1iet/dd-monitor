# DD Monitor

**繁體中文** | [日本語](README.ja.md) | [English](README.en.md)

[Eventernote](https://www.eventernote.com/) 的簡潔檢視介面，在一個畫面看完自己要參加的活動，以及關注的聲優、歌手的近期活動。可以自架給朋友一起用。

## 功能

- **四個分頁**：我的活動、關注藝人、參加紀錄、統計各自一頁，網址會記住目前的分頁（`#mine`、`#feed`、`#history`、`#stats`）。
- **我的活動**：在 Eventernote 登記參加的未來活動，顯示倒數天數、開場／開演時間和會場，可以依年份或月份篩選。最上方會以大卡片顯示下一場活動。
- **關注藝人的活動**：所有關注對象的活動合併成一條時間軸，可以依藝人、年份、月份、地區或關鍵字篩選，並標出已登記參加和撞期的活動。藝人標籤依場次排序、隱藏沒有活動的藝人，人數多時可以用可搜尋的「全部藝人」選單快速找到。活動很多時會邊捲動邊載入。
- **活動詳情**：點任何活動卡片會打開詳情面板（手機從底部滑出），顯示完整標題、時間、場地地址、全部出演者（關注的藝人會標示）和票券，並可以一鍵開地圖導航、複製活動資訊或前往 Eventernote。
- **地區篩選**：依會場分成關東、關西、東海、九州・沖繩、日本其他地區、台灣、海外、線上和其他。本站會在背景慢慢查詢 Eventernote 的會場頁面取得地址（每次間隔至少 1 秒、每天有上限，有人在等資料時暫停），查到之前先依會場名稱和活動名稱判斷。
- **同步お気に入り**：關注清單完全跟 Eventernote 的お気に入り同步，要新增或移除請直接在 Eventernote 操作，本站會自動反映。
- **參加紀錄**：列出你參加過的活動，並用長條圖顯示每月（選「全部」時為每年）的參加場數，點選長條就能篩選。預設顯示今年，也可以切換成全部、某年或某年某月。
- **統計**：參加場數、場地數、票價合計等摘要，以及關注藝人參加次數、場地前 10 名、每位關注藝人的票價花費排行，同樣可以依年份或月份篩選。
- **票券紀錄**：登入帳號後，可以替「我的活動」和「參加紀錄」的活動記下席種、席位、票價和備註。統計頁會顯示票價合計和每位藝人的花費，也能下載 CSV。
- **免註冊**：輸入 Eventernote ID 就能用。想在其他裝置使用時，再建立帳號，或使用 Google 登入。
- **查看其他 ID**：在「設定」輸入朋友的 Eventernote ID，就能暫時查看對方的活動、關注藝人（對方的お気に入り）和參加紀錄，不會改變自己的 ID、關注清單和票券紀錄。最近查看過的 ID 可以一鍵切換。
- **分享戰績**：統計頁右上角的按鈕會產生一張 1080×1920 的直式回顧圖（適合 IG 限動），內容是參加場數、場地數、最常看的藝人和最常去的場地。可以選擇要不要顯示票價總計和 Eventernote ID，手機可直接分享，其他裝置可下載 PNG。
- **加入主畫面**：可以安裝成 App（Android 的 Chrome 選「安裝應用程式」，iPhone 的 Safari 選「加入主畫面」），以全螢幕開啟。資料不會被快取，每次打開都是最新的。
- **淺色／深色主題**：右上角的按鈕可以切換淺色、深色或跟隨系統，預設跟隨系統。
- **推活顏色**：在設定裡可以把整站的主色換成 10 種顏色之一（電光紫、玫瑰紅、櫻花粉、活力橘、向日葵黃、翡翠綠、薄荷青、天空藍、皇家藍、星辰銀），淺色和深色模式都適用，分享戰績的圖也會跟著換色。選擇會記在這台裝置上。
- **三種語言**：繁體中文、日文、英文，依瀏覽器自動選擇，也可以手動切換。

資料來自 Eventernote 的公開頁面，不需要 Eventernote 的密碼。本站只能檢視，登記參加仍需到 Eventernote 操作。

## 架構

    瀏覽器 ─HTTPS→ 反向代理（例：Tailscale Funnel）→ 127.0.0.1:8070 → 容器 ─共用快取／排隊→ Eventernote
                                                                          └ ./data（帳號、清單、快取、設定）

伺服器是 FastAPI，由 Uvicorn 以單一程序執行（速率限制和 Eventernote 的排隊都在記憶體裡），資料存在 SQLite（WAL 模式）。前端沒有建置步驟，也不需要 npm 套件。

不用 Docker、直接在本機執行：

```sh
pip install -r requirements.txt
python server.py                         # http://127.0.0.1:8070
pip install -r requirements-dev.txt      # 跑測試才需要
python -m unittest discover tests
```

## 安裝

需要 Docker（含 Compose），以及一個能提供 HTTPS 的反向代理。以下用 [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) 為例。

```sh
git clone https://github.com/L-Law1iet/dd-monitor.git
cd dd-monitor
cp .env.example .env                          # 把 DD_PUBLIC_URL 改成你的對外網址
mkdir -p data && sudo chown 1000:1000 data    # 容器以 UID 1000 寫入資料
docker compose up -d
sudo tailscale funnel --bg --https=8443 8070
docker compose exec dd-monitor python server.py link admin   # 取得管理員設定密碼的連結
```

開啟連結設定密碼後，就能以 `admin` 登入。

### Google 登入（選用）

不設定的話，Google 登入按鈕不會出現，其他功能照常運作。

1. 到 [Google Cloud Console](https://console.cloud.google.com/) 建立專案，開啟「Google Auth Platform」。
2. 「品牌塑造」填入應用程式名稱和支援電子郵件；「目標對象」選「外部」，並按「發布應用程式」改成正式版。只使用登入需要的 `openid`、`email` 權限，不需要 Google 審核；維持「測試」狀態的話，只有加入測試使用者的人能登入。
3. 「用戶端」→「建立用戶端」，類型選「網頁應用程式」，「已授權的重新導向 URI」填 `DD_PUBLIC_URL` 加上 `/auth/google/callback`，例如 `https://your-machine.your-tailnet.ts.net:8443/auth/google/callback`。
4. 把用戶端 ID 和密鑰填進 `.env` 的 `DD_GOOGLE_CLIENT_ID`、`DD_GOOGLE_CLIENT_SECRET`，再執行 `docker compose up -d`。

本站只會取得 Google 帳號的識別碼和電子郵件，電子郵件只顯示在本人的設定裡。

## 日常維護

| 要做的事 | 指令或操作 |
|---|---|
| 更新到最新版 | `git pull && docker compose pull && docker compose up -d` |
| 用自己修改的程式 | `docker compose up -d --build` |
| 看紀錄 | `docker compose logs -f` |
| 邀請朋友 | 以 admin 登入 →「設定」→「產生邀請連結」 |
| 朋友忘記密碼 | 同一處按「重設密碼」，把連結傳給對方 |
| 管理員忘記密碼 | `docker compose exec dd-monitor python server.py link admin` |
| 備份 | 複製 `data/dd.sqlite3`（帳號、清單和票券紀錄都在裡面）；`data/cache/` 可以不備份 |
| 停止對外 | `sudo tailscale funnel --https=8443 off`（不要用 `reset`，會連其他服務一起關掉） |

## 帳號

| 類型 | 怎麼產生 | 說明 |
|---|---|---|
| 訪客 | 輸入 Eventernote ID | 只能在那台裝置使用，長期未使用會刪除 |
| 自行註冊 | 訪客按「建立帳號」 | 保留原本的清單，可在多台裝置登入 |
| Google | 按「使用 Google 登入」 | 算在自行註冊的名額裡。訪客用 Google 登入會保留原本的清單；已有帳號的人可以在「設定」連結 Google |
| 受邀 | 管理員的邀請連結 | 查詢額度與訪客、自行註冊者分開，陌生人用完也不受影響 |
| 管理員 | 第一次啟動時建立 | 可以邀請、重設密碼、刪除帳號，並查看查詢量 |

訪客不能記錄票券；登入任何一種帳號後才能使用。

在「設定」可以設定或變更密碼（用 Google 註冊的帳號也能補設密碼，之後就能用名稱和密碼登入）、改綁其他 Google 帳號，或解除 Google 連結。沒有密碼的帳號要先設定密碼才能解除連結。變更密碼後，其他裝置上的登入會被登出。

## 流量控管設定

所有流量控管數值都在 [`config.default.toml`](config.default.toml)，每項都有說明。不要直接修改這個檔案，在 `data/config.toml` 只寫要改的項目即可，例如：

```toml
[eventernote]
daily_max = 2000                            # 每天最多向 Eventernote 查詢 2000 次

[requests]
per_ip = { burst = 100, every = 0.5 }       # 每個 IP 連續 100 次，之後每 0.5 秒 1 次
```

改完執行 `docker compose restart`。名稱打錯或數值不正確時，伺服器會拒絕啟動並在紀錄中說明原因，請用 `docker compose logs` 查看。

| 區段 | 控制的內容 |
|---|---|
| `[eventernote]` | 對 Eventernote 的請求：間隔、每日上限、排隊上限，以及每人和訪客的額度 |
| `[cache]` | 所有人共用的快取多久過期，按「重新整理」時多新的資料不重抓 |
| `[requests]` | 對本站的請求：連線數、每個 IP 和帳號的頻率、登入與建立訪客的次數 |
| `[venues]` | 背景查詢會場地址：每天最多幾個會場、失敗後幾天再試 |
| `[accounts]` | 各類帳號的數量上限、關注上限、訪客保留天數、每個帳號的票券紀錄上限 |

以下保護是固定的，不在設定檔中：

- Eventernote 回應 403、429、503 或連續失敗時，會自動暫停查詢，失敗越多停越久（最長 1 小時），期間顯示舊資料。
- 計數存在記憶體，重啟後歸零。
- 容器的 CPU 和記憶體上限在 `compose.yaml`。

## 疑難排解

- **讀不到 Eventernote 的資料**：Eventernote 可能改版了，需要修改 `eventernote.py` 的解析規則。
- **在 Eventernote 改了お気に入り沒反映**：按「重新整理」。一般開網頁時最多會晚 1 分鐘。

## 翻譯

所有介面文字和錯誤訊息都在 [`static/i18n.js`](static/i18n.js)，每項依序為繁中、日文、英文。伺服器只回傳錯誤代碼，對應其中的 `e_<代碼>`。

## 開發與發版

Commit message 須符合 [Conventional Commits](https://www.conventionalcommits.org/)。先執行一次 `npm install`（需要 Node.js 26.13 以上），之後每次 commit 都會自動檢查格式。

測試用 `python -m unittest discover tests` 執行。

推送到 `main` 後，GitHub Actions 會檢查 commit 格式和語法、執行測試，再由 semantic-release 決定版本號、建立 tag 和 GitHub Release。有新版本時，也會建置 Docker image（amd64、arm64）並推送到 `ghcr.io/l-law1iet/dd-monitor`，標籤有 `latest`、`1`、`1.3`、`1.3.0` 這類格式。

| Commit | 版本變化 |
|---|---|
| `fix: ...` | 1.0.0 → 1.0.1 |
| `feat: ...` | 1.0.0 → 1.1.0 |
| `feat!: ...` 或內文有 `BREAKING CHANGE:` | 1.0.0 → 2.0.0 |
| `docs:`、`chore:`、`ci:`、`refactor:`、`test:` 等 | 不發版 |

## 授權

[MIT](LICENSE)

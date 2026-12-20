// UI strings. Each entry is [Traditional Chinese, Japanese, English].
// {x} inserts a parameter; {n|event|events} picks singular or plural.
const LANGS = ['zh-Hant', 'ja', 'en'];
const LOCALES = ['zh-TW', 'ja-JP', 'en-US'];
const TEXT = {
  // Shared
  name: ['名稱', 'ユーザー名', 'Username'],
  password: ['密碼', 'パスワード', 'Password'],
  passwordHint: ['密碼，至少 8 個字元', 'パスワード（8文字以上）', 'Password, 8+ characters'],
  language: ['語言', '言語', 'Language'],
  display: ['顯示', '表示', 'Display'],
  themeLabel: ['主題', 'テーマ', 'Theme'],
  about: ['說明', '説明', 'About this page'],
  tabMineS: ['活動', '予定', 'Events'],
  tabFeedS: ['關注', 'フォロー', 'Following'],
  tabHistoryS: ['紀錄', '実績', 'Attended'],
  tabStatsS: ['統計', '統計', 'Stats'],
  offline: ['無法連線，請稍後再試', '接続できません。しばらくしてからお試しください', 'Can’t connect. Please try again later.'],
  serverDown: ['伺服器暫時無法使用', 'サーバーが一時的に利用できません', 'The server is temporarily unavailable.'],
  unknownError: ['發生錯誤（{code}）', 'エラーが発生しました（{code}）', 'Something went wrong ({code}).'],

  // Start and login
  enLabel: ['Eventernote ID 或個人頁網址', 'Eventernote の ID またはプロフィール URL', 'Eventernote ID or profile URL'],
  start: ['開始使用', 'はじめる', 'Get started'],
  startHint: ['不用註冊。這台裝置會記住你的 ID，之後可以再建立帳號，與其他裝置同步。', '登録は不要です。ID はこの端末に記憶されます。あとからアカウントを作成すると、ほかの端末と同期できます。', 'No sign-up needed. This device will remember your ID, and you can create an account later to sync with other devices.'],
  toLogin: ['已有帳號，登入', 'アカウントでログイン', 'I have an account'],
  toGuest: ['不登入，直接用 Eventernote ID', 'ログインせずに Eventernote ID で使う', 'Use an Eventernote ID without logging in'],
  login: ['登入', 'ログイン', 'Log in'],
  createAccount: ['建立帳號', 'アカウントを作成', 'Create account'],
  createAndLogin: ['建立並登入', '作成してログイン', 'Create and log in'],
  newPassword: ['設定新密碼', '新しいパスワードを設定', 'Set a new password'],
  saveAndLogin: ['儲存並登入', '保存してログイン', 'Save and log in'],
  googleLogin: ['使用 Google 登入', 'Google でログイン', 'Sign in with Google'],

  // Main page
  refresh: ['重新整理', '更新', 'Refresh'],
  settings: ['設定', '設定', 'Settings'],
  guestNote: ['目前是訪客，清單只能在這台裝置使用，90 天沒開就會刪除。', 'ゲスト利用中です。リストはこの端末でのみ使え、90日間アクセスがないと削除されます。', 'You’re a guest. Your list only works on this device and is deleted after 90 days without a visit.'],
  myEvents: ['我的活動', '参加予定のイベント', 'My events'],
  followedEvents: ['關注藝人的活動', 'フォロー中の出演イベント', 'Events by artists you follow'],
  filterHint: ['篩選活動、會場、出演者', 'イベント・会場・出演者で絞り込み', 'Filter by event, venue or performer'],
  all: ['全部', 'すべて', 'All'],
  wholeYear: ['全年', '通年', 'Whole year'],
  year: ['年份', '年', 'Year'],
  month: ['月份', '月', 'Month'],
  tabMine: ['我的活動', '参加予定', 'My events'],
  tabFeed: ['關注藝人', 'フォロー中', 'Following'],
  tabStats: ['統計', '統計', 'Stats'],
  tabHistory: ['參加紀錄', '参加実績', 'Attended'],
  eventCount: ['{n} 場', '{n}件', '{n|event|events}'],
  loading: ['載入中…', '読み込み中…', 'Loading…'],
  loadingLeft: ['載入中，剩 {n} 位', '読み込み中（残り{n}組）', 'Loading, {n} to go'],
  loadFailed: ['讀取失敗', '取得失敗', 'failed'],
  dataTime: ['資料時間 {time}', '{time} 時点のデータ', 'Data from {time}'],
  stale: ['（部分暫時無法更新，顯示舊資料）', '（一部は更新できず、以前のデータを表示中）', ' (some data couldn’t be updated and may be old)'],
  needId: ['請先到「設定」填入你的 Eventernote ID。', '「設定」で Eventernote の ID を入力してください。', 'Add your Eventernote ID in “Settings” first.'],
  noMyEvents: ['目前沒有登記即將參加的活動。', '参加予定のイベントはありません。', 'You have no upcoming events.'],
  noFollows: ['還沒有關注任何人。在 Eventernote 加入お気に入り藝人後會自動同步過來。', 'まだ誰もフォローしていません。Eventernote でお気に入りに追加すると自動で反映されます。', 'You aren’t following anyone yet. Add favorite artists on Eventernote and they’ll sync here.'],
  region: ['地區', '地域', 'Region'],
  allRegions: ['全部地區', '全地域', 'All regions'],
  region_kanto: ['關東', '関東', 'Kanto'],
  region_kansai: ['關西', '関西', 'Kansai'],
  region_tokai: ['東海', '東海', 'Tokai'],
  region_kyushu: ['九州・沖繩', '九州・沖縄', 'Kyushu & Okinawa'],
  region_japan_other: ['日本其他地區', 'その他の国内', 'Elsewhere in Japan'],
  region_taiwan: ['台灣', '台湾', 'Taiwan'],
  region_overseas: ['海外', '海外', 'Overseas'],
  region_online: ['線上', 'オンライン', 'Online'],
  region_other: ['其他／未分類', 'その他・不明', 'Other / unknown'],
  allArtists: ['全部藝人', 'すべての出演者', 'All artists'],
  findArtist: ['搜尋藝人', '出演者を検索', 'Find an artist'],
  noArtistMatch: ['找不到符合的藝人', '該当する出演者がいません', 'No matching artists'],
  showAllN: ['展開全部 (+{n})', 'すべて表示 (+{n})', 'Show all (+{n})'],
  clearFilters: ['清除篩選', '絞り込みを解除', 'Clear filters'],
  noMatch: ['這個條件下沒有活動。', '条件に合うイベントはありません。', 'No events match.'],
  today: ['今天', '今日', 'Today'],
  tomorrow: ['明天', '明日', 'Tomorrow'],
  inDays: ['{n} 天後', '{n}日後', 'in {n} days'],
  yesterday: ['昨天', '昨日', 'Yesterday'],
  daysAgo: ['{n} 天前', '{n}日前', '{n|day|days} ago'],
  weekday: ['{d}', '（{d}）', '{d}'],
  open: ['開場 {t}', '開場 {t}', 'Doors {t}'],
  startAt: ['開演 {t}', '開演 {t}', 'Starts {t}'],
  noDetails: ['時間與會場未公布', '時間・会場は未発表', 'Time and venue not announced'],
  nextUp: ['下一場活動', '次のイベント', 'Up next'],
  joined: ['已登記參加', '参加登録済み', 'Attending'],
  conflict: ['當天已有其他活動', '同じ日に別の予定あり', 'You have another event that day'],

  history: ['參加紀錄', '参加実績', 'Attended events'],
  historyByArtist: ['關注藝人參加次數', 'フォロー中の出演者ごとの参加回数', 'Times attended, by artist you follow'],
  historyTotal: ['共參加 {n} 場活動', '参加したイベントは{n}件', '{n|event|events} attended'],
  historyTruncated: ['（只載入最近 {n} 場）', '（直近{n}件のみ読み込み）', ' (only the latest {n} loaded)'],
  historyEmpty: ['這段期間沒有參加紀錄。', 'この期間の参加記録はありません。', 'No attended events in this period.'],
  monthChart: ['每月參加場數', '月別の参加数', 'Events per month'],
  yearChart: ['每年參加場數', '年別の参加数', 'Events per year'],
  monthChartHint: ['點選長條可以只看該月份，再點一次回到全年。', 'バーを押すとその月だけを表示し、もう一度押すと通年に戻ります。', 'Click a bar to show only that month; click again for the whole year.'],
  yearChartHint: ['點選長條可以切換到該年份。', 'バーを押すとその年を表示します。', 'Click a bar to show that year.'],
  statsTitle: ['統計資料', '統計', 'Statistics'],
  statsNote: ['依 Eventernote 已登記參加且日期已過的活動統計，最多延遲一天更新。', 'Eventernote で参加登録した過去のイベントから集計しています。反映は最大1日遅れます。', 'Based on past events you registered for on Eventernote. Updates may take up to a day.'],
  statVenues: ['去過的場地', '行った会場', 'Venues visited'],
  venueRank: ['場地排行（前 10 名）', '会場ランキング（トップ10）', 'Top 10 venues'],
  venueCount: ['共 {n} 個場地', '{n}か所', '{n|venue|venues} in all'],
  venueNone: ['這段期間沒有場地資料。', 'この期間の会場データはありません。', 'No venue data for this period.'],
  spendByArtist: ['關注藝人花費', '出演者ごとのチケット代', 'Ticket spending by artist'],
  spendNote: ['多位關注藝人同台時，票價平均分攤；只計入有記錄票價的活動。', 'フォロー中の出演者が複数出演する場合は均等に按分します。チケット代を記録したイベントのみ集計します。', 'When several artists you follow share a show, its price is split evenly. Only events with a recorded price count.'],
  spendNone: ['這段期間還沒有記錄票價。到「參加紀錄」的活動卡片按「記錄票券」即可新增。', 'この期間はまだチケット代が記録されていません。「参加実績」のイベントで「チケットを記録」を押して追加できます。', 'No ticket prices recorded for this period yet. Add them with “Add ticket” on the Attended page.'],
  spendRateNote: ['長條比例以約略匯率換算成台幣計算，金額仍以原幣別顯示。', 'バーの割合はおおよそのレートで台湾ドルに換算して計算しています。金額は元の通貨のまま表示します。', 'Bar sizes convert to TWD at rough rates; amounts stay in their own currency.'],
  otherGroup: ['其他 {n} 項', 'その他 {n}件', '{n|other|others}'],
  moreArtists: ['另有 {n} 位：{names}', 'ほか{n}組：{names}', '{n} more: {names}'],
  otherEvents: ['其他活動', 'その他のイベント', 'Other events'],
  statEvents: ['參加場數', '参加したイベント', 'Events attended'],
  statArtists: ['看過的關注藝人', '見たフォロー中の出演者', 'Followed artists seen'],
  statTop: ['最常看的藝人', '最も多く見た出演者', 'Seen most'],
  statSpend: ['票價合計', 'チケット代合計', 'Spent on tickets'],
  statSpendNone: ['記錄票價後會顯示在這裡', 'チケット代を記録するとここに表示されます', 'Record ticket prices to see this'],
  artistCount: ['{n} 位', '{n}組', '{n|artist|artists}'],
  showAll: ['顯示全部 {n} 位', 'すべて表示（{n}組）', 'Show all {n}'],
  showLess: ['收合', '閉じる', 'Show less'],
  historyTimes: ['{n} 次', '{n}回', '{n|time|times}'],
  historyLast: ['最近 {date}', '最終 {date}', 'last {date}'],
  historyNone: ['這段期間沒有參加關注藝人的活動。', 'この期間、フォロー中の出演者のイベントには参加していません。', 'No events by artists you follow in this period.'],
  historyNote: ['列出在 Eventernote 登記參加且日期已過的活動，最多延遲一天更新。', 'Eventernote で参加登録した過去のイベントです。反映は最大1日遅れます。', 'Past events you registered for on Eventernote. Updates may take up to a day.'],

  // Settings dialog
  close: ['關閉', '閉じる', 'Close'],
  registerIntro: ['建立帳號，保留目前的清單並與其他裝置同步', 'アカウントを作成すると、今のリストを残したままほかの端末と同期できます', 'Create an account to keep this list and sync it with other devices'],
  create: ['建立', '作成', 'Create'],
  idExample: ['例如 https://www.eventernote.com/users/你的ID', '例：https://www.eventernote.com/users/あなたのID', 'e.g. https://www.eventernote.com/users/your-id'],
  saveImport: ['儲存並同步', '保存して同期', 'Save and sync'],
  importNote: ['關注清單會與你在 Eventernote 的「お気に入り」藝人同步，要新增或移除請到 Eventernote 操作。不需要密碼。', 'フォローは Eventernote の「お気に入り声優/アーティスト」と同期します。追加・削除は Eventernote で行ってください。パスワードは不要です。', 'Your follows sync with your favorite artists (お気に入り) on Eventernote; add or remove them there. No password needed.'],
  skipped: ['已達關注上限，有 {n} 位未匯入。', 'フォロー数の上限に達したため、{n}組を取り込めませんでした。', 'You’ve reached the follow limit, so {n} weren’t imported.'],
  guest: ['訪客', 'ゲスト', 'Guest'],
  loggedInAs: ['登入身分：{name}', 'ログイン中：{name}', 'Logged in as {name}'],
  logout: ['登出', 'ログアウト', 'Log out'],
  confirmGuestLogout: ['訪客登出後，這份清單會被刪除。確定登出？', 'ゲストがログアウトすると、このリストは削除されます。ログアウトしますか？', 'Logging out as a guest deletes this list. Log out?'],

  googleSignup: ['或使用 Google 建立帳號', 'または Google でアカウントを作成', 'Or create an account with Google'],
  googleAccount: ['Google 帳號', 'Google アカウント', 'Google account'],
  googleLinked: ['已連結 {email}', '{email} と連携済み', 'Linked to {email}'],
  googleLinkedNoEmail: ['已連結', '連携済み', 'Linked'],
  googleNotLinked: ['尚未連結，連結後可以用 Google 登入', '未連携です。連携すると Google でログインできます', 'Not linked. Link it to sign in with Google.'],
  googleOff: ['這個網站沒有開啟 Google 登入', 'このサイトでは Google ログインが有効になっていません', 'Google sign-in isn’t turned on for this site.'],
  googleLink: ['連結 Google', 'Google と連携', 'Link Google'],
  googleRelink: ['改綁其他 Google 帳號', '別の Google アカウントに切り替え', 'Switch Google account'],
  signInSection: ['登入方式', 'ログイン方法', 'Sign-in'],
  pwSet: ['登入名稱：{name}，已設定密碼。', 'ログイン名：{name}（パスワード設定済み）', 'Username: {name}. A password is set.'],
  pwNotSet: ['登入名稱：{name}，尚未設定密碼，目前只能用 Google 登入。', 'ログイン名：{name}（パスワード未設定。今は Google でのみログインできます）', 'Username: {name}. No password yet, so you can only sign in with Google.'],
  currentPassword: ['目前的密碼', '現在のパスワード', 'Current password'],
  newPassword: ['新密碼', '新しいパスワード', 'New password'],
  newPasswordHint: ['新密碼（8 字以上）', '新しいパスワード（8文字以上）', 'New password (8+ characters)'],
  setPassword: ['設定密碼', 'パスワードを設定', 'Set password'],
  changePassword: ['變更密碼', 'パスワードを変更', 'Change password'],
  passwordSaved: ['密碼已儲存，其他裝置上的登入已登出。', 'パスワードを保存しました。ほかの端末はログアウトされました。', 'Password saved. Other devices were logged out.'],
  unlinkNeedsPw: ['請先設定密碼再解除連結，否則會無法登入。', '連携を解除する前にパスワードを設定してください。設定しないとログインできなくなります。', 'Set a password before unlinking, or you won’t be able to log in.'],
  viewOther: ['查看其他 Eventernote ID', 'ほかの Eventernote ID を見る', 'View another Eventernote ID'],
  view: ['查看', '見る', 'View'],
  viewNote: ['暫時查看對方的活動、關注藝人和參加紀錄，不會改變你的 ID、關注清單和票券紀錄。', '相手の参加予定・お気に入りの出演者・参加実績を一時的に表示します。自分の ID・フォロー・チケット記録は変わりません。', 'Shows their events, favorite artists and attended history for now. Your ID, follows and ticket records stay as they are.'],
  viewingAs: ['正在查看 {id} 的活動', '{id} さんのイベントを表示中', 'Viewing {id}’s events'],
  viewNoFollows: ['對方在 Eventernote 沒有お気に入り藝人。', 'この人は Eventernote でお気に入りの出演者を登録していません。', 'They have no favorite artists on Eventernote.'],
  viewBack: ['回到我的', '自分に戻る', 'Back to mine'],
  googleUnlink: ['解除連結', '連携を解除', 'Unlink'],
  googleDone: ['已連結 Google 帳號', 'Google アカウントと連携しました', 'Your Google account is linked.'],
  confirmUnlink: ['解除後就不能用 Google 登入，確定解除？', '解除すると Google でログインできなくなります。解除しますか？', 'You won’t be able to sign in with Google after unlinking. Unlink?'],
  ticketRecords: ['票券紀錄', 'チケット記録', 'Ticket records'],
  ticketCount: ['共 {n} 筆', '{n}件', '{n|record|records}'],
  downloadCsv: ['下載 CSV', 'CSV をダウンロード', 'Download CSV'],

  // Tickets
  venueUnknown: ['場地未公布', '会場未発表', 'Venue not announced'],
  ticketTitle: ['票券紀錄', 'チケット記録', 'Ticket'],
  seatType: ['席種', '席種', 'Seat type'],
  seatTypeHint: ['例如 S席', '例：S席', 'e.g. S seat'],
  seat: ['席位', '座席', 'Seat'],
  seatHint: ['例如 1 樓 A 列 12 號', '例：1階 A列 12番', 'e.g. Floor 1, Row A, Seat 12'],
  price: ['票價', 'チケット代', 'Price'],
  currency: ['幣別', '通貨', 'Currency'],
  priceHint: ['例如 8800', '例：8800', 'e.g. 8800'],
  memo: ['備註', 'メモ', 'Notes'],
  memoHint: ['購票平台、同行者等', '購入先・同行者など', 'Where you bought it, who you went with…'],
  save: ['儲存', '保存', 'Save'],
  cancel: ['取消', 'キャンセル', 'Cancel'],
  deleteTicket: ['刪除紀錄', '記録を削除', 'Delete'],
  addTicket: ['記錄票券', 'チケットを記録', 'Add ticket'],
  editTicket: ['編輯票券', 'チケットを編集', 'Edit ticket'],
  ticketNeedAccount: ['登入帳號後才能記錄席位和票價，請先建立帳號或使用 Google 登入。', 'アカウントでログインすると座席やチケット代を記録できます。アカウントを作成するか、Google でログインしてください。', 'Log in with an account to record seats and prices. Create an account or sign in with Google.'],

  // Admin
  accounts: ['帳號', 'アカウント', 'Accounts'],
  invite: ['產生邀請連結', '招待リンクを作成', 'Create invite link'],
  link: ['連結', 'リンク', 'Link'],
  copy: ['複製', 'コピー', 'Copy'],
  inviteNote: ['把這個連結傳給朋友（7 天內有效，只能使用一次）', 'このリンクを友だちに送ってください（7日間有効、1回限り）', 'Send this link to your friend. It works once and expires in 7 days.'],
  resetNote: ['{name} 的重設密碼連結（7 天內有效，只能使用一次）', '{name} のパスワード再設定リンク（7日間有効、1回限り）', 'Password reset link for {name}. It works once and expires in 7 days.'],
  resetPassword: ['重設密碼', 'パスワード再設定', 'Reset password'],
  remove: ['刪除', '削除', 'Delete'],
  confirmDelete: ['確定刪除 {name} 的帳號與關注清單？', '{name} のアカウントとフォローリストを削除しますか？', 'Delete {name}’s account and follow list?'],
  adminInfo: ['關注 {n} 位・管理員', 'フォロー {n}組・管理者', 'follows {n} · admin'],
  invitedInfo: ['關注 {n} 位・受邀', 'フォロー {n}組・招待', 'follows {n} · invited'],
  registeredInfo: ['關注 {n} 位・自行註冊', 'フォロー {n}組・自己登録', 'follows {n} · self-registered'],
  stats: ['今日向 Eventernote 查詢 {today}／{dailyMax} 次，排隊 {waiting}，訪客 {guests} 人', '本日の Eventernote への問い合わせ {today}／{dailyMax}回、待機 {waiting}件、ゲスト {guests}人', 'Eventernote requests today: {today} of {dailyMax}. Waiting: {waiting}. Guests: {guests}.'],
  paused: ['，暫停中，{pausedFor} 秒後恢復', '、一時停止中（{pausedFor}秒後に再開）', ' Paused, resuming in {pausedFor} s.'],

  // Server error codes
  e_upstream_error: ['Eventernote 回應錯誤（HTTP {http}）', 'Eventernote がエラーを返しました（HTTP {http}）', 'Eventernote returned an error (HTTP {http}).'],
  e_upstream_down: ['無法連線到 Eventernote', 'Eventernote に接続できません', 'Can’t connect to Eventernote.'],
  e_upstream_paused: ['Eventernote 目前忙碌，已暫停查詢，請稍後再試', 'Eventernote が混み合っているため、取得を一時停止しています。しばらくしてからお試しください', 'Eventernote is busy, so requests are paused. Please try again later.'],
  e_daily_cap: ['今日的查詢總量已達上限，請明天再試', '本日の取得上限に達しました。明日お試しください', 'Today’s request limit has been reached. Please try again tomorrow.'],
  e_page_not_found: ['Eventernote 上找不到這個頁面', 'Eventernote にこのページが見つかりません', 'This page doesn’t exist on Eventernote.'],
  e_page_format: ['頁面格式無法辨識，Eventernote 可能改版了', 'ページを読み取れません。Eventernote の仕様が変わった可能性があります', 'Can’t read this page. Eventernote may have changed its layout.'],
  e_queued: ['查詢排隊中，請稍候', '順番待ちです。少々お待ちください', 'Requests are queued. Please wait a moment.'],
  e_user_budget: ['你的查詢次數較多，請稍候', '取得回数が多いため、少々お待ちください', 'You’ve made a lot of requests. Please wait a moment.'],
  e_public_budget: ['目前訪客查詢量較大，請稍候', '利用が集中しています。少々お待ちください', 'Many people are using this right now. Please wait a moment.'],
  e_rate_limited: ['請求太頻繁，請稍後再試', 'リクエストが多すぎます。しばらくしてからお試しください', 'Too many requests. Please try again later.'],
  e_too_many_tries: ['嘗試次數過多，請稍後再試', '試行回数が多すぎます。しばらくしてからお試しください', 'Too many attempts. Please try again later.'],
  e_guests_busy: ['目前使用人數較多，請稍後再試', '利用者が多いため、しばらくしてからお試しください', 'Too many people are joining right now. Please try again later.'],
  e_guests_full: ['訪客人數已達上限，請改用帳號登入', 'ゲスト数が上限に達しました。アカウントでログインしてください', 'The guest limit has been reached. Please log in with an account.'],
  e_accounts_full: ['帳號數已達上限，請聯絡管理員', 'アカウント数が上限に達しました。管理者にご連絡ください', 'The account limit has been reached. Please contact the admin.'],
  e_invited_limit: ['受邀帳號已達上限 {n} 個', '招待アカウントが上限（{n}件）に達しました', 'The limit of {n} invited accounts has been reached.'],
  e_bad_en_user: ['Eventernote ID 格式不正確', 'Eventernote の ID の形式が正しくありません', 'That isn’t a valid Eventernote ID.'],
  e_bad_name: ['名稱需為 2 到 24 個字，只能用文字、數字、底線和連字號', 'ユーザー名は2〜24文字で、文字・数字・アンダースコア・ハイフンのみ使えます', 'Usernames must be 2–24 characters: letters, numbers, underscores and hyphens only.'],
  e_name_taken: ['這個名稱已有人使用', 'このユーザー名はすでに使われています', 'That username is taken.'],
  e_bad_password: ['密碼需為 8 到 128 個字元', 'パスワードは8〜128文字で入力してください', 'Passwords must be 8–128 characters.'],
  e_bad_login: ['名稱或密碼錯誤', 'ユーザー名またはパスワードが違います', 'Wrong username or password.'],
  e_bad_link: ['連結無效或已過期，請向管理員索取新的連結', 'リンクが無効か期限切れです。管理者に新しいリンクを依頼してください', 'This link is invalid or has expired. Ask the admin for a new one.'],
  e_already_registered: ['你已經有帳號了', 'すでにアカウントをお持ちです', 'You already have an account.'],
  e_no_account: ['找不到帳號', 'アカウントが見つかりません', 'Account not found.'],
  e_not_following: ['尚未關注', 'フォローしていません', 'You aren’t following this artist.'],
  e_login_required: ['請先登入', 'ログインしてください', 'Please log in.'],
  e_forbidden: ['沒有權限', '権限がありません', 'You don’t have permission to do that.'],
  e_bad_request: ['請求格式錯誤', 'リクエストの形式が正しくありません', 'Invalid request.'],
  e_account_required: ['登入帳號後才能使用這個功能', 'この機能はアカウントでログインすると使えます', 'Log in with an account to use this.'],
  e_bad_ticket: ['票券資料格式不正確', 'チケット情報の形式が正しくありません', 'Invalid ticket details.'],
  e_ticket_limit: ['票券紀錄最多 {n} 筆', 'チケット記録は{n}件までです', 'You can keep up to {n} ticket records.'],
  e_bad_current_password: ['目前的密碼不正確', '現在のパスワードが違います', 'The current password is wrong.'],
  e_need_password: ['這個帳號沒有密碼，解除連結後會無法登入', 'このアカウントにはパスワードがないため、連携を解除するとログインできなくなります', 'This account has no password, so you couldn’t log in after unlinking.'],
  e_google_disabled: ['這個網站沒有開啟 Google 登入', 'このサイトでは Google ログインが有効になっていません', 'Google sign-in isn’t turned on for this site.'],
  e_google_cancelled: ['已取消 Google 登入', 'Google ログインをキャンセルしました', 'Google sign-in was cancelled.'],
  e_google_expired: ['登入逾時或已失效，請再試一次', 'ログインの有効期限が切れました。もう一度お試しください', 'Sign-in timed out. Please try again.'],
  themeIs: ['主題：{m}', 'テーマ：{m}', 'Theme: {m}'],
  theme_light: ['淺色', 'ライト', 'Light'],
  theme_dark: ['深色', 'ダーク', 'Dark'],
  theme_system: ['跟隨系統', 'システムに合わせる', 'Match system'],
  e_google_failed: ['Google 登入失敗，請稍後再試', 'Google ログインに失敗しました。しばらくしてからお試しください', 'Google sign-in failed. Please try again later.'],
  e_google_busy: ['目前登入的人較多，請稍後再試', 'ログインが混み合っています。しばらくしてからお試しください', 'Lots of people are signing in. Please try again later.'],
  e_google_in_use: ['這個 Google 帳號已連結其他帳號', 'この Google アカウントは別のアカウントと連携済みです', 'This Google account is already linked to another account.'],
  e_too_large: ['請求過大', 'リクエストが大きすぎます', 'Request too large.'],
  e_not_found: ['找不到這個頁面', 'ページが見つかりません', 'Not found.'],
};

// A language picked by hand wins, then the browser's preference; English if neither is supported
const LANG = (() => {
  let saved = null;
  try { saved = localStorage.getItem('lang'); } catch {}
  if (LANGS.includes(saved)) return LANGS.indexOf(saved);
  for (const l of navigator.languages || [navigator.language]) {
    const i = ['zh', 'ja', 'en'].indexOf(l.slice(0, 2).toLowerCase());
    if (i >= 0) return i;
  }
  return 2;
})();
const LOCALE = LOCALES[LANG];
document.documentElement.lang = LANGS[LANG];

function t(key, params = {}) {
  return TEXT[key][LANG].replace(/\{(\w+)(?:\|([^|}]*)\|([^}]*))?\}/g, (_, k, one, many) =>
    one === undefined ? params[k] : `${params[k]} ${params[k] === 1 ? one : many}`);
}
// Server reply {error: code, params} -> message in the current language
const errorText = d => TEXT['e_' + d.error] ? t('e_' + d.error, d.params) : d.error ? t('unknownError', {code: d.error}) : t('serverDown');

// Fill in data-t (text), data-t-ph (placeholder), data-t-aria (aria-label) and data-t-title (tooltip),
// add data-icon icons (static/icons.js), and build the language menu
function applyI18n() {
  for (const n of document.querySelectorAll('[data-t]')) n.textContent = t(n.dataset.t, n.dataset);
  for (const n of document.querySelectorAll('[data-t-ph]')) n.placeholder = t(n.dataset.tPh);
  for (const n of document.querySelectorAll('[data-t-aria]')) n.setAttribute('aria-label', t(n.dataset.tAria));
  const s = document.getElementById('lang');
  for (const n of document.querySelectorAll('[data-t-title]')) n.title = t(n.dataset.tTitle);
  // The globe icon helps people who can't read the current language find the switcher
  s.before(icon('globe'));
  applyIcons();
  s.append(...['繁體中文', '日本語', 'English'].map((name, i) => new Option(name, LANGS[i], false, i === LANG)));
  s.onchange = () => { try { localStorage.setItem('lang', s.value); } catch {} location.reload(); };
}

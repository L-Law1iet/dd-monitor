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

  // Main page
  refresh: ['重新整理', '更新', 'Refresh'],
  settings: ['設定與關注', '設定・フォロー', 'Settings & follows'],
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
  tabHistory: ['參加紀錄', '参加実績', 'Attended'],
  eventCount: ['{n} 場', '{n}件', '{n|event|events}'],
  loading: ['載入中…', '読み込み中…', 'Loading…'],
  loadingLeft: ['載入中，剩 {n} 位', '読み込み中（残り{n}組）', 'Loading, {n} to go'],
  loadFailed: ['讀取失敗', '取得失敗', 'failed'],
  dataTime: ['資料時間 {time}', '{time} 時点のデータ', 'Data from {time}'],
  stale: ['（部分暫時無法更新，顯示舊資料）', '（一部は更新できず、以前のデータを表示中）', ' (some data couldn’t be updated and may be old)'],
  needId: ['請先到「設定與關注」填入你的 Eventernote ID。', '「設定・フォロー」で Eventernote の ID を入力してください。', 'Add your Eventernote ID in “Settings & follows” first.'],
  noMyEvents: ['目前沒有登記即將參加的活動。', '参加予定のイベントはありません。', 'You have no upcoming events.'],
  noFollows: ['還沒有關注任何人。到「設定與關注」搜尋並加入。', 'まだ誰もフォローしていません。「設定・フォロー」で検索して追加してください。', 'You aren’t following anyone yet. Search and add artists in “Settings & follows”.'],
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
  joined: ['✓ 已登記參加', '✓ 参加登録済み', '✓ Attending'],
  conflict: ['當天已有其他活動', '同じ日に別の予定あり', 'You have another event that day'],

  history: ['參加紀錄', '参加実績', 'Attended events'],
  historyByArtist: ['關注藝人參加次數', 'フォロー中の出演者ごとの参加回数', 'Times attended, by artist you follow'],
  historyTotal: ['共參加 {n} 場活動', '参加したイベントは{n}件', '{n|event|events} attended'],
  historyTruncated: ['（只載入最近 {n} 場）', '（直近{n}件のみ読み込み）', ' (only the latest {n} loaded)'],
  historyEmpty: ['這段期間沒有參加紀錄。', 'この期間の参加記録はありません。', 'No attended events in this period.'],
  historyTimes: ['{n} 次', '{n}回', '{n|time|times}'],
  historyLast: ['最近 {date}', '最終 {date}', 'last {date}'],
  historyNone: ['這段期間沒有參加關注藝人的活動。', 'この期間、フォロー中の出演者のイベントには参加していません。', 'No events by artists you follow in this period.'],
  historyNote: ['列出在 Eventernote 登記參加且日期已過的活動，最多延遲一天更新。', 'Eventernote で参加登録した過去のイベントです。反映は最大1日遅れます。', 'Past events you registered for on Eventernote. Updates may take up to a day.'],

  // Settings dialog
  close: ['關閉', '閉じる', 'Close'],
  registerIntro: ['建立帳號，保留目前的清單並與其他裝置同步', 'アカウントを作成すると、今のリストを残したままほかの端末と同期できます', 'Create an account to keep this list and sync it with other devices'],
  create: ['建立', '作成', 'Create'],
  idExample: ['例如 https://www.eventernote.com/users/你的ID', '例：https://www.eventernote.com/users/あなたのID', 'e.g. https://www.eventernote.com/users/your-id'],
  saveImport: ['儲存並匯入', '保存して取り込む', 'Save and import'],
  importNote: ['會同步你在 Eventernote 的「お気に入り」藝人。不需要密碼。', 'Eventernote の「お気に入り声優/アーティスト」を同期します。パスワードは不要です。', 'Syncs your favorite artists (お気に入り) from Eventernote. No password needed.'],
  addFollow: ['新增關注', 'フォローを追加', 'Follow someone new'],
  searchHint: ['聲優、歌手或團體名稱（日文）', '声優・アーティスト・グループ名', 'Artist or group name, in Japanese'],
  search: ['搜尋', '検索', 'Search'],
  noResults: ['找不到符合的名稱。', '該当する名前が見つかりません。', 'No matching names.'],
  follow: ['關注', 'フォロー', 'Follow'],
  following: ['已關注', 'フォロー中', 'Following'],
  fromEventernote: ['來自 Eventernote お気に入り', 'Eventernote のお気に入り', 'From your Eventernote favorites'],
  syncNote: ['Eventernote 上的お気に入り變動會自動同步；在這裡取消關注的不會再被加回。', 'Eventernote のお気に入りの変更は自動で反映されます。ここでフォロー解除したものは再追加されません。', 'Changes to your Eventernote favorites sync automatically. Artists you unfollow here won’t be added back.'],
  unfollow: ['取消關注', 'フォロー解除', 'Unfollow'],
  skipped: ['已達關注上限，有 {n} 位未匯入。', 'フォロー数の上限に達したため、{n}組を取り込めませんでした。', 'You’ve reached the follow limit, so {n} weren’t imported.'],
  guest: ['訪客', 'ゲスト', 'Guest'],
  loggedInAs: ['登入身分：{name}', 'ログイン中：{name}', 'Logged in as {name}'],
  logout: ['登出', 'ログアウト', 'Log out'],
  confirmGuestLogout: ['訪客登出後，這份清單會被刪除。確定登出？', 'ゲストがログアウトすると、このリストは削除されます。ログアウトしますか？', 'Logging out as a guest deletes this list. Log out?'],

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
  e_follow_limit: ['最多只能關注 {n} 位', 'フォローできるのは{n}組までです', 'You can follow up to {n} artists.'],
  e_bad_en_user: ['Eventernote ID 格式不正確', 'Eventernote の ID の形式が正しくありません', 'That isn’t a valid Eventernote ID.'],
  e_bad_name: ['名稱需為 2 到 24 個字，只能用文字、數字、底線和連字號', 'ユーザー名は2〜24文字で、文字・数字・アンダースコア・ハイフンのみ使えます', 'Usernames must be 2–24 characters: letters, numbers, underscores and hyphens only.'],
  e_name_taken: ['這個名稱已有人使用', 'このユーザー名はすでに使われています', 'That username is taken.'],
  e_bad_password: ['密碼需為 8 到 128 個字元', 'パスワードは8〜128文字で入力してください', 'Passwords must be 8–128 characters.'],
  e_bad_login: ['名稱或密碼錯誤', 'ユーザー名またはパスワードが違います', 'Wrong username or password.'],
  e_bad_link: ['連結無效或已過期，請向管理員索取新的連結', 'リンクが無効か期限切れです。管理者に新しいリンクを依頼してください', 'This link is invalid or has expired. Ask the admin for a new one.'],
  e_bad_keyword: ['搜尋文字需為 1 到 50 個字', '検索語は1〜50文字で入力してください', 'Search text must be 1–50 characters.'],
  e_already_registered: ['你已經有帳號了', 'すでにアカウントをお持ちです', 'You already have an account.'],
  e_no_account: ['找不到帳號', 'アカウントが見つかりません', 'Account not found.'],
  e_not_following: ['尚未關注', 'フォローしていません', 'You aren’t following this artist.'],
  e_login_required: ['請先登入', 'ログインしてください', 'Please log in.'],
  e_forbidden: ['沒有權限', '権限がありません', 'You don’t have permission to do that.'],
  e_bad_request: ['請求格式錯誤', 'リクエストの形式が正しくありません', 'Invalid request.'],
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

// Fill in data-t (text), data-t-ph (placeholder) and data-t-aria (aria-label), and build the language menu
function applyI18n() {
  for (const n of document.querySelectorAll('[data-t]')) n.textContent = t(n.dataset.t, n.dataset);
  for (const n of document.querySelectorAll('[data-t-ph]')) n.placeholder = t(n.dataset.tPh);
  for (const n of document.querySelectorAll('[data-t-aria]')) n.setAttribute('aria-label', t(n.dataset.tAria));
  const s = document.getElementById('lang');
  // The globe icon helps people who can't read the current language find the switcher
  s.insertAdjacentHTML('beforebegin', '<svg class="globe" aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>');
  s.append(...['繁體中文', '日本語', 'English'].map((name, i) => new Option(name, LANGS[i], false, i === LANG)));
  s.onchange = () => { try { localStorage.setItem('lang', s.value); } catch {} location.reload(); };
}

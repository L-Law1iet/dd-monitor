"""Sort events into regions from the venue's cached Eventernote details, falling back to names."""
import re

REGIONS = ("kanto", "kansai", "tokai", "kyushu", "japan_other", "taiwan", "overseas", "online", "other")

# Eventernote's prefecture codes are the JIS codes: 1-47 in Japan, 90 for every venue abroad
OVERSEAS_CODE = 90
PREFECTURES = (
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県",
    "岐阜県", "静岡県", "愛知県", "三重県",
    "滋賀県", "京都府", "大阪府", "兵庫県", "奈良県", "和歌山県",
    "鳥取県", "島根県", "岡山県", "広島県", "山口県", "徳島県", "香川県", "愛媛県", "高知県",
    "福岡県", "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
)


def pref_region(code):
    """Region for a JIS prefecture code, or None outside 1-47."""
    if not isinstance(code, int) or not 1 <= code <= 47:
        return None
    if 8 <= code <= 14:
        return "kanto"
    if 21 <= code <= 24:
        return "tokai"
    if 25 <= code <= 30:
        return "kansai"
    if 40 <= code <= 47:
        return "kyushu"
    return "japan_other"


ONLINE = ("オンライン", "配信", "youtube", "twitcasting", "ツイキャス", "zaiko", "ニコニコ", "ニコ生",
          "showroom", "streaming", "online")
# Taiwan addresses often name only the city, so match the cities too. Only 台東縣/臺東, never a bare
# 台東, because Tokyo has a 台東区.
TAIWAN = ("台湾", "台灣", "臺灣", "taiwan", "台北", "臺北", "新北", "桃園", "台中", "臺中", "台南", "臺南",
          "高雄", "基隆", "新竹", "嘉義", "宜蘭", "花蓮", "台東縣", "臺東", "屏東", "苗栗", "彰化", "南投",
          "雲林", "澎湖", "金門", "taipei", "kaohsiung", "taichung", "tainan", "taoyuan", "hsinchu")
OVERSEAS = ("香港", "hong kong", "韓国", "韓國", "korea", "seoul", "ソウル", "서울", "釜山", "busan",
            "中国", "中國", "上海", "北京", "広州", "廣州", "广州", "深圳", "成都", "杭州", "南京", "重慶",
            "singapore", "シンガポール", "新加坡", "macau", "macao", "澳門", "マカオ", "bangkok", "バンコク",
            "thailand", "タイ王国", "malaysia", "マレーシア", "kuala lumpur", "jakarta", "インドネシア",
            "indonesia", "manila", "フィリピン", "philippines", "vietnam", "ベトナム", "los angeles",
            "ロサンゼルス", "new york", "ニューヨーク", "london", "ロンドン", "paris", "パリ", "usa", "u.s.a")
# Prefecture names without the suffix and big venue cities, for venue names and titles.
# 東京 comes before 京都 so 東京都 is never read as Kyoto.
CITIES = (("東京", "kanto"), ("tokyo", "kanto"), ("横浜", "kanto"), ("yokohama", "kanto"), ("幕張", "kanto"),
          ("さいたま", "kanto"), ("saitama", "kanto"), ("神奈川", "kanto"), ("千葉", "kanto"), ("埼玉", "kanto"),
          ("大阪", "kansai"), ("osaka", "kansai"), ("京都", "kansai"), ("kyoto", "kansai"), ("神戸", "kansai"),
          ("kobe", "kansai"), ("名古屋", "tokai"), ("nagoya", "tokai"), ("愛知", "tokai"), ("静岡", "tokai"),
          ("福岡", "kyushu"), ("fukuoka", "kyushu"), ("博多", "kyushu"), ("沖縄", "kyushu"), ("okinawa", "kyushu"),
          ("札幌", "japan_other"), ("sapporo", "japan_other"), ("北海道", "japan_other"), ("仙台", "japan_other"),
          ("sendai", "japan_other"), ("広島", "japan_other"), ("hiroshima", "japan_other"), ("新潟", "japan_other"))


def _has(text, words):
    low = text.lower()
    return any(w in low for w in words)


def _from_text(text, loose):
    """Region named in an address (or, when loose, in a venue name or title), or None."""
    if not text:
        return None
    if _has(text, TAIWAN):
        return "taiwan"
    for i, name in enumerate(PREFECTURES, 1):
        if name in text:
            return pref_region(i)
    if _has(text, OVERSEAS):
        return "overseas"
    if loose:
        low = text.lower()
        for word, region in CITIES:
            if word in low:
                return region
    return None


def detect_region(title, place, venue=None):
    """One of REGIONS. venue is the cached row for the event's venue ({pref, address}) or None."""
    venue = venue or {}
    pref, address = venue.get("pref"), venue.get("address") or ""
    known = pref is not None or address
    # Online: a venue named like a stream; the title only counts when we know nothing about the venue,
    # because titles of hall shows often add "(配信あり)"
    if _has(place, ONLINE) or (not known and _has(title, ONLINE)):
        return "online"
    region = pref_region(pref)
    if region:
        return region
    if pref == OVERSEAS_CODE:
        return "taiwan" if _has(address + " " + place, TAIWAN) else "overseas"
    region = _from_text(address, loose=False)
    if region:
        return region
    return _from_text(f"{place} {title}", loose=True) or "other"


_PREF = re.compile(r'href="/places/prefecture/(\d+)"')
_ADDRESS = re.compile(r'所在地</td>\s*<td>(.*?)</td>', re.S)
_LINK = re.compile(r'<a href="([^"]+)"')


def parse_place(page, text):
    """{pref, address, maps_url} from an Eventernote venue page; text() strips tags and entities."""
    pref = _PREF.search(page)
    cell = _ADDRESS.search(page)
    link = _LINK.search(cell[1]) if cell else None
    return {"pref": int(pref[1]) if pref else None,
            "address": text(cell[1]) if cell else "",
            "maps_url": text(link[1]) if link and link[1].startswith(("http://", "https://")) else ""}

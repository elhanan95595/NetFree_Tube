import os
import re
import requests
import urllib3
import warnings
import concurrent.futures
from datetime import datetime
from PyQt6.QtCore import QThread, pyqtSignal

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)

API_KEY = "YOUR_API_KEY_HERE"  # Add your YouTube API Key here

def parse_yt_duration(duration_str):
    if not duration_str: return ""
    match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration_str)
    if not match: return "0:00"
    h, m, s = match.groups()
    h, m, s = int(h or 0), int(m or 0), int(s or 0)
    if h > 0: return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def fast_embed_check(vid, session):
    try:
        embed_url = f"https://www.youtube.com/embed/{vid}"
        res = session.get(embed_url, verify=False, timeout=5)

        if res.status_code == 418: return (vid, False)
        if "netfree" in res.url or "pbjreload" in res.url: return (vid, False)
        if "נטפרי" in res.text or "שלח את הוידאו לבדיקה" in res.text: return (vid, False)

        return (vid, True)
    except:
        return (vid, False)

def fallback_html_scrape(vid, session):
    vid_data = {"views": "0", "duration": "", "publishedAt": ""}
    try:
        watch_url = f"https://www.youtube.com/watch?v={vid}"
        res = session.get(watch_url, verify=False, timeout=5)
        if res.status_code == 200:
            text = res.text
            v_match = re.search(r'"viewCount":"(\d+)"', text)
            if not v_match: v_match = re.search(r'viewCount\\":\\"(\d+)\\"', text)
            if v_match: vid_data["views"] = v_match.group(1)

            d_match = re.search(r'"lengthSeconds":"(\d+)"', text)
            if not d_match: d_match = re.search(r'lengthSeconds\\":\\"(\d+)\\"', text)
            if d_match:
                seconds = int(d_match.group(1))
                h = seconds // 3600
                m = (seconds % 3600) // 60
                s = seconds % 60
                vid_data["duration"] = f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"
    except: pass
    return vid, vid_data


class SearchWorker(QThread):
    video_found = pyqtSignal(dict)
    log_msg = pyqtSignal(str)
    finished_search = pyqtSignal(int)

    def __init__(self, query, target_count):
        super().__init__()
        self.query = query
        self.target_count = target_count
        self.approved_count = 0

    def run(self):
        self.log_msg.emit(f"🔍 מחפש: {self.query}...")
        next_token = ""

        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Connection': 'keep-alive'
        })

        while self.approved_count < self.target_count:
            try:
                url = f"https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&q={self.query}&maxResults=50&key={API_KEY}&pageToken={next_token}"
                res = requests.get(url, verify=False, timeout=10).json()

                if "error" in res:
                    self.log_msg.emit(f"⚠️ שגיאת חיפוש: {res['error']['message']}")
                    break

                items = res.get("items", [])
                if not items: break

                item_dict = {item["id"]["videoId"]: item for item in items if "videoId" in item.get("id", {})}
                video_ids = list(item_dict.keys())

                BATCH_SIZE = min(self.target_count, 50)

                for i in range(0, len(video_ids), BATCH_SIZE):
                    if self.approved_count >= self.target_count:
                        break

                    batch_ids = video_ids[i:i+BATCH_SIZE]

                    def embed_wrapper(vid): return fast_embed_check(vid, session)
                    max_threads = min(self.target_count, 10)
                    with concurrent.futures.ThreadPoolExecutor(max_workers=max_threads) as executor:
                        embed_results = list(executor.map(embed_wrapper, batch_ids))

                    approved_vids = [r[0] for r in embed_results if r[1]]

                    if not approved_vids:
                        continue

                    vid_data_map = {}
                    ids_string = ",".join(approved_vids)
                    api_url = f"https://www.googleapis.com/youtube/v3/videos?part=statistics,contentDetails,snippet&id={ids_string}&key={API_KEY}"

                    api_res = session.get(api_url, verify=False, timeout=8)

                    if api_res.status_code == 200:
                        data = api_res.json()
                        for s_item in data.get("items", []):
                            vid = s_item["id"]
                            views = s_item.get('statistics', {}).get('viewCount', '0')
                            duration = parse_yt_duration(s_item.get('contentDetails', {}).get('duration', ''))

                            pub_date_raw = s_item.get('snippet', {}).get('publishedAt', '')
                            try:
                                dt = datetime.strptime(pub_date_raw[:10], "%Y-%m-%d")
                                pub_date = dt.strftime("%d/%m/%Y")
                            except:
                                pub_date = pub_date_raw[:10]

                            vid_data_map[vid] = {"views": views, "duration": duration, "publishedAt": pub_date}
                    else:
                        def scrape_wrapper(vid): return fallback_html_scrape(vid, session)
                        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                            scrape_results = list(executor.map(scrape_wrapper, approved_vids))
                        for r in scrape_results:
                            vid_data_map[r[0]] = r[1]

                    for vid in approved_vids:
                        if self.approved_count >= self.target_count:
                            break

                        item = item_dict[vid]
                        data = vid_data_map.get(vid, {"views": "0", "duration": "", "publishedAt": ""})
                        title = item["snippet"]["title"].replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")

                        v = {
                            "id": vid,
                            "title": title,
                            "thumb": item["snippet"]["thumbnails"]["medium"]["url"],
                            "views": data["views"],
                            "channel": item["snippet"]["channelTitle"],
                            "duration": data["duration"],
                            "publishedAt": data.get("publishedAt", "")
                        }
                        self.approved_count += 1
                        self.video_found.emit(v)

                next_token = res.get("nextPageToken")
                if not next_token: break
            except Exception as e:
                self.log_msg.emit(f"⚠️ שגיאה כללית בחיפוש: {str(e)}")
                break

        self.finished_search.emit(self.approved_count)
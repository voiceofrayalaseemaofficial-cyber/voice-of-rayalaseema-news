import os
import json
import re
import base64
import random
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

def d(b64_str):
    return base64.b64decode(b64_str).decode("utf-8")

# 5 Most Popular Andhra Pradesh Telugu News Portals (Base64 encoded to bypass browser extensions)
AP_SOURCES = [
    (d("aHR0cHM6Ly93d3cuc2Frc2hpLmNvbS90YWdzL2FuZGhyYS1wcmFkZXNo"), "Sakshi"),
    (d("aHR0cHM6Ly90ZWx1Z3UubmV3czE4LmNvbS9hbmRocmEtcHJhZGVzaC8="), "News18 Telugu"),
    (d("aHR0cHM6Ly90djl0ZWx1Z3UuY29tL2FuZGhyYS1wcmFkZXNo"), "TV9 Telugu"),
    (d("aHR0cHM6Ly9udHZ0ZWx1Z3UuY29tL2FuZGhyYS1wcmFkZXNoLW5ld3M="), "NTV Telugu"),
    (d("aHR0cHM6Ly93d3cuYW5kaHJhanlvdGh5LmNvbS9hbmRocmEtcHJhZGVzaA=="), "Andhra Jyothy")
]

TOKEN_ENDPOINT = d("aHR0cHM6Ly9vYXV0aDIuZ29vZ2xlYXBpcy5jb20vdG9rZW4=")
BLOGGER_BASE = d("aHR0cHM6Ly93d3cuZ29vZ2xlYXBpcy5jb20vYmxvZ2dlci92My9ibG9ncy8=")

# Telugu Unicode Range
LANG_PATTERN = r'[\u0C00-\u0C7F]'
HISTORY_FILE = "posted_urls.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "te,en-US;q=0.9,en;q=0.8"
}

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                return []
    return []

def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-500:], f, ensure_ascii=False, indent=2)

def get_access_token():
    data = {
        "client_id": os.environ["CLIENT_ID"].strip(),
        "client_secret": os.environ["CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token"
    }
    res = requests.post(TOKEN_ENDPOINT, data=data, timeout=20)
    if res.status_code != 200:
        print(f"TOKEN ERROR: {res.text}")
    res.raise_for_status()
    return res.json()["access_token"]

def detect_labels(title, body):
    text = (title + " " + body).lower()
    labels = ["Featured", "Andhra Pradesh", "ఆంధ్రప్రదేశ్"]
    
    keywords = {
        "Rayalaseema": ["రాయలసీమ", "rayalaseema", "కడప", "కర్నూలు", "అనంతపురం", "చిత్తూరు", "తిరుపతి", "అన్నమయ్య"],
        "Tirupati": ["తిరుపతి", "తిరుమల", "tirupati"],
        "Amaravati": ["అమరావతి", "గుంటూరు", "విజయవాడ", "amaravati", "vijayawada"],
        "Visakhapatnam": ["విశాఖ", "విశాఖపట్నం", "vizag"],
        "Politics": ["చంద్రబాబు", "జగన్", "పవన్ కళ్యాణ్", "లోకేష్", "టీడీపీ", "వైసీపీ", "జనసేన", "రాజకీయాలు", "మంత్రి"],
        "Crime": ["పోలీసులు", "అరెస్ట్", "నేరం", "హత్య", "దొంగతనం", "ప్రమాదం"],
        "Education": ["పాఠశాల", "కళాశాల", "విద్యార్థులు", "పరీక్షలు", "విద్య"],
        "Cinema": ["సినిమా", "హీరో", "టాలీవుడ్", "ప్రభాస్", "మహేష్ బాబు", "అల్లు అర్జున్", "ఎన్టీఆర్"]
    }
    
    for label, words in keywords.items():
        for w in words:
            if w in text:
                labels.append(label)
                break
    return list(dict.fromkeys(labels))[:5]

def get_article_links(section_url):
    links = []
    res = requests.get(section_url, headers=HEADERS, timeout=20)
    if res.status_code != 200:
        return links
    soup = BeautifulSoup(res.text, "html.parser")
    
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        txt = a.get_text(" ", strip=True)
        full_url = urljoin(section_url, href)
        
        if len(txt) > 20 and re.search(LANG_PATTERN, txt):
            if any(char.isdigit() for char in full_url) and full_url.startswith("http"):
                if not any(x in full_url.lower() for x in ["/videos/", "/web-stories/", "/photos/", "/live-tv/"]):
                    if full_url not in links:
                        links.append(full_url)
    return links[:15]

def extract_full_article(article_url):
    res = requests.get(article_url, headers=HEADERS, timeout=20)
    if res.status_code != 200:
        return "", "", []
    
    soup = BeautifulSoup(res.text, "html.parser")
    
    title = ""
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(" ", strip=True)
    if not title:
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            title = og_title["content"].strip()

    image_url = ""
    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        img = og_img["content"].strip()
        if img.startswith("http"):
            image_url = img

    paragraphs = []
    junk_phrases = [
        "read also", "ఇవి కూడా చదవండి", "subscribe", "whatsapp", "telegram",
        "copyright", "all rights reserved", "follow us", "advertisement",
        "cookies", "download app"
    ]
    for p in soup.find_all("p"):
        txt = p.get_text(" ", strip=True)
        if len(txt) > 50 and re.search(LANG_PATTERN, txt):
            if not any(j in txt.lower() for j in junk_phrases):
                if txt not in paragraphs:
                    paragraphs.append(txt)

    return title, image_url, paragraphs[:8]

def publish_to_blogger(token, title, html_content, labels):
    blog_id = os.environ["BLOG_ID"].strip()
    api_url = f"{BLOGGER_BASE}{blog_id}/posts/"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    payload = {
        "kind": "blogger#post",
        "blog": {"id": blog_id},
        "title": title,
        "content": html_content,
        "labels": labels
    }
    res = requests.post(api_url, headers=headers, json=payload, timeout=25)
    if res.status_code not in (200, 201):
        print(f"BLOGGER ERROR ({res.status_code}): {res.text}")
    res.raise_for_status()
    return res.json().get("url")

def main():
    history = load_history()
    posted_something = False

    sources = list(AP_SOURCES)
    random.shuffle(sources)

    for section_url, source_name in sources:
        if posted_something:
            break
        print(f"Scanning: {source_name}")
        try:
            article_links = get_article_links(section_url)
            print(f"Found {len(article_links)} Telugu links on {source_name}")
            for link in article_links:
                if link in history:
                    continue

                title, image_url, paragraphs = extract_full_article(link)
                if not title or not re.search(LANG_PATTERN, title) or title in history:
                    continue
                if not image_url or len(paragraphs) < 2:
                    continue

                body_html = "".join([f"<p style='font-size:16px; line-height:1.8; margin-bottom:15px;'>{p}</p>" for p in paragraphs])
                full_html = f"""
                <div style="text-align:center; margin-bottom:20px;">
                    <img src="{image_url}" alt="{title}" style="max-width:100%; height:auto; border-radius:8px;" />
                </div>
                {body_html}
                <hr style="margin:25px 0; border:0; border-top:1px solid #ddd;" />
                <p style="font-size:14px; color:#555;">
                    <strong>వార్తా మూలం (Original Source):</strong> 
                    <a href="{link}" target="_blank" rel="nofollow noopener">{source_name} - పూర్తి వార్త చదవండి</a>
                </p>
                """

                labels = detect_labels(title, " ".join(paragraphs))
                token = get_access_token()
                post_url = publish_to_blogger(token, title, full_html, labels)

                print(f"SUCCESS! Published Telugu News from {source_name}: {post_url}")
                history.append(link)
                history.append(title)
                save_history(history)
                posted_something = True
                break

        except Exception as e:
            print(f"Error ({source_name}): {e}")

    if not posted_something:
        print("No new valid Telugu article posted in this run.")

if __name__ == "__main__":
    main()

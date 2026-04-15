# NetFree Tube 🛡️📺

A safe-browsing educational video player and search portal designed specifically for ISP-restricted networks (such as NetFree). 

## 🎯 The Problem
Strict safe-browsing ISPs block access to the main `youtube.com` domain and its search interface to comply with community guidelines. Users cannot search for educational videos, even though specific videos are manually whitelisted and approved by the ISP for viewing via embedded links.

## 🚀 The Solution
NetFree Tube is a lightweight desktop application that restores search accessibility:
* Utilizes the **YouTube Data API v3** to serve as a search portal.
* Cross-references video IDs with the ISP's whitelist in real-time.
* Displays a clean grid of only approved, safe videos.
* Plays videos securely using the official **YouTube Embedded iframe Player**.

## 🛠️ Setup
1. Clone the repository.
2. Install requirements using `pip install PyQt6 PyQt6-WebEngine requests`.
3. Add your YouTube Data API v3 key to `api_workers.py`.
4. Run `main.py`.

*Note: This project is strictly for educational accessibility and does not support downloading or monetizing YouTube content.*
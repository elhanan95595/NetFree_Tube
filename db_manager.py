import sqlite3
from datetime import datetime

class DBManager:
    def __init__(self, db_name="netfree_tube.db"):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.create_tables()
        self.upgrade_tables()

    def create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute('''
                       CREATE TABLE IF NOT EXISTS history (
                                                              video_id TEXT PRIMARY KEY,
                                                              title TEXT,
                                                              thumb_url TEXT,
                                                              channel_name TEXT,
                                                              viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                       )
                       ''')
        cursor.execute('''
                       CREATE TABLE IF NOT EXISTS favorite_videos (
                                                                      video_id TEXT PRIMARY KEY,
                                                                      title TEXT,
                                                                      thumb_url TEXT,
                                                                      channel_name TEXT,
                                                                      added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                       )
                       ''')
        self.conn.commit()

    def upgrade_tables(self):
        cursor = self.conn.cursor()
        try:
            cursor.execute("ALTER TABLE history ADD COLUMN channel_name TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            cursor.execute("ALTER TABLE favorite_videos ADD COLUMN channel_name TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        self.conn.commit()

    def add_to_history(self, video_id, title, thumb_url, channel_name):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO history (video_id, title, thumb_url, channel_name, viewed_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (video_id, title, thumb_url, channel_name, datetime.now()))
        self.conn.commit()

    def get_history(self, limit=50):
        cursor = self.conn.cursor()
        cursor.execute('SELECT video_id, title, thumb_url, channel_name, viewed_at FROM history ORDER BY viewed_at DESC LIMIT ?', (limit,))
        return cursor.fetchall()

    def clear_history(self):
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM history')
        self.conn.commit()

    def toggle_favorite_video(self, video_id, title, thumb_url, channel_name):
        cursor = self.conn.cursor()
        cursor.execute('SELECT video_id FROM favorite_videos WHERE video_id = ?', (video_id,))
        if cursor.fetchone():
            cursor.execute('DELETE FROM favorite_videos WHERE video_id = ?', (video_id,))
            is_fav = False
        else:
            cursor.execute('''
                           INSERT INTO favorite_videos (video_id, title, thumb_url, channel_name, added_at)
                           VALUES (?, ?, ?, ?, ?)
                           ''', (video_id, title, thumb_url, channel_name, datetime.now()))
            is_fav = True
        self.conn.commit()
        return is_fav

    def is_favorite_video(self, video_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT video_id FROM favorite_videos WHERE video_id = ?', (video_id,))
        return cursor.fetchone() is not None

    def get_favorite_videos(self):
        cursor = self.conn.cursor()
        cursor.execute('SELECT video_id, title, thumb_url, channel_name, added_at FROM favorite_videos ORDER BY added_at DESC')
        return cursor.fetchall()
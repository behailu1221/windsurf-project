import sqlite3
import datetime
import uuid
from config import DB_PATH, ANONYMOUS_USERNAME

class Database:
    def __init__(self):
        self.init_db()
    
    def init_db(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                display_name TEXT,
                user_code TEXT UNIQUE NOT NULL,
                public_no INTEGER UNIQUE,
                registration_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_banned BOOLEAN DEFAULT FALSE,
                is_admin BOOLEAN DEFAULT FALSE,
                bio TEXT,
                reputation INTEGER DEFAULT 0
            )
        ''')
        
        # Comments table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                comment_id TEXT UNIQUE NOT NULL,
                user_id INTEGER,
                comment_text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_approved BOOLEAN DEFAULT FALSE,
                is_posted BOOLEAN DEFAULT FALSE,
                reply_to TEXT,
                likes INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users (user_id),
                FOREIGN KEY (reply_to) REFERENCES comments (comment_id)
            )
        ''')
        
        # Confessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS confessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                confession_id TEXT UNIQUE NOT NULL,
                user_id INTEGER,
                confession_text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_approved BOOLEAN DEFAULT FALSE,
                is_posted BOOLEAN DEFAULT FALSE,
                likes INTEGER DEFAULT 0,
                is_anonymous BOOLEAN DEFAULT TRUE,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')

        # Confession comments table (comments linked to a confession_id)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS confession_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                confession_id TEXT NOT NULL,
                comment_id TEXT UNIQUE NOT NULL,
                user_id INTEGER,
                comment_text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (confession_id) REFERENCES confessions (confession_id),
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')

        # Lightweight migrations for older DBs
        cursor.execute("PRAGMA table_info(users)")
        user_cols = {row[1] for row in cursor.fetchall()}
        if "public_no" not in user_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN public_no INTEGER")
            conn.commit()
        
        # Admin messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                message_text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_replied BOOLEAN DEFAULT FALSE,
                reply_text TEXT,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')
        
        conn.commit()
        conn.close()

    def _next_public_no(self, cursor):
        cursor.execute("SELECT COALESCE(MAX(public_no), 0) + 1 FROM users")
        return int(cursor.fetchone()[0])
    
    def register_user(self, telegram_id, username=None, display_name=None):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        user_code = f"USR{uuid.uuid4().hex[:8].upper()}"
        public_no = self._next_public_no(cursor)
        
        try:
            cursor.execute('''
                INSERT INTO users (telegram_id, username, display_name, user_code, public_no)
                VALUES (?, ?, ?, ?, ?)
            ''', (telegram_id, username, display_name, user_code, public_no))
            
            conn.commit()
            user_id = cursor.lastrowid
            conn.close()
            return user_id, user_code
        except sqlite3.IntegrityError:
            cursor.execute('SELECT user_id, user_code, public_no FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            if result and result[2] is None:
                public_no = self._next_public_no(cursor)
                cursor.execute('UPDATE users SET public_no = ? WHERE telegram_id = ?', (public_no, telegram_id))
                conn.commit()
            conn.close()
            return result[0], result[1] if result else None

    def get_user_by_code(self, user_code: str):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            SELECT user_id, telegram_id, username, display_name, user_code, public_no
            FROM users
            WHERE user_code = ?
            ''',
            (user_code,),
        )
        row = cursor.fetchone()
        conn.close()
        return row

    def get_user_by_public_no(self, public_no: int):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            SELECT user_id, telegram_id, username, display_name, user_code, public_no
            FROM users
            WHERE public_no = ?
            ''',
            (public_no,),
        )
        row = cursor.fetchone()
        conn.close()
        return row

    def get_public_no(self, telegram_id: int):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT public_no FROM users WHERE telegram_id = ?', (telegram_id,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None
    
    def get_user_by_telegram_id(self, telegram_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT user_id, telegram_id, username, display_name, user_code, public_no,
                   registration_date, is_banned, is_admin, bio, reputation
            FROM users WHERE telegram_id = ?
        ''', (telegram_id,))
        
        result = cursor.fetchone()
        conn.close()
        return result
    
    def update_user_profile(self, telegram_id, display_name=None, bio=None):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        if display_name:
            cursor.execute('UPDATE users SET display_name = ? WHERE telegram_id = ?', 
                         (display_name, telegram_id))
        if bio:
            cursor.execute('UPDATE users SET bio = ? WHERE telegram_id = ?', 
                         (bio, telegram_id))
        
        conn.commit()
        conn.close()
    
    def add_comment(self, user_id, comment_text, reply_to=None):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        comment_id = f"CMT{uuid.uuid4().hex[:8].upper()}"
        
        cursor.execute('''
            INSERT INTO comments (comment_id, user_id, comment_text, reply_to)
            VALUES (?, ?, ?, ?)
        ''', (comment_id, user_id, comment_text, reply_to))
        
        conn.commit()
        comment_db_id = cursor.lastrowid
        conn.close()
        return comment_id, comment_db_id
    
    def add_confession(self, user_id, confession_text, is_anonymous=True):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        confession_id = f"CNF{uuid.uuid4().hex[:8].upper()}"
        
        cursor.execute('''
            INSERT INTO confessions (confession_id, user_id, confession_text, is_anonymous)
            VALUES (?, ?, ?, ?)
        ''', (confession_id, user_id, confession_text, is_anonymous))
        
        conn.commit()
        confession_db_id = cursor.lastrowid
        conn.close()
        return confession_id, confession_db_id

    def get_confession_public_no(self, confession_id: str):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM confessions WHERE confession_id = ?",
            (confession_id,),
        )
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None
    
    def get_pending_comments(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.comment_id, c.comment_text, c.timestamp, u.user_code, u.display_name
            FROM comments c
            JOIN users u ON c.user_id = u.user_id
            WHERE c.is_approved = FALSE AND c.is_posted = FALSE
            ORDER BY c.timestamp DESC
        ''')
        
        comments = cursor.fetchall()
        conn.close()
        return comments
    
    def get_pending_confessions(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT cf.confession_id, cf.confession_text, cf.timestamp, 
                   cf.is_anonymous, u.user_code, u.display_name
            FROM confessions cf
            JOIN users u ON cf.user_id = u.user_id
            WHERE cf.is_approved = FALSE AND cf.is_posted = FALSE
            ORDER BY cf.timestamp DESC
        ''')
        
        confessions = cursor.fetchall()
        conn.close()
        return confessions
    
    def approve_comment(self, comment_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('UPDATE comments SET is_approved = TRUE WHERE comment_id = ?', (comment_id,))
        conn.commit()
        conn.close()
    
    def approve_confession(self, confession_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('UPDATE confessions SET is_approved = TRUE WHERE confession_id = ?', (confession_id,))
        conn.commit()
        conn.close()
    
    def mark_as_posted(self, item_id, item_type):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        if item_type == 'comment':
            cursor.execute('UPDATE comments SET is_posted = TRUE WHERE comment_id = ?', (item_id,))
        elif item_type == 'confession':
            cursor.execute('UPDATE confessions SET is_posted = TRUE WHERE confession_id = ?', (item_id,))
        
        conn.commit()
        conn.close()
    
    def get_user_comments(self, user_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT comment_id, comment_text, timestamp, is_approved, is_posted, likes
            FROM comments WHERE user_id = ? ORDER BY timestamp DESC
        ''', (user_id,))
        
        comments = cursor.fetchall()
        conn.close()
        return comments
    
    def get_user_confessions(self, user_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT confession_id, confession_text, timestamp, is_approved, is_posted, likes, is_anonymous
            FROM confessions WHERE user_id = ? ORDER BY timestamp DESC
        ''', (user_id,))
        
        confessions = cursor.fetchall()
        conn.close()
        return confessions
    
    def add_admin_message(self, user_id, message_text):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO admin_messages (user_id, message_text)
            VALUES (?, ?)
        ''', (user_id, message_text))
        
        conn.commit()
        message_id = cursor.lastrowid
        conn.close()
        return message_id
    
    def get_pending_admin_messages(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT am.id, am.message_text, am.timestamp, u.user_code, u.display_name
            FROM admin_messages am
            JOIN users u ON am.user_id = u.user_id
            WHERE am.is_replied = FALSE
            ORDER BY am.timestamp DESC
        ''')
        
        messages = cursor.fetchall()
        conn.close()
        return messages

    def get_admin_ticket_user_telegram_id(self, ticket_id: int):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            SELECT u.telegram_id
            FROM admin_messages am
            JOIN users u ON u.user_id = am.user_id
            WHERE am.id = ?
            ''',
            (ticket_id,),
        )
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None
    
    def reply_to_admin_message(self, message_id, reply_text):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE admin_messages SET is_replied = TRUE, reply_text = ?
            WHERE id = ?
        ''', (reply_text, message_id))
        
        conn.commit()
        conn.close()

    def get_comment(self, comment_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT comment_text, user_id, timestamp, is_approved, is_posted, reply_to, likes
            FROM comments
            WHERE comment_id = ?
        ''', (comment_id,))
        
        row = cursor.fetchone()
        conn.close()
        return row

    def add_confession_comment(self, confession_id: str, user_id: int, comment_text: str):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        comment_id = f"RPL{uuid.uuid4().hex[:8].upper()}"
        cursor.execute(
            '''
            INSERT INTO confession_comments (confession_id, comment_id, user_id, comment_text)
            VALUES (?, ?, ?, ?)
            ''',
            (confession_id, comment_id, user_id, comment_text),
        )
        conn.commit()
        conn.close()
        return comment_id

    def get_confession_comments(self, confession_id: str, limit: int = 20):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            SELECT cc.comment_id, cc.comment_text, cc.timestamp
            FROM confession_comments cc
            WHERE cc.confession_id = ?
            ORDER BY cc.timestamp ASC
            LIMIT ?
            ''',
            (confession_id, limit),
        )
        rows = cursor.fetchall()
        conn.close()
        return rows

    def get_confession(self, confession_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT confession_text, user_id, timestamp, is_approved, is_posted, likes, is_anonymous
            FROM confessions
            WHERE confession_id = ?
        ''', (confession_id,))
        
        row = cursor.fetchone()
        conn.close()
        return row

    def reject_comment(self, comment_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM comments WHERE comment_id = ?', (comment_id,))
        conn.commit()
        conn.close()

    def reject_confession(self, confession_id):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM confessions WHERE confession_id = ?', (confession_id,))
        conn.commit()
        conn.close()

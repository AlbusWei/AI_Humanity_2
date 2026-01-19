import sqlite3
import os
import hashlib
from pathlib import Path
from typing import List, Dict, Any
from src.core.config import INDEX_DIR, WORKSPACE_DIR
from src.utils.logger import setup_logger

logger = setup_logger("memory.efka")

class EFKAIndexer:
    def __init__(self) -> None:
        self.index_dir = INDEX_DIR
        self.db_path = self.index_dir / "knowledge.db"
        self.knowledge_dir = WORKSPACE_DIR / "knowledge"
        self._ensure_db()

    def _ensure_db(self) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Files table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT UNIQUE,
                mtime REAL,
                hash TEXT
            )
        ''')
        
        # Metadata table - simple full text storage for now
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                file_id INTEGER,
                content TEXT,
                FOREIGN KEY(file_id) REFERENCES files(id)
            )
        ''')
        
        conn.commit()
        conn.close()

    def _calculate_hash(self, file_path: Path) -> str:
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def scan_and_index(self) -> None:
        """
        Scans workspace/knowledge and updates index.
        """
        logger.info("Starting EFKA index scan...")
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Walk directory
            for root, _, files in os.walk(self.knowledge_dir):
                for file in files:
                    if file.endswith('.md') or file.endswith('.txt'):
                        file_path = Path(root) / file
                        rel_path = str(file_path.relative_to(self.knowledge_dir))
                        mtime = file_path.stat().st_mtime
                        
                        # Check if file exists in DB
                        cursor.execute('SELECT id, mtime, hash FROM files WHERE path = ?', (rel_path,))
                        row = cursor.fetchone()
                        
                        should_index = False
                        if row:
                            db_id, db_mtime, db_hash = row
                            if mtime > db_mtime:
                                should_index = True
                        else:
                            should_index = True
                            
                        if should_index:
                            logger.info(f"Indexing {rel_path}...")
                            current_hash = self._calculate_hash(file_path)
                            content = file_path.read_text(encoding='utf-8', errors='ignore')
                            
                            if row:
                                # Update
                                cursor.execute('UPDATE files SET mtime=?, hash=? WHERE id=?', (mtime, current_hash, row[0]))
                                cursor.execute('UPDATE metadata SET content=? WHERE file_id=?', (content, row[0]))
                            else:
                                # Insert
                                cursor.execute('INSERT INTO files (path, mtime, hash) VALUES (?, ?, ?)', (rel_path, mtime, current_hash))
                                file_id = cursor.lastrowid
                                cursor.execute('INSERT INTO metadata (file_id, content) VALUES (?, ?)', (file_id, content))
                                
            conn.commit()
        except Exception as e:
            logger.error(f"Indexing failed: {e}")
        finally:
            conn.close()

    def search(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for documents using simple LIKE query.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        results = []
        try:
            # Simple LIKE search
            like_query = f"%{query}%"
            cursor.execute('''
                SELECT f.path, m.content 
                FROM files f 
                JOIN metadata m ON f.id = m.file_id 
                WHERE m.content LIKE ? OR f.path LIKE ?
                LIMIT 5
            ''', (like_query, like_query))
            
            rows = cursor.fetchall()
            for path, content in rows:
                # Return snippet
                snippet = content[:200] + "..." if len(content) > 200 else content
                results.append({"path": path, "snippet": snippet})
                
        except Exception as e:
            logger.error(f"Search failed: {e}")
        finally:
            conn.close()
            
        return results

indexer = EFKAIndexer()

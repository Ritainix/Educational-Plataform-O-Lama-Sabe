import sqlite3

conn = sqlite3.connect('c:/Users/ritam/Documents/PlataformaEducacao/BD/tabelas2.db')
cursor = conn.cursor()

# Comando SQL para criar a tabela
create_resources = """
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    type TEXT NOT NULL,
    description TEXT,
    link TEXT NOT NULL,
    transcristion TEXT,
    category TEXT NOT NULL,
    subcategory TEXT,
    author TEXT,
    image_path TEXT
);
"""
create_exercises= """
CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL, -- Resposta correta
    sheet_id INTEGER NOT NULL,
    FOREIGN KEY (sheet_id) REFERENCES resources(id) ON DELETE CASCADE
);
"""

create_user = """
CREATE TABLE IF NOT EXISTS users (
    name TEXT NOT NULL,
    username TEXT NOT NULL PRIMARY KEY,
    password TEXT NOT NULL,
    recommendations_preference INTEGER DEFAULT 0 CHECK (recommendations_preference IN (0, 1))
);
"""
create_user_interaction = """
CREATE TABLE user_likes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    resource_id INTEGER NOT NULL,
    FOREIGN KEY (username) REFERENCES users(username),
    FOREIGN KEY (resource_id) REFERENCES resources(id)
);
"""

create_chat_messages = """
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    sender TEXT NOT NULL,
    message TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (username) REFERENCES users(username)
);
"""

create_metrics = """
CREATE TABLE IF NOT EXISTS recommendation_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    precision REAL,
    recall REAL,
    f1_score REAL,
    accuracy REAL,
    n_likes INTEGER,
    FOREIGN KEY (username) REFERENCES users(username)
);
"""

cursor.execute(create_resources)
cursor.execute(create_exercises)
cursor.execute(create_user)
cursor.execute(create_user_interaction)
cursor.execute(create_chat_messages)
cursor.execute(create_metrics)

conn.commit()

conn.close()

print("Feito")
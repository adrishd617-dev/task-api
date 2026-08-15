import sqlite3
from flask import Flask, request, jsonify

app = Flask(__name__)
DB_PATH = 'tasks.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done BOOLEAN NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor = conn.execute('SELECT COUNT(*) FROM tasks')
        if cursor.fetchone()[0] == 0:
            conn.executemany(
                'INSERT INTO tasks (title, done) VALUES (?, ?)',
                [('Buy milk', 0), ('Complete SQLite assignment', 0), ('Submit project', 0)]
            )
        conn.commit()

init_db()

def task_to_dict(row):
    return {
        'id': row['id'],
        'title': row['title'],
        'done': bool(row['done']),
        'created_at': row['created_at'],
        'updated_at': row['updated_at']
    }

@app.route('/tasks', methods=['GET'])
def get_tasks():
    search = request.args.get('search')
    done = request.args.get('done')
    query = 'SELECT * FROM tasks WHERE 1=1'
    params = []

    if search:
        query += ' AND title LIKE ?'
        params.append(f'%{search}%')
    if done is not None:
        query += ' AND done = ?'
        params.append(1 if done.lower() == 'true' else 0)
    
    query += ' ORDER BY title ASC'
    
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
        return jsonify([task_to_dict(r) for r in rows])

@app.route('/stats', methods=['GET'])
def get_stats():
    with get_db() as conn:
        row = conn.execute('''
            SELECT 
                COUNT(*) as totalTasks, 
                SUM(CASE WHEN done = 1 THEN 1 ELSE 0 END) as completedTasks 
            FROM tasks
        ''').fetchone()
        return jsonify({'totalTasks': row['totalTasks'], 'completedTasks': row['completedTasks'] or 0})

@app.route('/tasks/<int:task_id>', methods=['GET'])
def get_task(task_id):
    with get_db() as conn:
        row = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        if not row:
            return jsonify({'error': 'Task not found'}), 404
        return jsonify(task_to_dict(row))

@app.route('/tasks', methods=['POST'])
def create_task():
    data = request.get_json() or {}
    title = data.get('title')
    if not title or not isinstance(title, str):
        return jsonify({'error': 'Invalid or missing title'}), 400

    with get_db() as conn:
        cursor = conn.execute('INSERT INTO tasks (title, done) VALUES (?, 0)', (title,))
        conn.commit()
        task_id = cursor.lastrowid
        row = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        return jsonify(task_to_dict(row)), 201

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    data = request.get_json() or {}
    title = data.get('title')
    done = data.get('done')

    if title is None and done is None:
        return jsonify({'error': 'Nothing to update'}), 400

    with get_db() as conn:
        row = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        if not row:
            return jsonify({'error': 'Task not found'}), 404

        new_title = title if title is not None else row['title']
        new_done = (1 if done else 0) if done is not None else row['done']

        conn.execute('''
            UPDATE tasks 
            SET title = ?, done = ?, updated_at = CURRENT_TIMESTAMP 
            WHERE id = ?
        ''', (new_title, new_done, task_id))
        conn.commit()
        
        updated_row = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        return jsonify(task_to_dict(updated_row))

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    with get_db() as conn:
        cursor = conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({'error': 'Task not found'}), 404
        return '', 204

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=3000)

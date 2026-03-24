import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient

load_dotenv()

SQLITE_PATH = os.getenv('SQLITE_PATH', 'panaderia.db')
MONGO_URI = os.getenv('MONGO_URI')
MONGO_DB_NAME = os.getenv('MONGO_DB_NAME', 'panaderia_cristy')

if not MONGO_URI:
    raise ValueError('Falta MONGO_URI en variables de entorno o .env')

client = MongoClient(MONGO_URI)
db = client[MONGO_DB_NAME]

# índices
for coll, unique_fields in {
    'catalogo_panes': ['id', 'nombre'],
    'catalogo_sabores': ['id', 'nombre'],
    'catalogo_clientes': ['id', 'nombre'],
    'pedidos': ['id'],
    'jornadas': ['id', 'fecha'],
}.items():
    for field in unique_fields:
        db[coll].create_index([(field, ASCENDING)], unique=True)

conn = sqlite3.connect(SQLITE_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# mapeo tablas
for table in ['catalogo_panes', 'catalogo_sabores', 'catalogo_clientes', 'pedidos', 'jornadas']:
    rows = [dict(r) for r in cur.execute(f'SELECT * FROM {table}').fetchall()]
    if rows:
        # reemplaza por id para evitar duplicados viejos si corres el script otra vez
        for row in rows:
            db[table].replace_one({'id': row['id']}, row, upsert=True)
        max_id = max(int(r['id']) for r in rows)
        db.counters.update_one({'_id': table}, {'$set': {'seq': max_id}}, upsert=True)
        print(f'{table}: {len(rows)} registros migrados')
    else:
        print(f'{table}: 0 registros')

conn.close()
print('Migración terminada.')

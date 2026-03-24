import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

uri = os.getenv("MONGO_URI")
db_name = os.getenv("MONGO_DB_NAME", "panaderia_cristy")

print("URI encontrada:", bool(uri))
print("Base:", db_name)

client = MongoClient(uri)
db = client[db_name]

print("Conectado correctamente")
print("Colecciones actuales:", db.list_collection_names())
# Deploy Panadería Cristy

## Archivos
- `app_panaderia_mongodb.py`: versión adaptada para MongoDB Atlas.
- `requirements_panaderia.txt`: dependencias.
- `secrets_example.toml`: ejemplo de secretos.

## Pasos
1. Crear cluster en MongoDB Atlas.
2. Crear usuario de base y permitir IP access (0.0.0.0/0 temporalmente o según necesidad).
3. Copiar el URI de conexión.
4. Subir el proyecto a GitHub.
5. En Streamlit Community Cloud, desplegar el archivo `app_panaderia_mongodb.py`.
6. En Secrets, pegar `MONGO_URI` y `MONGO_DB_NAME`.
7. Confirmar que la imagen `env/Tipos-de-pan-scaled.jpg` exista dentro del repo o quitar esa parte.

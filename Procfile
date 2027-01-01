web: python src/init_db.py && gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT src.app:app

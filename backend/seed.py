import asyncio

from app.db import DB_PATH, init_db

asyncio.run(init_db())
print(f"Database ready at {DB_PATH}")

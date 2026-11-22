from database import get_connection


with get_connection() as connection:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, title, completed FROM tasks ORDER BY id"
        )
        for task in cursor.fetchall():
            print(task)

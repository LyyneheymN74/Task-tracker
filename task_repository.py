from database import get_connection


def list_tasks(limit: int = 20, offset: int = 0):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, title, completed FROM tasks "
                "ORDER BY id LIMIT %s OFFSET %s",
                (limit, offset),
            )
            return cursor.fetchall()

def create_task(title: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO tasks (title)
                VALUES (%s)
                RETURNING id, title, completed
                """,
                (title,),
            )
            return cursor.fetchone()

def get_task(task_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, title, completed FROM tasks WHERE id = %s",
                (task_id,),
            )
            return cursor.fetchone()

def delete_task(task_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM tasks
                WHERE id = %s
                RETURNING id, title, completed
                """,
                (task_id,),
            )
            return cursor.fetchone()

def update_task(task_id: int, title: str | None = None, completed: bool | None = None,):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE tasks
                SET title = COALESCE(%s, title),
                    completed = COALESCE(%s, completed)
                WHERE id = %s
                RETURNING id, title, completed
                """,
                (title, completed, task_id),
            )
            return cursor.fetchone()


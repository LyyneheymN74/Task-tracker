import pytest
import main


@pytest.fixture(autouse=True)
def reset_task_storage():
    main.tasks.clear()
    main.next_task_id = 1
from celery import Celery
from src.core.config import REDIS_URL

app = Celery('ai_humanity', 
             broker=REDIS_URL,
             backend=REDIS_URL,
             include=['src.core.planner'])

app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    worker_concurrency=1,  # Single thread focus
    task_acks_late=True,
)

if __name__ == '__main__':
    app.start()

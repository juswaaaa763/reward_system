"""
Celery configuration for Community Reward System
Handles async task processing for bulk operations
"""

import os
from celery import Celery
from django.conf import settings

# Set the default Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('community_reward_system')

# Load configuration from Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks from all registered Django apps
app.autodiscover_tasks()

# Celery Beat schedule for periodic tasks (optional)
app.conf.beat_schedule = {}


@app.task(bind=True, autoretry_for=(Exception,), retry_kwargs={'max_retries': 3})
def debug_task(self):
    """Debug task to test Celery is working"""
    print(f'Request: {self.request!r}')

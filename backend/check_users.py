#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User

print("="*70)
print("EXISTING USERS IN DATABASE")
print("="*70)
users = User.objects.all()

if not users.exists():
    print("No users found in database")
else:
    print(f"\nTotal users: {users.count()}\n")
    for user in users:
        print(f"Email:       {user.email}")
        print(f"Role:        {user.role}")
        print(f"Verified:    {user.is_verified}")
        print(f"Status:      {user.verification_status}")
        print(f"Active:      {user.is_active}")
        print("-" * 70)

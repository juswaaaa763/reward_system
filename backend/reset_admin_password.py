#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User

# Set a new password for admin@gmail.com
email = "admin@gmail.com"
new_password = "admin@123"

try:
    user = User.objects.get(email=email)
    user.set_password(new_password)
    user.is_active = True
    user.verification_status = 'VERIFIED'
    user.save()
    print(f"✓ Password updated for {email}")
    print(f"  New password: {new_password}")
except User.DoesNotExist:
    print(f"✗ User not found: {email}")

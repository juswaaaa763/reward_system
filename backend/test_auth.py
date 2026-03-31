#!/usr/bin/env python
import os
import django
import json

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import authenticate
from accounts.models import User

# Test authentication
email = 'citizen@example.com'
password = 'citizen@123'

print("="*70)
print("TESTING AUTHENTICATION")
print("="*70)
print(f"Email: {email}")
print(f"Password: {password}")
print()

# Direct database check
user = User.objects.get(email=email)
print(f"User found in DB: {user.email}")
print(f"Password check (user.check_password): {user.check_password(password)}")
print()

# Try Django authenticate
authenticated_user = authenticate(email=email, password=password)
print(f"Django authenticate result: {authenticated_user}")
print()

if authenticated_user:
    print("RESULT: Authentication WORKS")
else:
    print("RESULT: Authentication FAILED")
    print("\nDebugging info:")
    print(f"User is_active: {user.is_active}")
    print(f"User is_verified: {user.is_verified}")
    print(f"User role: {user.role}")
    print(f"User has_usable_password: {user.has_usable_password()}")

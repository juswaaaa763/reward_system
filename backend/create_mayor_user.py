#!/usr/bin/env python
"""
Create Mayor test user for the Community Reward System.
Run with: python create_mayor_user.py
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User

EMAIL = 'mayor@naval.gov.ph'
PASSWORD = 'mayor@123'

if User.objects.filter(email=EMAIL).exists():
    u = User.objects.get(email=EMAIL)
    u.set_password(PASSWORD)
    u.role = 'MAYOR'
    u.is_verified = True
    u.verification_status = 'VERIFIED'
    u.is_active = True
    u.save()
    print(f"Mayor user already existed — credentials reset.")
else:
    u = User.objects.create_user(
        email=EMAIL,
        password=PASSWORD,
        role='MAYOR',
        first_name='Mayor',
        last_name='Naval',
        is_verified=True,
        verification_status='VERIFIED',
        is_active=True,
    )
    print("Mayor user created successfully.")

print(f"  Email:    {u.email}")
print(f"  Password: {PASSWORD}")
print(f"  Role:     {u.role}")
print(f"  Verified: {u.is_verified}")
print(f"  Active:   {u.is_active}")
print("\nDone. Login at http://localhost:8000/ with the credentials above.")

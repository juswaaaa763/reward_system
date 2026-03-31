#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User

print("="*70)
print("CREATING TEST USERS FOR ALL ROLES")
print("="*70)

# Define users to create
users_to_create = [
    {
        'email': 'admin@gmail.com',
        'password': 'admin@123',
        'role': 'ADMIN',
        'first_name': 'Admin',
        'last_name': 'User',
        'is_staff': True,
        'is_superuser': True,
        'is_verified': True,
        'verification_status': 'VERIFIED'
    },
    {
        'email': 'staff_admin@example.com',
        'password': 'password123',
        'role': 'STAFF',
        'first_name': 'Staff',
        'last_name': 'Admin',
        'is_verified': True,
        'verification_status': 'VERIFIED'
    },
    {
        'email': 'citizen@example.com',
        'password': 'citizen@123',
        'role': 'CITIZEN',
        'first_name': 'Citizen',
        'last_name': 'User',
        'is_verified': True,
        'verification_status': 'VERIFIED'
    }
]

for user_data in users_to_create:
    email = user_data['email']
    
    # Check if user already exists
    if User.objects.filter(email=email).exists():
        print(f"\n✓ User already exists: {email}")
        user = User.objects.get(email=email)
        print(f"  Role: {user.role}")
        print(f"  Verified: {user.is_verified}")
    else:
        # Create new user
        password = user_data.pop('password')
        email_param = user_data.pop('email')
        user = User.objects.create_user(email=email_param, password=password, **user_data)
        print(f"\n✓ Created user: {email}")
        print(f"  Role: {user.role}")
        print(f"  Verified: {user.is_verified}")
        print(f"  Password set: {password}")

print("\n" + "="*70)
print("SETUP COMPLETE!")
print("="*70)
print("\nYou can now login with:")
print("  Admin:  admin@gmail.com / admin@123")
print("  Staff:  staff_admin@example.com / password123")
print("  Citizen: citizen@example.com / citizen@123")
print("="*70)

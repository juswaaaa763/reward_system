#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User

email = 'citizen@example.com'
user = User.objects.filter(email=email).first()

if user:
    print("="*70)
    print(f"USER DETAILS: {email}")
    print("="*70)
    print(f"ID:                   {user.id}")
    print(f"Email:                {user.email}")
    print(f"Role:                 {user.role}")
    print(f"Is Active:            {user.is_active}")
    print(f"Is Verified:          {user.is_verified}")
    print(f"Verification Status:  {user.verification_status}")
    print(f"Is Staff:             {user.is_staff}")
    print(f"Is Superuser:         {user.is_superuser}")
    print(f"Has Usable Password:  {user.has_usable_password()}")
    print(f"Password Hash:        {user.password[:30]}...")
    print("="*70)
    
    # Try to verify password
    if user.check_password('citizen@123'):
        print("✓ Password verification: SUCCESS")
    else:
        print("✗ Password verification: FAILED")
        print("\nTrying to reset password...")
        user.set_password('citizen@123')
        user.save()
        print("✓ Password has been reset to: citizen@123")
else:
    print(f"✗ User not found: {email}")

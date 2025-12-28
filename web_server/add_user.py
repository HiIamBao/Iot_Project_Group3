#!/usr/bin/env python3
"""
User Management Helper Script
Generates password hashes for adding users to the Flask app
"""

import hashlib
import secrets

def generate_hash(password):
    """Generate SHA-256 hash of password"""
    return hashlib.sha256(password.encode()).hexdigest()

def generate_api_key():
    """Generate a secure random API key"""
    return secrets.token_hex(32)

def main():
    print("=" * 60)
    print("Smart Home Monitor - User Management Tool")
    print("=" * 60)
    print()
    
    while True:
        print("\nOptions:")
        print("1. Add new user (generate password hash)")
        print("2. Generate new API key")
        print("3. Exit")
        
        choice = input("\nEnter your choice (1-3): ").strip()
        
        if choice == "1":
            print("\n--- Add New User ---")
            username = input("Enter username: ").strip()
            
            if not username:
                print("❌ Username cannot be empty!")
                continue
            
            password = input("Enter password: ").strip()
            
            if not password:
                print("❌ Password cannot be empty!")
                continue
            
            if len(password) < 6:
                print("⚠️  Warning: Password is too short! Recommended: 8+ characters")
            
            hashed = generate_hash(password)
            
            print("\n✅ User created successfully!")
            print("\n--- Copy this line to app.py USERS dictionary ---")
            print(f'    "{username}": "{hashed}",')
            print("\nExample:")
            print("USERS = {")
            print('    "admin": hashlib.sha256("admin123".encode()).hexdigest(),')
            print(f'    "{username}": "{hashed}",  # ← Add this line')
            print("}")
            
        elif choice == "2":
            print("\n--- Generate API Key ---")
            api_key = generate_api_key()
            
            print("\n✅ API Key generated successfully!")
            print("\n--- Update these files ---")
            print(f"\n1. web_server/app.py (line 28):")
            print(f'   ESP32_API_KEY = "{api_key}"')
            print(f"\n2. src/main.cpp (line 33):")
            print(f'   const char* API_KEY = "{api_key}";')
            print("\n⚠️  Remember to re-upload ESP32 code after changing API key!")
            
        elif choice == "3":
            print("\n👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid choice! Please enter 1, 2, or 3.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user. Goodbye!")
    except Exception as e:
        print(f"\n❌ Error: {e}")


#!/usr/bin/env python3
"""
Interactive authentication for Telethon.
Run: py tests/auth_interactive.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telethon import TelegramClient
from telethon.sessions import StringSession
from dotenv import load_dotenv

load_dotenv("tests/.env")

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
PHONE = os.getenv("PHONE_NUMBER", "")


async def main():
    print(f"API_ID: {API_ID}")
    print(f"Phone: {PHONE}")
    
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    
    await client.connect()
    
    if not await client.is_user_authorized():
        print("\nSending code request...")
        await client.send_code_request(PHONE)
        print(f"Code sent to {PHONE}")
        
        code = input("\nEnter the code from Telegram: ").strip()
        
        try:
            await client.sign_in(PHONE, code)
        except Exception as e:
            if "Two-steps verification" in str(e) or "password" in str(e).lower():
                password = input("Enter 2FA password: ").strip()
                await client.sign_in(password=password)
            else:
                raise
    
    session_string = client.session.save()
    
    print("\n" + "=" * 60)
    print("SUCCESS!")
    print("=" * 60)
    print(f"\nSESSION_STRING={session_string}")
    print("=" * 60)
    
    # Update .env file
    env_path = "tests/.env"
    with open(env_path, "r") as f:
        content = f.read()
    
    if "SESSION_STRING=" in content:
        lines = content.split("\n")
        new_lines = []
        for line in lines:
            if line.startswith("SESSION_STRING="):
                new_lines.append(f"SESSION_STRING={session_string}")
            else:
                new_lines.append(line)
        content = "\n".join(new_lines)
    
    with open(env_path, "w") as f:
        f.write(content)
    
    print("\n.env updated!")
    
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())

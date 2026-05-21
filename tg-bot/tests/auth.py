#!/usr/bin/env python3
"""
Authentication script for Telethon.

Usage:
    Step 1: Request code
        py tests/auth.py --request-code
    
    Step 2: After receiving code in Telegram, complete auth
        py tests/auth.py --code 12345
    
    If you have 2FA password:
        py tests/auth.py --code 12345 --password yourpassword
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telethon import TelegramClient
from telethon.sessions import StringSession
from dotenv import load_dotenv

# Load env
load_dotenv("tests/.env")

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
PHONE = os.getenv("PHONE_NUMBER", "")


async def request_code():
    """Send code request to Telegram."""
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()
    
    result = await client.send_code_request(PHONE)
    print(f"Code sent to {PHONE}")
    print(f"Phone code hash: {result.phone_code_hash}")
    
    # Save hash for next step
    with open("tests/.phone_code_hash", "w") as f:
        f.write(result.phone_code_hash)
    
    print("\nNext step: py tests/auth.py --code <CODE_FROM_TELEGRAM>")
    
    await client.disconnect()


async def complete_auth(code: str, password: str = None):
    """Complete authentication with the code."""
    # Read phone code hash
    try:
        with open("tests/.phone_code_hash", "r") as f:
            phone_code_hash = f.read().strip()
    except FileNotFoundError:
        print("Error: Run --request-code first")
        return
    
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()
    
    try:
        await client.sign_in(PHONE, code, phone_code_hash=phone_code_hash)
    except Exception as e:
        if "Two-steps verification" in str(e) or "password" in str(e).lower():
            if password:
                await client.sign_in(password=password)
            else:
                print("2FA is enabled. Run with --password YOUR_PASSWORD")
                await client.disconnect()
                return
        else:
            raise
    
    # Get session string
    session_string = client.session.save()
    
    print("\n" + "=" * 60)
    print("SUCCESS! Add this to tests/.env:")
    print(f"SESSION_STRING={session_string}")
    print("=" * 60)
    
    # Also update .env file automatically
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
    else:
        content += f"\nSESSION_STRING={session_string}\n"
    
    with open(env_path, "w") as f:
        f.write(content)
    
    print(f"\n.env file updated automatically!")
    
    # Cleanup
    try:
        os.remove("tests/.phone_code_hash")
    except:
        pass
    
    await client.disconnect()


def main():
    args = sys.argv[1:]
    
    if "--request-code" in args:
        asyncio.run(request_code())
    
    elif "--code" in args:
        try:
            code_idx = args.index("--code")
            code = args[code_idx + 1]
        except (ValueError, IndexError):
            print("Usage: py tests/auth.py --code 12345")
            return
        
        password = None
        if "--password" in args:
            try:
                pwd_idx = args.index("--password")
                password = args[pwd_idx + 1]
            except (ValueError, IndexError):
                pass
        
        asyncio.run(complete_auth(code, password))
    
    else:
        print(__doc__)


if __name__ == "__main__":
    main()

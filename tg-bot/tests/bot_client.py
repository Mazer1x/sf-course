"""
Telegram bot test client - wrapper around Telethon for easy bot interaction.
"""
import asyncio
from typing import Optional, Callable, Awaitable
from datetime import datetime, timedelta

from telethon import TelegramClient
from telethon.tl.types import (
    Message,
    ReplyInlineMarkup,
    KeyboardButtonCallback,
    KeyboardButtonRow,
)
from telethon.tl.functions.messages import GetBotCallbackAnswerRequest

from tests.config import TestSettings


settings = TestSettings()


class BotTestClient:
    """
    Test client for interacting with Telegram bot.
    
    Usage:
        async with BotTestClient(telethon_client, "bot_username") as bot:
            # Send /start and wait for response
            response = await bot.send_and_wait("/start")
            
            # Click inline button by text
            await bot.click_button("Начать")
            
            # Send text message and wait for response  
            response = await bot.send_and_wait("Мой бренд")
            
            # Assert response contains expected text
            assert "Чем вы занимаетесь" in response.text
    """
    
    def __init__(
        self,
        client: TelegramClient,
        bot_username: str,
        timeout: float = 10.0,
        button_delay: float = 0.5,
    ):
        self.client = client
        self.bot_username = bot_username
        self.timeout = timeout
        self.button_delay = button_delay
        self._last_message_id: Optional[int] = None
    
    async def __aenter__(self) -> "BotTestClient":
        return self
    
    async def __aexit__(self, *args) -> None:
        pass
    
    async def send_message(self, text: str) -> Message:
        """Send a text message to the bot."""
        msg = await self.client.send_message(self.bot_username, text)
        self._last_message_id = msg.id
        return msg
    
    async def wait_for_response(
        self,
        timeout: Optional[float] = None,
        condition: Optional[Callable[[Message], bool]] = None,
    ) -> Message:
        """
        Wait for bot response after last sent message.
        
        Args:
            timeout: Max time to wait (default: self.timeout)
            condition: Optional filter function for messages
        
        Returns:
            Bot's response message
        
        Raises:
            TimeoutError: If no response within timeout
        """
        timeout = timeout or self.timeout
        start_time = datetime.now()
        sent_msg_id = self._last_message_id or 0
        
        while datetime.now() - start_time < timedelta(seconds=timeout):
            # Get recent messages from bot
            messages = await self.client.get_messages(
                self.bot_username,
                limit=10,
            )
            
            for msg in messages:
                # Skip our own messages
                if msg.out:
                    continue
                
                # Bot response must have higher ID than our sent message
                if msg.id <= sent_msg_id:
                    continue
                
                # Apply custom condition if provided
                if condition and not condition(msg):
                    continue
                
                # Found valid response
                self._last_message_id = msg.id
                return msg
            
            await asyncio.sleep(0.5)
        
        raise TimeoutError(f"No bot response within {timeout}s")
    
    async def send_and_wait(
        self,
        text: str,
        timeout: Optional[float] = None,
    ) -> Message:
        """Send message and wait for bot response."""
        await self.send_message(text)
        await asyncio.sleep(0.2)  # Small delay for bot processing
        return await self.wait_for_response(timeout)
    
    async def get_inline_buttons(self, message: Message) -> list[list[dict]]:
        """
        Extract inline buttons from message.
        
        Returns:
            List of rows, each row is list of buttons with keys:
            - text: Button label
            - data: Callback data (if callback button)
        """
        if not message.reply_markup or not isinstance(message.reply_markup, ReplyInlineMarkup):
            return []
        
        rows = []
        for row in message.reply_markup.rows:
            buttons = []
            for btn in row.buttons:
                btn_info = {"text": btn.text}
                if isinstance(btn, KeyboardButtonCallback):
                    btn_info["data"] = btn.data.decode() if btn.data else None
                buttons.append(btn_info)
            rows.append(buttons)
        
        return rows
    
    async def click_button(
        self,
        button_text: str,
        message: Optional[Message] = None,
    ) -> Message:
        """
        Click inline button by its text label.
        
        Args:
            button_text: Text on the button to click
            message: Message containing buttons (default: last bot message)
        
        Returns:
            Bot's response after button click (may be edited message or new message)
        """
        if message is None:
            messages = await self.client.get_messages(self.bot_username, limit=1)
            message = messages[0]
        
        if not message.reply_markup:
            raise ValueError(f"Message has no buttons. Text: {message.text[:100]}")
        
        original_text = message.text
        original_id = message.id
        
        # Find button by text
        for row in message.reply_markup.rows:
            for btn in row.buttons:
                if btn.text == button_text:
                    if isinstance(btn, KeyboardButtonCallback):
                        # Click callback button
                        await self.client(GetBotCallbackAnswerRequest(
                            peer=self.bot_username,
                            msg_id=message.id,
                            data=btn.data,
                        ))
                        
                        await asyncio.sleep(self.button_delay)
                        
                        # Wait for response (edited message or new message)
                        return await self._wait_for_button_response(original_id, original_text)
                    else:
                        raise ValueError(f"Button '{button_text}' is not a callback button")
        
        # Button not found - list available buttons
        available = []
        for row in message.reply_markup.rows:
            for btn in row.buttons:
                available.append(btn.text)
        
        raise ValueError(
            f"Button '{button_text}' not found. "
            f"Available buttons: {available}"
        )
    
    async def _wait_for_button_response(
        self,
        original_id: int,
        original_text: str,
        timeout: Optional[float] = None,
    ) -> Message:
        """Wait for bot response after button click (handles both edit and new message)."""
        timeout = timeout or self.timeout
        start_time = datetime.now()
        
        while datetime.now() - start_time < timedelta(seconds=timeout):
            messages = await self.client.get_messages(self.bot_username, limit=5)
            
            for msg in messages:
                if msg.out:
                    continue
                
                # Check if original message was edited
                if msg.id == original_id and msg.text != original_text:
                    self._last_message_id = msg.id
                    return msg
                
                # Check for new message with higher ID
                if msg.id > original_id:
                    self._last_message_id = msg.id
                    return msg
            
            await asyncio.sleep(0.5)
        
        raise TimeoutError(f"No bot response within {timeout}s")
    
    async def click_button_by_data(
        self,
        callback_data: str,
        message: Optional[Message] = None,
    ) -> Message:
        """
        Click inline button by its callback_data.
        
        Args:
            callback_data: Callback data of the button
            message: Message containing buttons
        
        Returns:
            Bot's response after button click
        """
        if message is None:
            messages = await self.client.get_messages(self.bot_username, limit=1)
            message = messages[0]
        
        if not message.reply_markup:
            raise ValueError(f"Message has no buttons")
        
        original_text = message.text
        original_id = message.id
        
        for row in message.reply_markup.rows:
            for btn in row.buttons:
                if isinstance(btn, KeyboardButtonCallback):
                    data = btn.data.decode() if btn.data else ""
                    if data == callback_data:
                        await self.client(GetBotCallbackAnswerRequest(
                            peer=self.bot_username,
                            msg_id=message.id,
                            data=btn.data,
                        ))
                        await asyncio.sleep(self.button_delay)
                        return await self._wait_for_button_response(original_id, original_text)
        
        raise ValueError(f"Button with data '{callback_data}' not found")
    
    async def send_photo(
        self,
        path: str,
        caption: Optional[str] = None,
    ) -> Message:
        """Send a photo to the bot."""
        msg = await self.client.send_file(
            self.bot_username,
            path,
            caption=caption,
        )
        self._last_message_id = msg.id
        return msg
    
    async def send_voice(self, path: str) -> Message:
        """Send a voice message to the bot."""
        msg = await self.client.send_file(
            self.bot_username,
            path,
            voice_note=True,
        )
        self._last_message_id = msg.id
        return msg
    
    async def reset(self) -> Message:
        """Reset bot state by sending /start."""
        return await self.send_and_wait("/start")

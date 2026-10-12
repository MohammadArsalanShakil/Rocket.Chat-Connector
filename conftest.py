"""Tests always use a neutral mock workspace, never a developer's local account."""
import os
os.environ['ROCKET_CHAT_URL'] = 'https://chat.example.com'

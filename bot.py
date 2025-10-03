import os
import requests
import discord
from discord.ext import tasks
from datetime import datetime
import asyncio
import io

# ===== CONFIGURATION =====
# Get credentials from environment variables
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "123456789012345678"))

# The URL to fetch offsets from
OFFSETS_URL = "https://imtheo.lol/Offsets/Offsets.hpp"

# ===== DISCORD BOT SETUP =====
intents = discord.Intents.default()
client = discord.Client(intents=intents)

# Store the last known content to detect changes
last_known_content = ""
first_run = True

def fetch_offsets():
    """Fetch the current offsets from the website with proper error handling"""
    try:
        # Set headers to mimic a browser request :cite[2]
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'
        }
        
        response = requests.get(OFFSETS_URL, headers=headers, timeout=10)
        response.raise_for_status()  # Raise an exception for bad status codes
        
        return response.text
    except requests.exceptions.RequestException as e:
        print(f"Error fetching offsets: {e}")
        return None

def extract_version_info(content):
    """Extract version information from the offsets file"""
    lines = content.split('\n')
    version_info = {
        "roblox_version": "Unknown",
        "byfron_version": "???"
    }
    
    for line in lines:
        line_lower = line.lower()
        if "roblox version:" in line_lower:
            version_info["roblox_version"] = line.split(":")[1].strip() if ":" in line else "Unknown"
        elif "byfron version:" in line_lower:
            version_info["byfron_version"] = line.split(":")[1].strip() if ":" in line else "???"
    
    return version_info

def format_offsets_message(content):
    """Format the offsets in the specific style you want"""
    version_info = extract_version_info(content)
    
    # Start with the header comments
    formatted_lines = [
        f"// Roblox Version: {version_info['roblox_version']}",
        f"// Byfron Version: {version_info['byfron_version']}",
        ""
    ]
    
    # Include all lines from the content
    lines = content.split('\n')
    for line in lines:
        # Skip the version comment lines since we already extracted them
        line_lower = line.lower()
        if "roblox version:" in line_lower or "byfron version:" in line_lower:
            continue
        formatted_lines.append(line)
    
    return '\n'.join(formatted_lines), version_info

def split_content_for_discord(content, max_length=1900):
    """Split content into chunks that fit within Discord's message limit"""
    if len(content) <= max_length:
        return [content]
    
    chunks = []
    lines = content.split('\n')
    current_chunk = []
    current_length = 0
    
    for line in lines:
        line_length = len(line) + 1
        if current_length + line_length > max_length and current_chunk:
            chunks.append('\n'.join(current_chunk))
            current_chunk = [line]
            current_length = line_length
        else:
            current_chunk.append(line)
            current_length += line_length
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks

async def check_for_updates():
    """Check if the offsets file has been updated"""
    global last_known_content, first_run
    
    current_content = fetch_offsets()
    
    if current_content is None:
        return None, None
    
    # Check if content has changed or it's the first run
    if current_content != last_known_content or first_run:
        formatted_message, version_info = format_offsets_message(current_content)
        
        # Update stored content
        last_known_content = current_content
        first_run = False
        
        return formatted_message, version_info
        
    return None, None

@client.event
async def on_ready():
    print(f'✅ Logged in as {client.user}')
    print('🤖 Bot is ready to monitor offsets!')
    
    # Start the monitoring task
    monitor_offsets.start()

@tasks.loop(minutes=60)  # Check every hour - adjust as needed
async def monitor_offsets():
    """Task to periodically check for offset updates"""
    channel = client.get_channel(CHANNEL_ID)
    
    if channel:
        new_content, version_info = await check_for_updates()
        
        if new_content:
            # Create embed for nicer formatting
            embed = discord.Embed(
                title="🔧 Offsets Updated!",
                description=f"New offsets detected for Roblox version",
                color=0x00ff00,
                timestamp=datetime.now()
            )
            embed.add_field(name="Roblox Version", value=version_info['roblox_version'], inline=True)
            embed.add_field(name="Byfron Version", value=version_info['byfron_version'], inline=True)
            
            # Send the embed first
            await channel.send(embed=embed)
            
            # Send as file to avoid length limits
            file_content = io.BytesIO(new_content.encode('utf-8'))
            await channel.send(file=discord.File(file_content, filename="Offsets.hpp"))
            
            print(f"📨 Posted updated offsets for {version_info['roblox_version']}")

@client.event
async def on_message(message):
    # Ignore messages from the bot itself
    if message.author == client.user:
        return
    
    # Manual check command
    if message.content.lower() in ['!checkoffsets', '!offsets']:
        await message.channel.send("🔄 Checking for offset updates...")
        
        new_content, version_info = await check_for_updates()
        
        if new_content:
            embed = discord.Embed(
                title="Current Offsets",
                description=f"Roblox: {version_info['roblox_version']} | Byfron: {version_info['byfron_version']}",
                color=0x0099ff
            )
            await message.channel.send(embed=embed)
            
            # Send as file to avoid length limits
            file_content = io.BytesIO(new_content.encode('utf-8'))
            await message.channel.send(file=discord.File(file_content, filename="Offsets.hpp"))
        else:
            await message.channel.send("✅ No new offsets found since last check.")

# ===== KEEP-ALIVE FOR REPLIT =====
from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "🤖 Offset Monitor Bot is running!"

def run():
    app.run(host='0.0.0.0', port=5000)

def keep_alive():
    t = Thread(target=run)
    t.start()

# ===== START THE BOT =====
if __name__ == "__main__":
    keep_alive()
    client.run(BOT_TOKEN)

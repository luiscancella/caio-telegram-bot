import logging
import os
from dotenv import load_dotenv
from bot import TelegramBot

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# -5123572253

if __name__ == "__main__":
    token = os.getenv("TELEGRAM_API_KEY")
    chat_id = os.getenv("TELEGRAM_API_ID")
    
    if not token:
        raise ValueError("Defina TELEGRAM_API_KEY no arquivo .env")

    if not chat_id:
        raise ValueError("Defina TELEGRAM_API_ID no arquivo .env")

    bot = TelegramBot(token=token)
    bot.run()
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler


SAMPLE_VIDEO_URL = "https://filesamples.com/samples/video/mp4/sample_640x360.mp4"
BASE_DIR = Path(__file__).resolve().parent
SAMPLE_VIDEO_PATH = BASE_DIR / "videos" / "sample_640x360.mp4"

class TelegramBot:
    """A simple Telegram bot that responds to commands."""
    def __init__(self, token):
        self.application = ApplicationBuilder().token(token).build()

        start_handler = CommandHandler("start", self.start)
        self.application.add_handler(start_handler)

        id_handler = CommandHandler("id", self.send_chat_id)
        self.application.add_handler(id_handler)

        video_handler = CommandHandler("video", self.send_video_command)
        

        video_handler = CommandHandler("video", self.send_video_command)
        self.application.add_handler(video_handler)

        local_video_handler = CommandHandler("local", self.send_local_video_command)
        self.application.add_handler(local_video_handler)

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send a welcome message when the /start command is issued."""
        await update.effective_message.reply_text("Hello! I'm your Telegram bot. Vai pra esse link: https://t.me/+Q3_vuf5Ipig0Yjgx")

    async def send_chat_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send the chat ID when the /id command is issued."""
        chat_id = update.effective_chat.id
        await update.effective_message.reply_text(f"Your chat ID is: {chat_id}")

    async def send_video_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send a sample video from URL when the /video command is issued."""
        await update.effective_message.reply_video(
            video=SAMPLE_VIDEO_URL,
            caption="Aqui vai um vídeo por URL 🎬",
        )

    async def send_local_video_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send a local sample video when the /local command is issued."""
        if not SAMPLE_VIDEO_PATH.exists():
            await update.effective_message.reply_text(
                f"Vídeo não encontrado em: {SAMPLE_VIDEO_PATH}"
            )
            return

        with SAMPLE_VIDEO_PATH.open("rb") as video_file:
            await update.effective_message.reply_video(
                video=video_file,
                caption="Aqui vai um vídeo local 🎬",
            )

    # =================

    def send_message(self, chat_id: int, text: str):
        """Send a message to a specific chat ID."""
        self.application.bot.send_message(chat_id=chat_id, text=text)

    def send_video(self, chat_id: int, video_path: Path, caption: str = ""):
        """Send a video to a specific chat ID."""
        if not video_path.exists():
            logging.error(f"Vídeo não encontrado: {video_path}")
            return

        with video_path.open("rb") as video_file:
            self.application.bot.send_video(
                chat_id=chat_id,
                video=video_file,
                caption=caption,
            )

    def run(self):
        """Start the bot and begin polling for updates."""
        logging.info("Bot is running...")
        self.application.run_polling()
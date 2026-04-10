import logging
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from typing import Any
from zoneinfo import ZoneInfo
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import ChatMigrated
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from config import BotConfig
from scheduled_content import ScheduledContentStore

logger = logging.getLogger(__name__)

ADMIN_VIDEO_WAITING_FILE = 1
ADMIN_VIDEO_WAITING_DATETIME = 2
ADMIN_VIDEO_WAITING_DESCRIPTION = 3

class NutritionContentBot:
    """Bot para vendas de conteúdo e agendamento de vídeos de nutrição."""

    def __init__(self, config: BotConfig):
        self.config = config
        self.timezone = ZoneInfo(config.timezone)
        self.store = ScheduledContentStore(
            Path(__file__).resolve().parent / "data" / "scheduled_posts.json"
        )

        self.application = ApplicationBuilder().token(config.token).build()
        self._register_handlers()
        self.application.post_init = self._post_init

    def _register_handlers(self) -> None:
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("id", self.send_chat_id))
        self.application.add_handler(CommandHandler("admin", self.admin_command))

        self.application.add_handler(CallbackQueryHandler(self.shop_callback, pattern=r"^shop:"))
        self.application.add_handler(CallbackQueryHandler(self.admin_callback, pattern=r"^admin:"))
        self.application.add_handler(CallbackQueryHandler(self.admin_confirm_callback,pattern=r"^admin_video:(confirm|cancel)$",))


        admin_filter = filters.User(user_id=list(self.config.admin_ids))
        new_video_conv = ConversationHandler(
            entry_points=[
                CommandHandler("novo_video", self.admin_new_video_start, filters=admin_filter),
                CallbackQueryHandler(self.admin_new_video_start, pattern=r"^admin_video:create$")
            ],
            states={
                ADMIN_VIDEO_WAITING_FILE: [
                    MessageHandler(
                        (filters.VIDEO | filters.Document.VIDEO) & ~filters.COMMAND,
                        self.admin_receive_video,
                    )
                ],
                ADMIN_VIDEO_WAITING_DATETIME: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND,
                        self.admin_receive_datetime,
                    )
                ],
                ADMIN_VIDEO_WAITING_DESCRIPTION: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND,
                        self.admin_receive_description,
                    )
                ],
            },
            fallbacks=[CommandHandler("cancelar", self.admin_cancel_video)],
        )
        self.application.add_handler(new_video_conv)

    async def _post_init(self, _: ContextTypes.DEFAULT_TYPE) -> None:
        if self.application.job_queue is None:
            logger.error(
                "JobQueue indisponível. Instale python-telegram-bot[job-queue] para habilitar agendamentos."
            )
            return

        pending = self.store.load()
        now = datetime.now(self.timezone)
        for item in pending:
            try:
                when = datetime.fromisoformat(item["send_at"]).astimezone(self.timezone)
                if when > now:
                    self._schedule_post(item)
                else:
                    self.store.remove(item["id"])
            except Exception as exc:
                logger.warning("Falha ao restaurar agendamento %s: %s", item, exc)

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if user_id in self.config.admin_ids:
            await update.effective_message.reply_text(
                "Painel admin ativo. Use /admin para ver os comandos."
            )
            return

        keyboard = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("Quero comprar conteúdos", callback_data="shop:buy")],
            ]
        )
        await update.effective_message.reply_text(
            "Olá! Quer acesso aos conteúdos safadinhos?",
            reply_markup=keyboard,
        )

    async def shop_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        await query.answer()

        if query.data == "shop:buy":
            keyboard = InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("Sim, quero pacote extra", callback_data="shop:add_extra")],
                    [InlineKeyboardButton("Não, só o plano principal", callback_data="shop:no_extra")],
                ]
            )
            await query.message.reply_text(
                "Deseja adicionar R$ 19,90 para ter acesso a mais de 1k de fotos e vídeos?",
                reply_markup=keyboard,
            )
            return

        if query.data == "shop:add_extra":
            await query.message.reply_text(
                "Top! Seguem os links de pagamento:\n"
                f"• Plano principal: {self.config.payment_link_basic}\n"
                f"• Pacote extra: {self.config.payment_link_extra}"
            )
            return

        if query.data == "shop:no_extra":
            keyboard = InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("Mudei de ideia, quero o extra!", callback_data="shop:add_extra")],
                ]
            )
            await query.message.reply_text(
                "Ótimo! Link de pagamento do plano principal:\n"
                f"{self.config.payment_link_basic}"
            )
            return

    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        # Check if command is in a group chat - if so, try to delete the command message and ignore
        if update.effective_chat.id < 0:
            try:
                await update.effective_message.delete()
                await self.application.bot.send_message(
                    chat_id=update.effective_user.id,
                    text=f"Comando admin só pode ser usado em chats privados.",
                )
            except Exception:
                logger.error("Falha ao deletar mensagem de comando admin em chat %s (%s)", update.effective_chat.title, update.effective_chat.id)
            finally:
                logger.warning(f"User {update.effective_user.name} ({update.effective_user.id}) tentou acessar painel admin em chat {update.effective_chat.title} ({update.effective_chat.id}). Ignorando.")
            return

        # Check if user is admin
        if update.effective_user.id not in self.config.admin_ids:
            await update.effective_message.reply_text("Você não tem permissão de admin.")
            return

        # Build admin commands and management options
        keyboard = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("Criar novo vídeo agendado", callback_data="admin_video:create")],
            ]
        )

        await update.effective_message.reply_text(
            "Bem-vindo ao painel de administração! Use os botões abaixo para gerenciar o conteúdo agendado.\n"
            "Desenvolvido por Luís Cancella. @luiscancella",
            reply_markup=keyboard,
        )

    async def admin_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        await query.answer()

        if query.from_user.id not in self.config.admin_ids:
            await query.message.reply_text("Você não tem permissão de admin.")
            return

        if query.data == "admin:manage_videos":
            await query.message.reply_text(
                "Funcionalidade de gerenciamento ainda não implementada."
            )
            return

    async def admin_new_video_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id

        if user_id not in self.config.admin_ids:
            target_message = update.effective_message
            if update.callback_query:
                await update.callback_query.answer("Sem permissão", show_alert=True)
                target_message = update.callback_query.message

            if target_message:
                await target_message.reply_text("Você não tem permissão de admin.")
            return ConversationHandler.END

        if update.callback_query:
            await update.callback_query.answer()

        context.user_data["draft_video"] = {}
        await update.effective_message.reply_text(
            "Envie o vídeo agora (arquivo ou vídeo nativo do Telegram)."
        )
        return ADMIN_VIDEO_WAITING_FILE

    async def admin_receive_video(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        file_id = None
        if update.effective_message.video:
            file_id = update.effective_message.video.file_id
        elif update.effective_message.document and (update.effective_message.document.mime_type or "").startswith("video/"):
            file_id = update.effective_message.document.file_id

        if not file_id:
            await update.effective_message.reply_text(
                "Não consegui identificar o vídeo. Envie novamente."
            )
            return ADMIN_VIDEO_WAITING_FILE

        context.user_data["draft_video"] = {"file_id": file_id}
        await update.effective_message.reply_text(
            "Agora envie a data/hora de disparo no formato DD/MM/AAAA HH:MM.\n"
            "Exemplo: 01/04/2026 08:30"
        )
        return ADMIN_VIDEO_WAITING_DATETIME

    async def admin_receive_datetime(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        raw_text = (update.effective_message.text or "").strip()
        try:
            local_dt = datetime.strptime(raw_text, "%d/%m/%Y %H:%M")
            send_at = local_dt.replace(tzinfo=self.timezone)
            if send_at <= datetime.now(self.timezone):
                raise ValueError("Horário deve ser futuro")
        except ValueError:
            await update.effective_message.reply_text(
                "Data inválida. Use DD/MM/AAAA HH:MM e horário futuro."
            )
            return ADMIN_VIDEO_WAITING_DATETIME

        draft = context.user_data.get("draft_video", {})
        draft["send_at"] = send_at.isoformat()
        context.user_data["draft_video"] = draft

        await update.effective_message.reply_text("Agora envie a descrição/caption do vídeo.")
        return ADMIN_VIDEO_WAITING_DESCRIPTION

    async def admin_receive_description(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        draft = context.user_data.get("draft_video", {})
        description = (update.effective_message.text or "").strip()
        if not description:
            await update.effective_message.reply_text("Descrição vazia. Envie novamente.")
            return ADMIN_VIDEO_WAITING_DESCRIPTION

        draft["caption"] = description
        context.user_data["draft_video"] = draft

        send_at_local = datetime.fromisoformat(draft["send_at"]).astimezone(self.timezone)
        keyboard = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("Confirmar agendamento", callback_data="admin_video:confirm")],
                [InlineKeyboardButton("Cancelar", callback_data="admin_video:cancel")],
            ]
        )

        await update.effective_message.reply_text(
            "Confirma o agendamento?\n"
            f"• Envio: {send_at_local.strftime('%d/%m/%Y %H:%M')}\n"
            f"• Grupo principal: {self.config.main_group_id}\n"
            f"• Descrição: {description}",
            reply_markup=keyboard,
        )
        return ConversationHandler.END

    async def admin_confirm_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        await query.answer()

        if query.from_user.id not in self.config.admin_ids:
            await query.message.reply_text("Você não tem permissão de admin.")
            return

        if query.data == "admin_video:cancel":
            context.user_data.pop("draft_video", None)
            await query.message.reply_text("Agendamento cancelado.")
            return

        draft = context.user_data.get("draft_video")
        if not draft or not draft.get("file_id") or not draft.get("send_at"):
            await query.message.reply_text("Fluxo expirado. Rode /novo_video novamente.")
            return

        post_id = str(uuid4())
        payload = {
            "id": post_id,
            "file_id": draft["file_id"],
            "caption": draft.get("caption", ""),
            "send_at": draft["send_at"],
            "created_by": query.from_user.id,
        }

        self.store.add(payload)
        scheduled = self._schedule_post(payload)
        if not scheduled:
            self.store.remove(post_id)
            await query.message.reply_text(
                "Não foi possível agendar agora! Erro no servidor, tente novamente mais tarde."
            )
            return

        context.user_data.pop("draft_video", None)

        send_at_local = datetime.fromisoformat(payload["send_at"]).astimezone(self.timezone)
        await query.message.reply_text(
            text=f"Vídeo agendado com sucesso para {send_at_local.strftime('%d/%m/%Y %H:%M')}."
        )

    async def admin_cancel_video(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        context.user_data.pop("draft_video", None)
        await update.effective_message.reply_text("Fluxo cancelado.")
        return ConversationHandler.END

    def _schedule_post(self, payload: dict[str, Any]) -> bool:
        if self.application.job_queue is None:
            logger.error(
                "Tentativa de agendamento sem JobQueue. post_id=%s",
                payload.get("id"),
            )
            return False

        send_at = datetime.fromisoformat(payload["send_at"]).astimezone(self.timezone)
        delay_seconds = (send_at - datetime.now(self.timezone)).total_seconds()
        if delay_seconds <= 0:
            return False

        self.application.job_queue.run_once(
            self._publish_scheduled_video,
            when=delay_seconds,
            data=payload,
            name=f"scheduled-video-{payload['id']}",
        )
        return True

    async def _publish_scheduled_video(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        payload = context.job.data
        try:
            await context.bot.send_video(
                chat_id=self.config.main_group_id,
                video=payload["file_id"],
                caption=payload.get("caption", ""),
            )
        except ChatMigrated as exc:
            logger.warning(
                "Grupo principal migrou para supergrupo. Atualizando chat_id de %s para %s",
                self.config.main_group_id,
                exc.new_chat_id,
            )
            self.config.main_group_id = exc.new_chat_id
            await context.bot.send_video(
                chat_id=self.config.main_group_id,
                video=payload["file_id"],
                caption=payload.get("caption", ""),
            )
        except Exception:
            logger.exception(
                "Falha ao enviar vídeo agendado. post_id=%s",
                payload.get("id"),
            )
            return

        self.store.remove(payload["id"])
        logger.info("Vídeo enviado para grupo principal. post_id=%s", payload["id"])

    async def send_chat_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        print(f"User {update.effective_user.id} requested chat ID in chat {update.effective_chat.id}")
        await update.effective_message.reply_text(f"Chat ID: {update.effective_chat.id}")

    def run(self) -> None:
        logger.info("Bot em execução...")
        self.application.run_polling()
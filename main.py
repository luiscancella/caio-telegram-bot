import logging
import os
from dotenv import load_dotenv
from config import BotConfig
from bot import NutritionContentBot

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

def _parse_admin_ids(raw_admin_ids: str) -> set[int]:
    admin_ids: set[int] = set()
    for chunk in raw_admin_ids.split(","):
        value = chunk.strip()
        if not value:
            continue
        admin_ids.add(int(value))
    return admin_ids


if __name__ == "__main__":
    token = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_API_KEY")
    raw_admin_ids = os.getenv("TELEGRAM_ADMIN_IDS") or os.getenv("TELEGRAM_ADMIN_ID", "")
    main_group_id = os.getenv("TELEGRAM_MAIN_GROUP_ID") or os.getenv("TELEGRAM_API_ID")
    payment_link_basic = os.getenv("PAYMENT_LINK_BASIC")
    payment_link_extra = os.getenv("PAYMENT_LINK_EXTRA")
    timezone = os.getenv("BOT_TIMEZONE", "America/Sao_Paulo")

    if not token:
        raise ValueError("Defina TELEGRAM_BOT_TOKEN no arquivo .env")

    if not raw_admin_ids:
        raise ValueError("Defina TELEGRAM_ADMIN_IDS no arquivo .env")

    if not main_group_id:
        raise ValueError("Defina TELEGRAM_MAIN_GROUP_ID no arquivo .env")

    if not payment_link_basic:
        raise ValueError("Defina PAYMENT_LINK_BASIC no arquivo .env")

    if not payment_link_extra:
        raise ValueError("Defina PAYMENT_LINK_EXTRA no arquivo .env")

    config = BotConfig(
        token=token,
        admin_ids=_parse_admin_ids(raw_admin_ids),
        main_group_id=int(main_group_id),
        payment_link_basic=payment_link_basic,
        payment_link_extra=payment_link_extra,
        timezone=timezone,
    )

    bot = NutritionContentBot(config=config)
    bot.run()
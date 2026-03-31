from dataclasses import dataclass

@dataclass
class BotConfig:
    token: str
    admin_ids: set[int]
    main_group_id: int
    payment_link_basic: str
    payment_link_extra: str
    timezone: str = "America/Sao_Paulo"
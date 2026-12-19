from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Ha, boshlaymiz", callback_data="start_yes")]
    ])


def color_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⚫ Qora", callback_data="color:#000000"),
            InlineKeyboardButton(text="🔵 Ko'k", callback_data="color:#0000FF"),
        ],
        [
            InlineKeyboardButton(text="🟢 Yashil", callback_data="color:#008000"),
            InlineKeyboardButton(text="🔴 Qizil", callback_data="color:#FF0000"),
        ],
        [
            InlineKeyboardButton(text="🟣 Binafsha", callback_data="color:#800080"),
            InlineKeyboardButton(text="🟠 To'q sariq", callback_data="color:#FF8C00"),
        ],
    ])


def bg_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⬜ Oq fon", callback_data="bg:white"),
            InlineKeyboardButton(text="⬛ Qora fon", callback_data="bg:black"),
        ],
        [
            InlineKeyboardButton(text="🔲 Shaffof fon", callback_data="bg:transparent"),
        ],
    ])


def upsell_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎨 Ha, dizaynli qilaman", callback_data="upsell_yes"),
            InlineKeyboardButton(text="❌ Yo'q, rahmat", callback_data="upsell_no"),
        ]
    ])


def admin_receipt_keyboard(user_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"admin_ok:{user_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"admin_no:{user_id}"),
        ]
    ])


def design_type_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🧊 3D Dizayn", callback_data="design_type:3D"),
            InlineKeyboardButton(text="🎨 2D Dizayn", callback_data="design_type:2D"),
        ]
    ])


def template_select_keyboard(template_key: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Shu dizaynni tanlash", callback_data=f"template_select:{template_key}")]
    ])
import os
import asyncio
from motion_qr import generate_motion_qr
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, FSInputFile

from keyboards import (
    start_keyboard, color_keyboard, bg_keyboard, upsell_keyboard,
    admin_receipt_keyboard, design_type_keyboard, template_select_keyboard
)
from qr_generator import TEMPLATES, make_qr, paste_2d, paste_3d
from database import save_link, update_payment, update_design, get_user

from aiogram.exceptions import TelegramBadRequest

router = Router()


class Form(StatesGroup):
    waiting_link = State()
    waiting_color = State()
    waiting_bg = State()
    waiting_receipt = State()


def _is_admin(user_id: int) -> bool:
    return user_id == int(os.getenv("ADMIN_ID", "0"))


# ============ /start ============
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Salom! 👋 Men QR kod yasaydigan botman.\n"
        "Menga link yuborsang, senga chiroyli QR kod yasab beraman. Bepul!\n"
        "Davom etamizmi?",
        reply_markup=start_keyboard()
    )


@router.callback_query(F.data == "start_yes")
async def start_yes(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Link yoki matnni yuboring:\nMasalan: https://t.me/..."
    )
    await state.set_state(Form.waiting_link)
    await callback.answer()


# ============ Link ============
@router.message(Form.waiting_link)
async def got_link(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text:
        await message.answer("Iltimos, matn yoki link yuboring.")
        return
    await state.update_data(link=text)
    await message.answer("QR kodning rangini tanlang:", reply_markup=color_keyboard())
    await state.set_state(Form.waiting_color)


# ============ Rang ============
@router.callback_query(F.data.startswith("color:"))
async def got_color(callback: CallbackQuery, state: FSMContext):
    await callback.answer()  # BIRINCHI!

    color = callback.data.split(":", 1)[1]
    await state.update_data(color=color)
    await state.set_state(Form.waiting_bg)

    try:
        await callback.message.edit_text(
            "Fon qanday bo'lsin?",
            reply_markup=bg_keyboard()
        )
    except TelegramBadRequest:
        pass


# ============ Fon + Bepul QR ============
@router.callback_query(F.data.startswith("bg:"))
async def got_bg(callback: CallbackQuery, state: FSMContext):
    bg = callback.data.split(":", 1)[1]
    data = await state.get_data()
    link = data.get("link")
    color = data.get("color")

    if color == "#000000" and bg == "black":
        await callback.answer(
            "Qora rang + qora fon = ko'rinmaydi! Boshqa kombinatsiya tanlang.",
            show_alert=True
        )
        return

    await callback.message.edit_text("QR yasalyapti... ⏳")
    await callback.answer()

    try:
        qr_img = make_qr(link, color, bg)
        os.makedirs("temp", exist_ok=True)
        qr_path = f"temp/qr_{callback.from_user.id}.png"
        qr_img.save(qr_path)

        await callback.message.answer_photo(
            FSInputFile(qr_path),
            caption="Mana sizning QR kodingiz! ✅"
        )
    except Exception as e:
        await callback.message.answer(f"Xatolik yuz berdi: {e}")
        return

    await callback.message.answer(
        "Xohlaysizmi, shu QR ni bundan ham chiroyliroq, dizaynli qilib beraylik? 😍 "
        "Faqat 5 000 so'm.",
        reply_markup=upsell_keyboard()
    )

    await save_link(callback.from_user.id, callback.from_user.username, link)

    try:
        os.remove(qr_path)
    except:
        pass


# ============ Upsell ============
@router.callback_query(F.data == "upsell_no")
async def upsell_no(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Rahmat! 🙏 Foydalanilganingiz uchun tashakkur!\n"
        "Yana QR kerak bo'lsa /start ni bosing."
    )
    await state.clear()
    await callback.answer()
@router.callback_query(F.data == "upsell_yes")
async def upsell_yes(callback: CallbackQuery, state: FSMContext):
    card_number = os.getenv("CARD_NUMBER", "8600 XXXX XXXX XXXX")
    card_holder = os.getenv("CARD_HOLDER", "Ism Familiya")
    await callback.message.edit_text(
        f"5 000 so'mni shu kartaga tashlang:\n"
        f"<code>{card_number}</code> — {card_holder}\n\n"
        f"Keyin chekni rasm qilib shu yerga yuboring.",
        parse_mode="HTML"
    )
    await state.set_state(Form.waiting_receipt)
    await callback.answer()


# ============ Chek qabul qilish ============
@router.message(Form.waiting_receipt, F.photo)
async def got_receipt(message: Message, state: FSMContext, bot: Bot):
    admin_id = int(os.getenv("ADMIN_ID"))
    file_id = message.photo[-1].file_id

    await message.answer("Chek qabul qilindi! Tekshiruvdan keyin xabar beramiz. ⏳")

    username = message.from_user.username or f"ID:{message.from_user.id}"

    try:
        await bot.send_photo(
            admin_id,
            file_id,
            caption=(
                f"🔔 Yangi to'lov!\n"
                f"Foydalanuvchi: @{username}\n"
                f"User ID: <code>{message.from_user.id}</code>\n"
                f"Summa: 5 000 so'm\n"
                f"Holat: kutilmoqda"
            ),
            parse_mode="HTML",
            reply_markup=admin_receipt_keyboard(message.from_user.id)
        )
    except Exception as e:
        await message.answer(f"Adminga yuborishda xatolik: {e}")
        return

    await state.clear()


@router.message(Form.waiting_receipt)
async def got_receipt_invalid(message: Message):
    await message.answer("Iltimos, chekni rasm (photo) qilib yuboring. 📸")


# ============ Admin: Tasdiqlash / Rad etish ============
@router.callback_query(F.data.startswith("admin_ok:"))
async def admin_ok(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    user_id = int(callback.data.split(":", 1)[1])
    await update_payment(user_id, "paid")

    try:
        await callback.message.edit_caption(
            caption=(callback.message.caption or "") + "\n\n✅ TASDIQLANDI"
        )
    except:
        pass

    try:
        await bot.send_message(
            user_id,
            "To'lov tasdiqlandi! ✅ Endi dizayn tanlang.",
            reply_markup=design_type_keyboard()
        )
    except Exception as e:
        await callback.answer(f"Foydalanuvchiga xabar yuborib bo'lmadi: {e}", show_alert=True)

    await callback.answer("Tasdiqlandi")


@router.callback_query(F.data.startswith("admin_no:"))
async def admin_no(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    user_id = int(callback.data.split(":", 1)[1])
    await update_payment(user_id, "rejected")

    try:
        await callback.message.edit_caption(
            caption=(callback.message.caption or "") + "\n\n❌ RAD ETILDI"
        )
    except:
        pass

    try:
        await bot.send_message(
            user_id,
            "To'lov tasdiqlanmadi. Iltimos qayta urinib ko'ring."
        )
    except:
        pass

    await callback.answer("Rad etildi")


# ============ Dizayn turi tanlash ============
@router.callback_query(F.data.startswith("design_type:"))
async def design_type(callback: CallbackQuery):
    dt = callback.data.split(":", 1)[1]

    user = await get_user(callback.from_user.id)
    if not user or user[4] != "paid":
        await callback.answer("To'lov tasdiqlanmagan!", show_alert=True)
        return

    title = "🧊 3D dizaynlar:" if dt == "3D" else "🎨 2D dizaynlar:"
    await callback.message.edit_text(title)
    await callback.answer()
    found = False
    for key, tpl in TEMPLATES.items():
        if tpl["category"] != dt:
            continue
        found = True
        try:
            await callback.message.answer_photo(
                FSInputFile(tpl["file"]),
                caption=f"<b>{tpl['name']}</b>",
                parse_mode="HTML",
                reply_markup=template_select_keyboard(key)
            )
        except Exception as e:
            await callback.message.answer(f"⚠️ {tpl['name']} — rasm topilmadi ({e})")

    if not found:
        await callback.message.answer("Bu turdagi dizaynlar topilmadi.")


# ============ Shablon tanlash → Dizaynli QR ============
# ============ Shablon tanlash → Motion dizaynli QR ============
@router.callback_query(F.data.startswith("template_select:"))
async def template_select(callback: CallbackQuery):
    user = await get_user(callback.from_user.id)
    if not user or user[4] != "paid":
        await callback.answer("To'lov tasdiqlanmagan!", show_alert=True)
        return

    await callback.answer("Motion animatsiya yasalyapti... ⏳")
    template_key = callback.data.split(":", 1)[1]

    link = user[2]
    tpl = TEMPLATES.get(template_key)
    if not tpl:
        await callback.answer("Dizayn topilmadi!", show_alert=True)
        return

    try:
        await callback.message.edit_caption(
            caption=(callback.message.caption or "") + "\n\n⏳ Motion animatsiya tayyorlanmoqda..."
        )
    except TelegramBadRequest:
        pass

    status_msg = await callback.message.answer(
        "⏳ Motion animatsiya tayyorlanmoqda (2–5 soniya)..."
    )

    output_base = f"temp/motion_{callback.from_user.id}_{template_key}"
    anim_path = None
    try:
        os.makedirs("temp", exist_ok=True)

        anim_path = await asyncio.to_thread(
            generate_motion_qr,
            tpl["file"],
            link,
            tpl["color"],
            output_base,
            tpl["category"],
        )

        try:
            await status_msg.delete()
        except Exception:
            pass

        caption = (
            "Mana sizning motion dizaynli QR kodingiz! 🎉\n"
            "QR markazda barqaror — skanerlash uchun qulay.\n"
            "Yana QR kerak bo'lsa /start ni bosing."
        )

        try:
            await callback.message.answer_animation(
                FSInputFile(anim_path),
                caption=caption
            )
        except TelegramBadRequest:
            # Agar animatsiya sifatida yuborilmasa — hujjat qilib yuboramiz
            await callback.message.answer_document(
                FSInputFile(anim_path),
                caption=caption
            )

        await update_design(callback.from_user.id, template_key)

    except Exception as e:
        try:
            await status_msg.delete()
        except Exception:
            pass
        await callback.message.answer(f"Xatolik yuz berdi: {e}")
    finally:
        for p in [anim_path, f"{output_base}.static.png"]:
            if p:
                try:
                    os.remove(p)
                except Exception:
                    pass
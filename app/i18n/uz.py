TEXTS = {
    # --- customer: general ---
    "welcome": "Assalomu alaykum! Bu <b>{shop}</b>.\nKatalogni ko'ring, savatni to'ldiring va bir necha bosishda buyurtma bering.",
    "menu_title": "Asosiy menyu",
    "btn_catalog": "🛍 Katalog",
    "btn_cart": "🛒 Savat",
    "btn_orders": "📦 Buyurtmalarim",
    "btn_language": "🌐 Til",
    "btn_help": "❓ Yordam",
    "btn_back": "⬅️ Orqaga",
    "btn_menu": "🏠 Menyu",
    "btn_add": "➕ Savatga qo'shish",
    "btn_checkout": "✅ Buyurtma berish",
    "btn_clear": "🗑 Savatni tozalash",
    "btn_confirm": "✅ Tasdiqlash",
    "btn_cancel": "✖️ Bekor qilish",
    "btn_share_phone": "📱 Raqamimni yuborish",
    "btn_search": "🔎 Qidirish",
    "btn_search_again": "🔎 Yana qidirish",
    "btn_categories": "⬅️ Bo'limlar",
    "btn_in_cart": "Savatda: {qty}",
    "btn_cart_total": "🛒 Savat ({count}) · {total}",
    "btn_continue": "⬅️ Xaridni davom ettirish",
    "search_results": "<b>Qidiruv: {query}</b>\nTopildi: {count}. Ochish uchun mahsulotni bosing:",
    "search_more": "Birinchi {shown} tasi ko'rsatildi. Qolganini ko'rish uchun so'rovni aniqlashtiring.",
    "btn_webapp": "🛍 Tanlash va buyurtma berish",
    "webapp_hint": "Yozish maydoni ostidagi «🛍 Tanlash va buyurtma berish» tugmasi butun katalogni rasmlari bilan ochadi.",
    "webapp_bad": "Do'kondan savatni o'qib bo'lmadi. Uni qayta oching.",
    "webapp_skipped": "Ba'zi mahsulotlar endi mavjud emas, ular buyurtmadan olib tashlandi.",
    "webapp_nothing": "Bu mahsulotlar endi mavjud emas. Do'konni qayta oching.",
    "help": (
        "<b>Qanday ishlaydi</b>\n"
        "/start - asosiy menyu\n/katalog - mahsulotlarni ko'rish\n/qidirish - mahsulot qidirish\n/savat - savatingiz\n"
        "/buyurtmalarim - buyurtmalaringiz\n/til - tilni o'zgartirish\n/bekor - joriy amalni bekor qilish"
    ),
    "help_admin": (
        "\n\n<b>Admin</b>\n/orders - holat bo'yicha buyurtmalar\n/products - mahsulotlarni boshqarish\n"
        "/add_product - mahsulot qo'shish\n/edit_product - mahsulotni tahrirlash\n/categories - kategoriyalarni boshqarish\n"
        "/stats - buyurtmalar va tushum\n/broadcast - barcha foydalanuvchilarga xabar"
    ),
    # --- catalog / cart ---
    "catalog_title": "<b>Katalog</b>\nKategoriyani tanlang:",
    "catalog_empty": "Hozircha katalog bo'sh. Birozdan keyin qayta kiring.",
    "category_empty": "Bu kategoriyada hozircha mahsulot yo'q.",
    "product_card": "<b>{name}</b>\n{description}\n\n💰 {price}",
    "added_to_cart": "Savatga qo'shildi: {name}",
    "product_unavailable": "Kechirasiz, bu mahsulot endi mavjud emas.",
    "cart_title": "<b>Savatingiz</b>",
    "cart_empty": "Savatingiz bo'sh.",
    "cart_line": "{name} × {qty} = {sum}",
    "cart_total": "<b>Jami: {total}</b>",
    "cart_cleared": "Savat tozalandi.",
    "search_prompt": "Nima qidiryapsiz? Mahsulot yoki kategoriya nomini yuboring.",
    "search_invalid": "Qidirish uchun 2 dan 50 tagacha belgi yuboring (yoki /bekor).",
    "search_nothing": "«{query}» bo'yicha hech narsa topilmadi. Qisqaroq so'z bilan urinib ko'ring yoki katalogni oching.",
    # --- checkout ---
    "checkout_name": "Buyurtma (1/4)\nIsmingiz nima?",
    "checkout_phone": "Buyurtma (2/4)\nTelefon raqamingizni yuboring: yozing yoki tugmani bosing.",
    "checkout_address": "Buyurtma (3/4)\nYetkazib berish manzilini kiriting.",
    "checkout_payment": "Buyurtma (4/4)\nTo'lov usulini tanlang:",
    "payment_cash": "💵 Yetkazilganda naqd",
    "payment_card": "💳 Yetkazilganda karta orqali",
    "payment_transfer": "🏦 O'tkazma orqali",
    "checkout_receipt": (
        "<b>O'tkazma orqali to'lov</b>\n\n{details}\n\nTo'lov summasi: <b>{total}</b>\n\n"
        "So'ng to'lov chekining rasmi yoki PDF faylini shu chatga yuboring (yoki /bekor)."
    ),
    "receipt_invalid": "To'lov cheki rasm yoki PDF fayl ko'rinishida kerak. Iltimos, yuboring yoki /bekor.",
    "receipt_line": "\nChek: biriktirilgan",
    "checkout_summary": (
        "<b>Buyurtmani tasdiqlang</b>\n\n{items}\n\n<b>Jami: {total}</b>\n\n"
        "Ism: {name}\nTelefon: {phone}\nManzil: {address}\nTo'lov: {payment}{receipt}"
    ),
    "invalid_name": "Iltimos, 2 dan 60 tagacha belgidan iborat ism kiriting.",
    "invalid_phone": "Bu telefon raqamiga o'xshamaydi. Namuna: +998 90 123 45 67",
    "invalid_address": "Iltimos, 5 dan 200 tagacha belgidan iborat manzil kiriting.",
    "checkout_cancelled": "Buyurtma bekor qilindi. Savatingiz saqlanib qoldi.",
    "order_placed": (
        "✅ Rahmat! <b>#{id}</b> buyurtma qabul qilindi. Jami: {total}.\n"
        "Holati o'zgarganda shu yerda xabar beramiz."
    ),
    "cart_changed": "Savatingizdagi ba'zi mahsulotlar endi mavjud emas. Iltimos, savatni tekshiring.",
    # --- statuses and customer orders ---
    "status_new": "🆕 Yangi",
    "status_confirmed": "✅ Tasdiqlangan",
    "status_shipped": "🚚 Yo'lda",
    "status_delivered": "📬 Yetkazildi",
    "status_cancelled": "❌ Bekor qilingan",
    "order_status_update": "<b>#{id}</b> buyurtma: holati endi <b>{status}</b>.",
    "my_orders_title": "<b>Buyurtmalaringiz</b>",
    "my_orders_empty": "Sizda hali buyurtmalar yo'q.",
    "order_line": "#{id} · {status} · {total}",
    # --- language ---
    "language_prompt": "Tilni tanlang:",
    "language_set": "Til o'zgartirildi: o'zbekcha.",
    # --- generic ---
    "unknown_input": "Kechirasiz, tushunmadim. Iltimos, quyidagi menyudan foydalaning.",
    "unknown_command": "Noma'lum buyruq. /help ni sinab ko'ring.",
    "cancelled": "Bekor qilindi.",
    "stale_button": "Bu tugma eskirgan. Iltimos, menyuni qayta oching.",
    "no_permission": "Buning uchun ruxsatingiz yo'q.",
    "error_generic": "Nimadir xato ketdi. Birozdan keyin qayta urinib ko'ring.",
    "text_expected": "Iltimos, matnli xabar yuboring (yoki to'xtatish uchun /bekor).",
    "demo_note": "ℹ️ Bu demo do'kon. Iltimos, haqiqiy shaxsiy ma'lumotlarni kiritmang.",
    "demo_owner_header": "Do'kon egasi mana bunday xabar oladi:",
    "demo_limit": "Demo cheklovi: kuniga ko'pi bilan {n} ta buyurtma. Ertaga qayta urinib ko'ring.",
    "demo_buttons_inactive": "Demo: bu tugmalardan faqat do'kon egasi foydalana oladi.",
    # --- admin: orders ---
    "admin_new_order": "🔔 <b>Yangi buyurtma #{id}</b>\n\n{details}",
    "admin_order_card": (
        "<b>Buyurtma #{id}</b> · {status}\nYaratilgan: {created}\n"
        "Mijoz: {name} ({phone})\nManzil: {address}\nTo'lov: {payment}{receipt}\n\n"
        "{items}\n\n<b>Jami: {total}</b>"
    ),
    "admin_orders_title": "<b>Buyurtmalar</b>\nHolat bo'yicha saralash:",
    "filter_all": "Hammasi",
    "admin_orders_list": "<b>Buyurtmalar: {status}</b> (oxirgi {count} ta)\nOchish uchun buyurtmani bosing.",
    "admin_no_orders": "Buyurtmalar topilmadi.",
    "status_changed": "#{id} buyurtma holati: {status}.",
    "status_not_allowed": "Holatni bunday o'zgartirib bo'lmaydi.",
    "order_not_found": "Buyurtma topilmadi.",
    "btn_receipt": "🧾 Chek",
    "receipt_caption": "#{id} buyurtma uchun to'lov cheki",
    "receipt_missing": "Bu buyurtmada chek yo'q.",
    # --- admin: products ---
    "admin_products_title": "<b>Mahsulotlar</b> (do'konda ko'rsatish/yashirish uchun nomini bosing)",
    "btn_edit": "✏️ Tahrirlash",
    "product_toggled": "{name} endi {state}.",
    "state_on": "ko'rinadi",
    "state_off": "yashirilgan",
    "add_choose_category": "Yangi mahsulot: kategoriyani tanlang.",
    "add_name": "Mahsulot nomini yuboring.",
    "add_price": "Narxini yuboring, masalan 45000",
    "add_description": "Qisqacha tavsif yuboring.",
    "add_image": "Mahsulot rasmini yoki rasm havolasini (http/https) yuboring, o'tkazib yuborish uchun -.",
    "add_confirm": "Mahsulot saqlansinmi?\n\n{card}",
    "product_saved": "#{id} mahsulot saqlandi.",
    "invalid_price": "Narx noto'g'ri. Musbat son yuboring, masalan 45000",
    "invalid_text": "Iltimos, 1 dan 200 tagacha belgidan iborat matn yuboring.",
    "invalid_url": "Iltimos, to'g'ri http(s) havola yuboring yoki o'tkazib yuborish uchun -.",
    "no_categories": "Hali kategoriyalar yo'q. Avval /categories orqali qo'shing.",
    "edit_choose_product": "Tahrirlash uchun mahsulotni tanlang:",
    "edit_choose_field": "<b>{name}</b> tahrirlanmoqda. Nimani o'zgartirmoqchisiz?",
    "field_name": "Nomi",
    "field_price": "Narxi",
    "field_description": "Tavsifi",
    "field_image": "Rasmi",
    "field_category": "Kategoriyasi",
    "edit_ask_category": "Yangi kategoriyani tanlang:",
    "edit_ask_value": "Yangi qiymatni yuboring: {field}\n(rasm uchun: rasm yoki havola, - uni o'chiradi)",
    "image_photo": "Rasm biriktirilgan",
    "product_updated": "Mahsulot yangilandi.",
    "no_products": "Hali mahsulotlar yo'q.",
    "btn_delete": "🗑 O'chirish",
    "product_delete_confirm": "<b>{name}</b> do'kondan o'chirilsinmi? Oldingi buyurtmalardagi qatorlar saqlanib qoladi.",
    "product_deleted": "Mahsulot o'chirildi.",
    # --- admin: categories ---
    "admin_categories_title": (
        "<b>Kategoriyalar</b>\nNomini o'zgartirish uchun kategoriyani, o'chirish uchun 🗑 ni bosing. "
        "Faqat bo'sh kategoriyalarni o'chirish mumkin."
    ),
    "btn_add_category": "➕ Kategoriya qo'shish",
    "category_ask_en": "Kategoriya nomini ingliz tilida yuboring.",
    "category_ask_ru": "Kategoriya nomini rus tilida yuboring.",
    "category_ask_uz": "Kategoriya nomini o'zbek tilida yuboring yoki o'tkazib yuborish uchun -.",
    "category_rename_en": "<b>{name}</b> qayta nomlanmoqda. Yangi inglizcha nomni yuboring yoki saqlab qolish uchun -.",
    "category_rename_ru": "Yangi ruscha nomni yuboring yoki saqlab qolish uchun -.",
    "category_rename_uz": "Yangi o'zbekcha nomni yuboring yoki saqlab qolish uchun -.",
    "category_saved": "Kategoriya saqlandi.",
    "category_not_empty": "Bu kategoriyada hali {count} ta mahsulot bor. Avval ularni ko'chiring yoki o'chiring.",
    "category_delete_confirm": "Bo'sh <b>{name}</b> kategoriyasi o'chirilsinmi?",
    "category_deleted": "Kategoriya o'chirildi.",
    # --- admin: stats / broadcast ---
    "stats": (
        "<b>Statistika</b>\n\nBugun: {t_orders} ta buyurtma, {t_rev}\n"
        "Oxirgi 7 kun: {w_orders} ta buyurtma, {w_rev}\n\nBekor qilingan buyurtmalar hisobga olinmaydi."
    ),
    "broadcast_ask": "{count} ta foydalanuvchiga yuboriladigan xabarni jo'nating (yoki /bekor).",
    "broadcast_preview": "Ko'rinishi:\n\n{text}\n\nBu xabar {count} ta foydalanuvchiga yuborilsinmi?",
    "broadcast_started": "Tarqatish boshlandi. Tugagach xabar beraman.",
    "broadcast_done": "Tarqatish tugadi: yuborildi {sent}, botni bloklagan {blocked}, xato {failed}.",
    "broadcast_cancelled": "Tarqatish bekor qilindi.",
    "broadcast_no_users": "Hali xabar yuboriladigan foydalanuvchilar yo'q.",
}

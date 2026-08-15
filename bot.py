import asyncio
import json
import os
import logging
import aiohttp
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Bật log để theo dõi hoạt động trên Console
logging.basicConfig(level=logging.INFO)

# ==============================================================================
# CẤU HÌNH CÁC THÔNG SỐ (SỬA TẠI ĐÂY)
# ==============================================================================
BOT_TOKEN = "8968456638:AAFQ8sdrX1ALVxcqd6USUBrlkKQoDH5_VFI"
DATA_FILE = "accounts.json"

# 🔥 1. ĐIỀN USERNAME HOẶC ID CỦA KÊNH/GROUP PHÁT CODE TẠI ĐÂY
# Nếu Kênh/Group có username public: điền dạng "@ten_kenh_phat_code"
# Nếu Kênh/Group tư nhân (private): điền dạng ID số (ví dụ: -100123456789)
# Nếu muốn thử nghiệm tự dán code trực tiếp với Bot: để là None
SOURCE_CHANNEL = "https://t.me/codemienphiqq88" 

# 🔥 2. ĐƯỜNG DẪN API GAME BẠN BẮT ĐƯỢC
API_GAME_URL = "https://tangquaqq88.com/api/nhap-code"
# ==============================================================================


class AutoCodeBot:
    def __init__(self, token: str):
        self.application = Application.builder().token(token).build()
        self.accounts = self.load_accounts()
        self.setup_handlers()

    def load_accounts(self) -> list:
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_accounts(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self.accounts, f, ensure_ascii=False, indent=2)

    def setup_handlers(self):
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("acc", self.add_accounts))
        self.application.add_handler(CommandHandler("list_acc", self.list_accounts))
        self.application.add_handler(CommandHandler("clear_acc", self.clear_accounts))
        
        # 👈 Nhận cả Tin nhắn văn bản (TEXT) lẫn Chú thích kèm Ảnh/Video (CAPTION)
        self.application.add_handler(
            MessageHandler((filters.TEXT | filters.CAPTION) & ~filters.COMMAND, self.handle_message)
        )

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "🤖 **Bot Tool Nhập Code Đã Sẵn Sàng!**\n\n"
            "📌 **Hướng dẫn quản lý:**\n"
            "• Thêm acc: `/acc them nick1 nick2 nick3`\n"
            "• Xem danh sách: `/list_acc`\n"
            "• Xóa danh sách: `/clear_acc`\n\n"
            f"🔄 Bot đang lắng nghe code từ: `{SOURCE_CHANNEL if SOURCE_CHANNEL else 'Chat trực tiếp'}`",
            parse_mode="Markdown"
        )

    async def add_accounts(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            await update.message.reply_text("❌ Cú pháp: `/acc them user1 user2 user3`", parse_mode="Markdown")
            return

        new_accs = [arg.strip() for arg in context.args if arg.strip() and arg.lower() != 'them']
        added = []
        for acc in new_accs:
            if acc not in self.accounts:
                self.accounts.append(acc)
                added.append(acc)

        self.save_accounts()
        if added:
            await update.message.reply_text(f"✅ Đã thêm {len(added)} nick:\n" + ", ".join(added))
        else:
            await update.message.reply_text("⚠️ Các nick này đã có trong danh sách.")

    async def list_accounts(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.accounts:
            await update.message.reply_text("📭 Danh sách tài khoản đang trống.")
            return
        acc_text = "\n".join([f"{i+1}. {acc}" for i, acc in enumerate(self.accounts)])
        await update.message.reply_text(f"📋 **Danh sách ({len(self.accounts)} acc):**\n\n{acc_text}", parse_mode="Markdown")

    async def clear_accounts(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        self.accounts = []
        self.save_accounts()
        await update.message.reply_text("🗑️ Đã xóa toàn bộ danh sách tài khoản.")

    async def send_api_request(self, account: str, code: str) -> str:
        """Gửi Request nhập code đến Server Game"""
        headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Content-Type": "application/json"
        }
        
        payload = {
            "username": account,
            "code": code
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(API_GAME_URL, json=payload, headers=headers, timeout=6) as resp:
                    if resp.status == 502:
                        return f"❌ {account} — Server 502 quá tải"
                    
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("success") or data.get("status") == 1:
                            pts = data.get("points", 0)
                            return f"✅ {account} — Thành công +{pts}đ"
                        else:
                            msg = data.get("message", "Thất bại/Code hết hạn")
                            return f"❌ {account} — {msg}"
                    else:
                        return f"❌ {account} — Lỗi HTTP {resp.status}"
        except Exception as e:
            return f"❌ {account} — Lỗi kết nối"

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.effective_message
        chat = update.effective_chat

        if not msg:
            return

        # ----------------------------------------------------------------------
        # 1. BỘ LỌC KIỂM TRA NGUỒN PHÁT CODE
        # ----------------------------------------------------------------------
        if SOURCE_CHANNEL:
            # Kiểm tra xem tin nhắn có đến từ Channel/Group được chỉ định không
            is_valid_source = False
            
            if chat.username and f"@{chat.username}".lower() == SOURCE_CHANNEL.lower():
                is_valid_source = True
            elif str(chat.id) == str(SOURCE_CHANNEL):
                is_valid_source = True

            # Nếu không đúng Kênh chỉ định thì bỏ qua
            if not is_valid_source:
                return

        # ----------------------------------------------------------------------
        # 2. ĐỌC NỘI DUNG CODE (Xử lý cả Chữ thường, Ảnh và Video)
        # ----------------------------------------------------------------------
        # msg.text: lấy nội dung tin nhắn văn bản
        # msg.caption: lấy chú thích đính kèm khi gửi Ảnh/Video
        raw_text = msg.text or msg.caption
        
        if not raw_text:
            return  # Nếu là ảnh/video trơn không có chữ đính kèm thì bỏ qua

        code_text = raw_text.strip()

        if not self.accounts:
            await msg.reply_text("⚠️ Có code mới nhưng danh sách tài khoản đang trống!")
            return

        # ----------------------------------------------------------------------
        # 3. THỰC THI CHẠY CODE CHO DANH SÁCH ACC
        # ----------------------------------------------------------------------
        status_msg = await msg.reply_text(f"⏳ Đang nhập mã: `{code_text}`...", parse_mode="Markdown")
        
        results = []
        for acc in self.accounts:
            res = await self.send_api_request(acc, code_text)
            results.append(res)
            # Giãn cách nhẹ 0.3s tránh làm quá tải Server
            await asyncio.sleep(0.3)

        report = f"📊 **KẾT QUẢ NHẬP CODE ({code_text}):**\n\n" + "\n".join(results)
        await status_msg.edit_text(report, parse_mode="Markdown")


if __name__ == "__main__":
    bot = AutoCodeBot(BOT_TOKEN)
    bot.application.run_polling()

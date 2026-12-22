# سرنخ (sarnakh)

موضوع بده، ویدیوی فارسی با روایت صوتی و گرافیک متحرک بگیر.

> وضعیت: فاز ۱ — پایهٔ خط تولید (یک قالب، صدای piper، خروجی MP4).

## اجرا (فاز ۱)

```bash
uv sync
uv run playwright install chromium --only-shell
uv run sarnakh render runs/why-blue-sky
```

خروجی: `runs/why-blue-sky/final.mp4`

اگر دانلود Chromium به‌دلیل تحریم/محدودیت منطقه‌ای خطای ۴۰۳ داد، از آینه استفاده کنید:

```bash
PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright uv run playwright install chromium --only-shell
```

راهنمای کامل کاربران در فازهای بعدی تکمیل می‌شود.

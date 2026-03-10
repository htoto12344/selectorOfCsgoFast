import asyncio
import io
import datetime
from PIL import Image, ImageStat
from telegram import Bot
from playwright.async_api import async_playwright

URL = "https://csgofast.com/game/double"
CHECK_INTERVAL = 3

CENTERS = [
    (28, 28),
    (92, 28),
    (156, 28),
]

ROI_RADIUS = 8

TG_BOT_TOKEN = "8606949516:AAHZCd2UroxTlwdSdWqbkp2_ujyJT8NhxCg"
TG_CHAT_ID = "-1003830696299"

tg_bot = Bot(token=TG_BOT_TOKEN)


async def tg_notify(text: str):
    for attempt in range(3):
        try:
            await tg_bot.send_message(
                chat_id=TG_CHAT_ID,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
                read_timeout=15,
                write_timeout=15,
                connect_timeout=15
            )
            return
        except Exception as e:
            if attempt < 2:
                print(f"[!] TG Timeout, спроба {attempt + 1}... чекаю 5 сек")
                await asyncio.sleep(5)
            else:
                print(f"[-] TG ERROR після 3 спроб: {e}")


def get_avg_rgb(img: Image.Image, center, radius=8):
    x, y = center
    left = max(0, x - radius)
    top = max(0, y - radius)
    right = min(img.width, x + radius + 1)
    bottom = min(img.height, y + radius + 1)

    crop = img.crop((left, top, right, bottom))
    stat = ImageStat.Stat(crop)
    return stat.mean[:3]


def is_green(avg_rgb):
    r, g, b = avg_rgb
    return g > 140 and g > r + 40 and g > b + 40


def get_states(img: Image.Image):
    return [
        is_green(get_avg_rgb(img, center, ROI_RADIUS))
        for center in CENTERS
    ]


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1400, "height": 900})

        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        first_bomb = page.locator(".first-bomb")
        await first_bomb.wait_for(timeout=10000)

        block = first_bomb.first.locator("..")

        prev_states = None
        green_sent_this_cycle = False
        double_sent_this_cycle = False
        jackpot_sent_this_cycle = False

        print("[+] Моніторинг запущено")

        while True:
            try:
                image_bytes = await block.screenshot()
                img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
                states = get_states(img)


                if prev_states is not None:
                    # Було [0,0,0] -> стало [1,0,0]
                    if (
                        prev_states == [False, False, False]
                        and states == [True, False, False]
                        and not green_sent_this_cycle
                    ):
                        print("GREEN HIT")
                        await tg_notify(
                            "🟢 <b>GREEN HIT</b>\n\n"
                            f"🔗 <a href='{URL}'>Відкрити сайт</a>\n"
                            f"⏰ {datetime.datetime.now().strftime('%H:%M:%S')}"
                        )
                        green_sent_this_cycle = True

                    # Було [1,0,0] -> стало [1,1,0]
                    if (
                        prev_states == [True, False, False]
                        and states == [True, True, False]
                        and not double_sent_this_cycle
                    ):
                        print("DOUBLE GREEN HIT")
                        await tg_notify(
                            "🟢🟢 <b>DOUBLE GREEN HIT</b>\n\n"
                            f"🔗 <a href='{URL}'>Відкрити сайт</a>\n"
                            f"⏰ {datetime.datetime.now().strftime('%H:%M:%S')}"
                        )
                        double_sent_this_cycle = True

                    # Було [1,1,0] -> стало [1,1,1]
                    if (
                        prev_states == [True, True, False]
                        and states == [True, True, True]
                        and not jackpot_sent_this_cycle
                    ):
                        print("TRIPLE GREEN HIT")
                        await tg_notify(
                            "🟢🟢🟢 <b>TRIPLE GREEN HIT</b>\n\n"
                            f"🔗 <a href='{URL}'>Відкрити сайт</a>\n"
                            f"⏰ {datetime.datetime.now().strftime('%H:%M:%S')}"
                        )
                        jackpot_sent_this_cycle = True

                # скид циклу
                if states == [False, False, False]:
                    green_sent_this_cycle = False
                    double_sent_this_cycle = False
                    jackpot_sent_this_cycle = False

                prev_states = states
                await asyncio.sleep(CHECK_INTERVAL)

            except Exception as e:
                print(f"[ERROR] {e}")
                await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
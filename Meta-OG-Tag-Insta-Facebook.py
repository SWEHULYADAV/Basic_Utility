import asyncio
import re
from html import unescape
from pathlib import Path
from datetime import datetime

import pandas as pd
from playwright.async_api import async_playwright
from tqdm.asyncio import tqdm

INPUT_FILE  = "input.xlsx"
OUTPUT_FILE = "output.xlsx"
LOG_FILE    = "failed.log"
CONCURRENCY = 10

def get_tag(html, prop):
    match = re.search(rf'<meta property="{prop}" content="([^"]+)"', html, re.IGNORECASE)
    return unescape(match.group(1)) if match else ""

async def scrape_url(url, browser, semaphore):
    async with semaphore:
        try:
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                locale="en-US",
                timezone_id="America/New_York",
                viewport={"width": 1280, "height": 800},
            )
            page = await context.new_page()
            await page.route("**/*.{png,jpg,jpeg,gif,webp,woff,woff2,ttf,svg}", lambda r: r.abort())
            await page.goto(url.strip(), wait_until="domcontentloaded", timeout=30000)
            html = await page.content()
            await context.close()

            title = get_tag(html, "og:title")
            desc  = get_tag(html, "og:description")

            if not title and not desc:
                status = "blank"
            elif any(kw in desc.lower() for kw in ["rate limit", "429", "too many", "login", "log in", "sign in"]):
                status = "rate_limited"
            else:
                status = "ok"

            return {"url": url.strip(), "title": title, "description": desc, "status": status}

        except Exception as e:
            return {"url": url.strip(), "title": "", "description": "", "status": f"error: {e}"}

async def main():
    df_in = pd.read_excel(INPUT_FILE)
    if "url" not in df_in.columns:
        print("ERROR: Excel must have a column named 'url'")
        return

    urls = df_in["url"].dropna().astype(str).tolist()
    print(f"\n{len(urls)} URLs found. Concurrency={CONCURRENCY}\n")

    semaphore = asyncio.Semaphore(CONCURRENCY)
    results = []
    failed_logs = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        tasks = [scrape_url(url, browser, semaphore) for url in urls]

        for coro in tqdm(
            asyncio.as_completed(tasks),
            total=len(tasks),
            desc="Scraping",
            colour="cyan",
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]",
        ):
            result = await coro
            results.append(result)

            if result["status"] != "ok":
                failed_logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {result['status'].upper()} → {result['url']}")
                tqdm.write(f"  ⚠ {result['status'].upper()}: {result['url']}")
            else:
                tqdm.write(f"  ✓ {result['url'][:80]}")

        await browser.close()

    df_out = pd.DataFrame(results, columns=["url", "title", "description", "status"])
    df_out.to_excel(OUTPUT_FILE, index=False)

    if failed_logs:
        Path(LOG_FILE).write_text("\n".join(failed_logs), encoding="utf-8")
        print(f"\n⚠ {len(failed_logs)} failed → {LOG_FILE}")

    ok = sum(1 for r in results if r["status"] == "ok")
    print(f"\nDone. {ok}/{len(urls)} successful → {OUTPUT_FILE}")

asyncio.run(main())
"""
CodeAlpha Data Analytics Internship - Task 1: Web Scraping
Scrapes book data from https://books.toscrape.com (a public site made for scraping practice)
using requests + BeautifulSoup, and saves a clean dataset to data/books.csv.
"""
import time
import random
import pandas as pd
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from pathlib import Path

BASE_URL = "https://books.toscrape.com/"
CATALOGUE_URL = urljoin(BASE_URL, "catalogue/")
PAGES = 10  # 10 listing pages x 20 books = 200 books
HEADERS = {"User-Agent": "Mozilla/5.0 (CodeAlpha Data Analytics internship scraper)"}
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
OUTPUT = Path(__file__).resolve().parent.parent / "data" / "books.csv"


def get_soup(session, url):
    resp = session.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return BeautifulSoup(resp.text, "html.parser")


def parse_money(text):
    return float(text.replace("£", "").replace("Â", "").strip())


def parse_product(session, url, title, price, rating, stock_text):
    """Open a book's product page and pull extra fields."""
    soup = get_soup(session, url)

    # Breadcrumb: Home > Books > <Category> > <Title>
    crumbs = [li.get_text(strip=True) for li in soup.select("ul.breadcrumb li")]
    category = crumbs[-2] if len(crumbs) >= 3 else "Unknown"

    details = {}
    for row in soup.select("table.table-striped tr"):
        th = row.find("th")
        td = row.find("td")
        if th and td:
            details[th.get_text(strip=True)] = td.get_text(strip=True)
        elif td:
            details["Availability"] = td.get_text(strip=True)

    desc_tag = soup.select_one("#product_description")
    description = ""
    if desc_tag and desc_tag.find_next_sibling("p"):
        description = desc_tag.find_next_sibling("p").get_text(strip=True)

    availability = details.get("Availability", stock_text)
    stock = 0
    if "(" in availability:
        stock = int("".join(ch for ch in availability.split("(")[1] if ch.isdigit()))

    return {
        "title": title,
        "category": category,
        "price_gbp": price,
        "rating": rating,
        "in_stock": "In stock" in availability,
        "stock_count": stock,
        "reviews_count": int(details.get("Number of reviews", 0) or 0),
        "tax_gbp": parse_money(details.get("Tax", "£0.00")),
        "upc": details.get("UPC", ""),
        "description": description,
        "description_words": len(description.split()) if description else 0,
        "product_url": url,
    }


def main():
    session = requests.Session()
    rows = []

    for page in range(1, PAGES + 1):
        listing_url = urljoin(CATALOGUE_URL, f"page-{page}.html")
        soup = get_soup(session, listing_url)
        cards = soup.select("article.product_pod")
        print(f"Page {page}: {len(cards)} books found")
        if not cards:
            break

        for card in cards:
            link = card.select_one("h3 a")
            title = link["title"].strip() if link and link.has_attr("title") else link.get_text(strip=True)
            product_url = urljoin(listing_url, link["href"])
            price = parse_money(card.select_one("p.price_color").get_text(strip=True))
            rating_p = card.select_one("p.star-rating")
            rating_word = [c for c in rating_p["class"] if c != "star-rating"][0]
            rating = RATING_MAP.get(rating_word, 0)
            stock_text = card.select_one("p.instock.availability").get_text(" ", strip=True)

            try:
                rows.append(parse_product(session, product_url, title, price, rating, stock_text))
            except requests.RequestException as exc:
                print(f"  ! skipped {title}: {exc}")
            time.sleep(random.uniform(0.05, 0.15))  # be polite to the server

        time.sleep(random.uniform(0.2, 0.5))

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["upc"]).reset_index(drop=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT, index=False, encoding="utf-8")
    print(f"\nSaved {len(df)} books to {OUTPUT}")
    print(df.head().to_string())


if __name__ == "__main__":
    main()

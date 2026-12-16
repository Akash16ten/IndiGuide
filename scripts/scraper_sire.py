from pathlib import Path
import requests
from bs4 import BeautifulSoup

# 1. Target URL
url = "https://serb.gov.in/page/sire"

# 2. Fetch the page
response = requests.get(url)
if response.status_code != 200:
    print(f"Failed to load page: {response.status_code}")
    exit()

# 3. Parse HTML
soup = BeautifulSoup(response.text, "html.parser")

# 4. Extract main content
# We'll pick everything inside <main> if available or fallback to body text
main_content = ""

# Attempt a specific content container if present
container = soup.find("div", class_="content")
if container:
    main_content = container.get_text(separator="\n", strip=True)
else:
    main_content = soup.get_text(separator="\n", strip=True)

# 5. Save to file
output_path = Path(__file__).resolve().parent.parent / "data" / "sire_page.txt"
with open(output_path, "w", encoding="utf-8") as f:
    f.write(main_content)

print("Scraping done — saved to data/sire_page.txt")

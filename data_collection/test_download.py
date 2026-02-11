"""
Test script to check DaFont download mechanism
"""
from selenium import webdriver
from selenium.webdriver.common.by import By
import time

# Setup Chrome
chrome_options = webdriver.ChromeOptions()
try:
    driver = webdriver.Chrome(options=chrome_options)
    
    # Try to access a sample font page
    test_url = "https://www.dafont.com/coolvetica.font"
    print(f"Accessing: {test_url}")
    driver.get(test_url)
    time.sleep(3)
    
    # Look for download link
    print("\nSearching for download links...")
    
    # Try multiple selectors
    selectors = [
        "a[href*='dl.dafont.com/dl/?f=']",
        "a.dl",
        "a[href*='download']",
        ".dl",
        "a[onclick*='download']"
    ]
    
    for selector in selectors:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if elements:
                print(f"\n✓ Found {len(elements)} element(s) with selector: {selector}")
                for i, elem in enumerate(elements[:3]):
                    href = elem.get_attribute('href')
                    text = elem.text
                    onclick = elem.get_attribute('onclick')
                    print(f"  Element {i+1}:")
                    print(f"    href: {href}")
                    print(f"    text: {text}")
                    print(f"    onclick: {onclick}")
            else:
                print(f"✗ No elements found for selector: {selector}")
        except Exception as e:
            print(f"✗ Error with selector {selector}: {e}")
    
    # Also try to find all links on the page
    print("\n\nAll links containing 'download' (case insensitive):")
    all_links = driver.find_elements(By.TAG_NAME, "a")
    download_links = [link for link in all_links if 'download' in link.get_attribute('href').lower() or 'download' in link.text.lower()]
    for link in download_links[:5]:
        print(f"  href: {link.get_attribute('href')}, text: {link.text}")
    
    print("\n\nAll links containing 'dl.dafont':")
    dl_links = [link for link in all_links if 'dl.dafont' in link.get_attribute('href')]
    for link in dl_links[:5]:
        print(f"  href: {link.get_attribute('href')}, text: {link.text}")
    
    print("\n\nPage title:", driver.title)
    print("Current URL:", driver.current_url)
    
    input("\nPress Enter to close browser...")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    if 'driver' in locals():
        driver.quit()

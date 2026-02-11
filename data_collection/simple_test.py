"""
Simple test to download one font and verify it works
"""
from selenium import webdriver
from selenium.webdriver.common.by import By
from pathlib import Path
import time

# Setup paths
BASE_DIR = Path(__file__).parent.parent
TEMP_DIR = BASE_DIR / "fonts" / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Setup Chrome with download preferences
chrome_options = webdriver.ChromeOptions()
prefs = {
    "download.default_directory": str(TEMP_DIR.absolute()),
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True
}
chrome_options.add_experimental_option("prefs", prefs)

print(f"Download directory: {TEMP_DIR.absolute()}")

driver = webdriver.Chrome(options=chrome_options)

try:
    # Clear temp directory
    for file in TEMP_DIR.glob("*"):
        if file.is_file():
            file.unlink()
            print(f"Deleted: {file.name}")
    
    # Navigate to font page
    font_url = "https://www.dafont.com/coolvetica.font"
    print(f"\nNavigating to: {font_url}")
    driver.get(font_url)
    time.sleep(2)
    
    # Find download link
    download_link = driver.find_element(By.CSS_SELECTOR, "a[href*='dl.dafont.com/dl/?f=']")
    download_url = download_link.get_attribute('href')
    print(f"Download URL: {download_url}")
    
    # Navigate to download
    print("Starting download...")
    driver.get(download_url)
    
    # Wait and check for files every second
    print("\nWaiting for download...")
    for i in range(60):
        time.sleep(1)
        
        # Check for partial downloads
        crdownload_files = list(TEMP_DIR.glob("*.crdownload"))
        zip_files = list(TEMP_DIR.glob("*.zip"))
        all_files = list(TEMP_DIR.glob("*"))
        
        print(f"[{i+1}s] Files in temp: {[f.name for f in all_files]}")
        
        if zip_files and not crdownload_files:
            zip_file = zip_files[0]
            print(f"\n✓ SUCCESS! Downloaded: {zip_file.name} ({zip_file.stat().st_size} bytes)")
            
            # Try to extract it
            import zipfile
            print("\nExtracting...")
            with zipfile.ZipFile(zip_file, 'r') as z:
                z.printdir()
                fonts = [f for f in z.namelist() if f.lower().endswith(('.ttf', '.otf'))]
                print(f"\nFound {len(fonts)} font files")
            
            break
        elif crdownload_files:
            print(f"  -> Download in progress: {crdownload_files[0].name}")
    else:
        print("\n✗ TIMEOUT - No ZIP file found after 60 seconds")
        print(f"Final contents: {[f.name for f in TEMP_DIR.glob('*')]}")
    
    print("\nPress Enter to close browser...")
    input()
    
except Exception as e:
    print(f"\nError: {e}")
    import traceback
    traceback.print_exc()
finally:
    driver.quit()
    print("Browser closed")

"""
Quick font downloader - downloads as it scrapes for faster results
"""
import os
import time
import json
import zipfile
import shutil
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By

# Constants
SANS_SERIF_CAT = 501
SERIF_CAT = 502
TARGET_FONTS_PER_CATEGORY = 500
DELAY_BETWEEN_DOWNLOADS = 2

# Paths
BASE_DIR = Path(__file__).parent.parent
DOWNLOADS_DIR = BASE_DIR / "fonts"
SERIF_DIR = DOWNLOADS_DIR / "serif"
SANS_SERIF_DIR = DOWNLOADS_DIR / "sans-serif"
TEMP_DIR = DOWNLOADS_DIR / "temp"
METADATA_FILE = BASE_DIR / "fonts_metadata.json"
PROGRESS_FILE = BASE_DIR / "download_progress.json"

# Create directories
SERIF_DIR.mkdir(parents=True, exist_ok=True)
SANS_SERIF_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

def count_existing_fonts():
    """Count existing TTF fonts in directories"""
    sans_count = len(list(SANS_SERIF_DIR.glob("*.ttf")))
    serif_count = len(list(SERIF_DIR.glob("*.ttf")))
    return sans_count, serif_count

def is_regular_font(filename):
    """Check if font is regular variant (not bold, italic, etc.)"""
    filename_lower = filename.lower()
    
    skip_words = [
        'bold', 'italic', 'light', 'thin', 'black', 'heavy',
        'medium', 'semi', 'extra', 'ultra', 'condensed', 'expanded',
        'oblique', 'slanted', '-i.', '-b.', '-bi.', '-it.',
        '_bold', '_italic', '_light', '_thin', 'demi'
    ]
    
    for word in skip_words:
        if word in filename_lower:
            return False
    
    return True

# Count existing fonts
existing_sans, existing_serif = count_existing_fonts()
print(f"Found {existing_sans} existing sans-serif TTF fonts")
print(f"Found {existing_serif} existing serif TTF fonts")

# Setup Chrome
chrome_options = webdriver.ChromeOptions()
chrome_options.add_argument("--headless=new")  # Run headless for better performance
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--no-sandbox")
# Use Chrome's default Downloads folder, then we'll move files
chrome_download_dir = Path(os.path.expanduser("~")) / "Downloads"
prefs = {
    "download.default_directory": str(chrome_download_dir),
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True
}
chrome_options.add_experimental_option("prefs", prefs)

driver = webdriver.Chrome(options=chrome_options)
metadata = []
progress = {"serif": [], "sans_serif": []}

# Load existing progress
if PROGRESS_FILE.exists():
    with open(PROGRESS_FILE, 'r') as f:
        progress = json.load(f)
    print(f"Loaded progress: {len(progress['sans_serif'])} sans-serif, {len(progress['serif'])} serif")

def wait_for_download():
    """Wait for ZIP to appear in Downloads folder"""
    initial_files = set(chrome_download_dir.glob("*.zip"))
    
    for i in range(30):
        current_files = set(chrome_download_dir.glob("*.zip"))
        new_files = current_files - initial_files
        
        if new_files:
            zip_file = max(new_files, key=lambda f: f.stat().st_mtime)
            size = zip_file.stat().st_size
            
            if size > 0:
                time.sleep(0.5)
                if size == zip_file.stat().st_size:
                    # Move to temp directory
                    dest = TEMP_DIR / zip_file.name
                    shutil.move(str(zip_file), str(dest))
                    return dest
        
        time.sleep(1)
    return None

def extract_fonts(zip_path, category_name):
    """Extract fonts from ZIP - prefer TTF, only regular variants"""
    extracted = []
    dest_dir = SERIF_DIR if category_name == "serif" else SANS_SERIF_DIR
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            # First, find all font files
            ttf_files = []
            otf_files = []
            
            for file_info in z.filelist:
                filename = file_info.filename
                
                # Only process regular fonts
                if not is_regular_font(filename):
                    continue
                
                if filename.lower().endswith('.ttf'):
                    ttf_files.append(file_info)
                elif filename.lower().endswith('.otf'):
                    otf_files.append(file_info)
            
            # Prefer TTF over OTF
            fonts_to_extract = ttf_files if ttf_files else otf_files
            
            if not fonts_to_extract:
                print(f"    No regular TTF/OTF fonts found (skipping variants)")
                return []
            
            print(f"    Found {len(fonts_to_extract)} regular font(s)")
            
            # Extract fonts
            for file_info in fonts_to_extract:
                filename = file_info.filename
                z.extract(filename, TEMP_DIR)
                base_name = os.path.basename(filename)
                
                src = TEMP_DIR / filename
                dest = dest_dir / base_name
                
                counter = 1
                while dest.exists():
                    name, ext = os.path.splitext(base_name)
                    dest = dest_dir / f"{name}_{counter}{ext}"
                    counter += 1
                
                shutil.copy2(src, dest)
                extracted.append(str(dest))
                print(f"      Extracted: {base_name}")
        
        zip_path.unlink()
        # Clean temp directory
        for f in TEMP_DIR.glob("*"):
            if f.is_file():
                f.unlink()
                
    except Exception as e:
        print(f"    Extract error: {e}")
    
    return extracted

def download_font(font_url, category_name):
    """Download single font"""
    try:
        # Clear temp
        for f in TEMP_DIR.glob("*"):
            if f.is_file():
                f.unlink()
        
        # Get font page
        driver.get(font_url)
        time.sleep(1)
        
        # Get font name
        try:
            font_name = driver.find_element(By.CSS_SELECTOR, "h1, .lv1left strong").text
        except:
            font_name = "Unknown"
        
        # Find download link
        dl_link = driver.find_element(By.CSS_SELECTOR, "a[href*='dl.dafont.com/dl/?f=']")
        dl_url = dl_link.get_attribute('href')
        
        # Download
        driver.get(dl_url)
        zip_file = wait_for_download()
        
        if zip_file:
            fonts = extract_fonts(zip_file, category_name)
            if fonts:
                metadata.append({
                    "name": font_name,
                    "url": font_url,
                    "files": fonts
                })
                progress[category_name].append(font_url)
                print(f"  ✓ {font_name} ({len(fonts)} files)")
                return True
        
        print(f"  ✗ Failed")
        return False
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False

def save_progress():
    """Save progress and metadata"""
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(progress, f, indent=2)
    with open(METADATA_FILE, 'w') as f:
        json.dump(metadata, f, indent=2)

try:
    print("="*60)
    print(f"Font AI Downloader")
    print(f"Download directory: {DOWNLOADS_DIR}")
    print(f"Target: {TARGET_FONTS_PER_CATEGORY} fonts per category")
    print(f"Currently have: {existing_sans} sans-serif, {existing_serif} serif")
    print("="*60)
    
    # Download Sans-Serif
    print(f"\nDownloading SANS-SERIF fonts...")
    print(f"Need {TARGET_FONTS_PER_CATEGORY - existing_sans} more fonts")
    page = 1
    downloaded = existing_sans  # Start from existing count
    
    while downloaded < TARGET_FONTS_PER_CATEGORY:
        url = f"https://www.dafont.com/theme.php?cat={SANS_SERIF_CAT}&page={page}"
        print(f"\nPage {page}: {url}")
        
        driver.get(url)
        time.sleep(2)
        
        links = driver.find_elements(By.CSS_SELECTOR, "a[href$='.font']")
        if not links:
            print("No more fonts found")
            break
        
        # Extract URLs first to avoid stale element errors
        font_urls = [link.get_attribute('href') for link in links]
        
        for font_url in font_urls:
            if downloaded >= TARGET_FONTS_PER_CATEGORY:
                break
            
            if font_url in progress['sans_serif']:
                continue
            
            print(f"[{downloaded+1}/{TARGET_FONTS_PER_CATEGORY}] {font_url}")
            
            if download_font(font_url, "sans_serif"):
                # Recount actual TTF files
                downloaded = len(list(SANS_SERIF_DIR.glob("*.ttf")))
            
            # Save every 5 fonts
            if len(progress['sans_serif']) % 5 == 0:
                save_progress()
                print(f"  Progress saved ({downloaded} fonts in folder)")
            
            time.sleep(DELAY_BETWEEN_DOWNLOADS)
        
        page += 1
    
    print(f"\n✓ Sans-serif complete: {downloaded} TTF fonts")
    
    # Download Serif
    print(f"\nDownloading SERIF fonts...")
    print(f"Need {TARGET_FONTS_PER_CATEGORY - existing_serif} more fonts")
    page = 1
    downloaded = existing_serif  # Start from existing count
    
    while downloaded < TARGET_FONTS_PER_CATEGORY:
        url = f"https://www.dafont.com/theme.php?cat={SERIF_CAT}&page={page}"
        print(f"\nPage {page}: {url}")
        
        driver.get(url)
        time.sleep(2)
        
        links = driver.find_elements(By.CSS_SELECTOR, "a[href$='.font']")
        if not links:
            break
        
        # Extract URLs first to avoid stale element errors
        font_urls = [link.get_attribute('href') for link in links]
        
        for font_url in font_urls:
            if downloaded >= TARGET_FONTS_PER_CATEGORY:
                break
            
            if font_url in progress['serif']:
                continue
            
            print(f"[{downloaded+1}/{TARGET_FONTS_PER_CATEGORY}] {font_url}")
            
            if download_font(font_url, "serif"):
                # Recount actual TTF files
                downloaded = len(list(SERIF_DIR.glob("*.ttf")))
            
            if len(progress['serif']) % 5 == 0:
                save_progress()
                print(f"  Progress saved ({downloaded} fonts in folder)")
            
            time.sleep(DELAY_BETWEEN_DOWNLOADS)
        
        page += 1
    
    print(f"\n✓ Serif complete: {downloaded} TTF fonts")
    
    # Final save and count
    save_progress()
    final_sans, final_serif = count_existing_fonts()
    print(f"\n{'='*60}")
    print(f"COMPLETE!")
    print(f"Sans-serif: {final_sans} TTF fonts in {SANS_SERIF_DIR}")
    print(f"Serif: {final_serif} TTF fonts in {SERIF_DIR}")
    print(f"{'='*60}")
    
except KeyboardInterrupt:
    print("\n\nInterrupted by user.")
    save_progress()
    print("Progress saved.")
except Exception as e:
    print(f"\n\nError: {e}")
    save_progress()
finally:
    driver.quit()
    print("Browser closed.")

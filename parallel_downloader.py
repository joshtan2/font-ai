"""
Parallel Font Downloader - Download sans-serif and serif fonts simultaneously
Usage:
  python parallel_downloader.py                    # Start from page 1 for both
  python parallel_downloader.py --sans-start 5     # Start sans-serif from page 5
  python parallel_downloader.py --serif-start 3    # Start serif from page 3
  python parallel_downloader.py --sans-start 5 --serif-start 3  # Both custom
"""
import os
import time
import json
import zipfile
import shutil
import argparse
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from multiprocessing import Process, Lock
import sys

# Constants
SANS_SERIF_CAT = 501
SERIF_CAT = 502
TARGET_FONTS_PER_CATEGORY = 500
DELAY_BETWEEN_DOWNLOADS = 2

# Paths
BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "fonts"
SERIF_DIR = DOWNLOADS_DIR / "serif"
SANS_SERIF_DIR = DOWNLOADS_DIR / "sans-serif"
TEMP_DIR_BASE = DOWNLOADS_DIR / "temp"
METADATA_FILE = BASE_DIR / "fonts_metadata.json"
PROGRESS_FILE = BASE_DIR / "download_progress.json"

# Create directories
SERIF_DIR.mkdir(parents=True, exist_ok=True)
SANS_SERIF_DIR.mkdir(parents=True, exist_ok=True)

# Lock for file access
file_lock = Lock()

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

def load_progress():
    """Load download progress from file"""
    with file_lock:
        if PROGRESS_FILE.exists():
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
        return {"serif": [], "sans_serif": []}

def save_progress(progress):
    """Save download progress to file"""
    with file_lock:
        with open(PROGRESS_FILE, 'w') as f:
            json.dump(progress, f, indent=2)

def save_metadata(metadata):
    """Save font metadata to file"""
    with file_lock:
        existing = []
        if METADATA_FILE.exists():
            with open(METADATA_FILE, 'r') as f:
                existing = json.load(f)
        existing.extend(metadata)
        with open(METADATA_FILE, 'w') as f:
            json.dump(existing, f, indent=2)

class FontDownloader:
    """Font downloader for a specific category"""
    
    def __init__(self, category_name, category_id, start_page=1):
        self.category_name = category_name
        self.category_id = category_id
        self.start_page = start_page
        self.driver = None
        self.metadata = []
        self.progress = load_progress()
        
        # Create temp directory for this process
        self.temp_dir = TEMP_DIR_BASE / category_name
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Chrome download directory
        self.chrome_download_dir = Path(os.path.expanduser("~")) / "Downloads"
    
    def setup_driver(self):
        """Set up Chrome WebDriver"""
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        
        prefs = {
            "download.default_directory": str(self.chrome_download_dir),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        self.driver = webdriver.Chrome(options=chrome_options)
    
    def wait_for_download(self):
        """Wait for ZIP to appear in Downloads folder"""
        initial_files = set(self.chrome_download_dir.glob("*.zip"))
        
        for i in range(30):
            current_files = set(self.chrome_download_dir.glob("*.zip"))
            new_files = current_files - initial_files
            
            if new_files:
                zip_file = max(new_files, key=lambda f: f.stat().st_mtime)
                size = zip_file.stat().st_size
                
                if size > 0:
                    time.sleep(0.5)
                    if size == zip_file.stat().st_size:
                        # Move to our temp directory
                        dest = self.temp_dir / zip_file.name
                        shutil.move(str(zip_file), str(dest))
                        return dest
            
            time.sleep(1)
        return None
    
    def extract_fonts(self, zip_path):
        """Extract fonts from ZIP - prefer TTF, only regular variants"""
        extracted = []
        dest_dir = SERIF_DIR if self.category_name == "serif" else SANS_SERIF_DIR
        
        try:
            with zipfile.ZipFile(zip_path, 'r') as z:
                ttf_files = []
                otf_files = []
                
                for file_info in z.filelist:
                    filename = file_info.filename
                    
                    if not is_regular_font(filename):
                        continue
                    
                    if filename.lower().endswith('.ttf'):
                        ttf_files.append(file_info)
                    elif filename.lower().endswith('.otf'):
                        otf_files.append(file_info)
                
                fonts_to_extract = ttf_files if ttf_files else otf_files
                
                if not fonts_to_extract:
                    return []
                
                for file_info in fonts_to_extract:
                    filename = file_info.filename
                    z.extract(filename, self.temp_dir)
                    base_name = os.path.basename(filename)
                    
                    src = self.temp_dir / filename
                    dest = dest_dir / base_name
                    
                    counter = 1
                    while dest.exists():
                        name, ext = os.path.splitext(base_name)
                        dest = dest_dir / f"{name}_{counter}{ext}"
                        counter += 1
                    
                    shutil.copy2(src, dest)
                    extracted.append(str(dest))
            
            zip_path.unlink()
            for f in self.temp_dir.glob("*"):
                if f.is_file():
                    f.unlink()
                    
        except Exception as e:
            print(f"[{self.category_name.upper()}] Extract error: {e}")
        
        return extracted
    
    def download_font(self, font_url):
        """Download single font"""
        try:
            # Clear temp
            for f in self.temp_dir.glob("*"):
                if f.is_file():
                    f.unlink()
            
            # Get font page
            self.driver.get(font_url)
            time.sleep(1)
            
            # Get font name
            try:
                font_name = self.driver.find_element(By.CSS_SELECTOR, "h1, .lv1left strong").text
            except:
                font_name = "Unknown"
            
            # Find download link
            dl_link = self.driver.find_element(By.CSS_SELECTOR, "a[href*='dl.dafont.com/dl/?f=']")
            dl_url = dl_link.get_attribute('href')
            
            # Download
            self.driver.get(dl_url)
            zip_file = self.wait_for_download()
            
            if zip_file:
                fonts = self.extract_fonts(zip_file)
                if fonts:
                    self.metadata.append({
                        "name": font_name,
                        "url": font_url,
                        "files": fonts
                    })
                    self.progress[self.category_name].append(font_url)
                    print(f"[{self.category_name.upper()}] ✓ {font_name} ({len(fonts)} files)")
                    return True
                else:
                    # Mark as processed even if no regular fonts
                    self.progress[self.category_name].append(font_url)
                    return True
            
            return False
            
        except Exception as e:
            print(f"[{self.category_name.upper()}] ✗ Error: {e}")
            return False
    
    def run(self):
        """Main download loop"""
        try:
            self.setup_driver()
            
            target_count = TARGET_FONTS_PER_CATEGORY
            existing_count = len(list((SERIF_DIR if self.category_name == "serif" else SANS_SERIF_DIR).glob("*.ttf")))
            
            print(f"[{self.category_name.upper()}] Starting from page {self.start_page}")
            print(f"[{self.category_name.upper()}] Existing fonts: {existing_count}/{target_count}")
            
            page = self.start_page
            downloaded = existing_count
            
            while downloaded < target_count:
                url = f"https://www.dafont.com/theme.php?cat={self.category_id}&page={page}"
                print(f"[{self.category_name.upper()}] Page {page}")
                
                try:
                    self.driver.get(url)
                    time.sleep(2)
                    
                    links = self.driver.find_elements(By.CSS_SELECTOR, "a[href$='.font']")
                    if not links:
                        print(f"[{self.category_name.upper()}] No more fonts found")
                        break
                    
                    # Extract URLs first
                    font_urls = [link.get_attribute('href') for link in links]
                    
                    for font_url in font_urls:
                        if downloaded >= target_count:
                            break
                        
                        if font_url in self.progress[self.category_name]:
                            continue
                        
                        if self.download_font(font_url):
                            downloaded = len(list((SERIF_DIR if self.category_name == "serif" else SANS_SERIF_DIR).glob("*.ttf")))
                        
                        # Save every 5 fonts
                        if len(self.progress[self.category_name]) % 5 == 0:
                            save_progress(self.progress)
                            if self.metadata:
                                save_metadata(self.metadata)
                                self.metadata = []
                        
                        time.sleep(DELAY_BETWEEN_DOWNLOADS)
                    
                    page += 1
                    
                except Exception as e:
                    print(f"[{self.category_name.upper()}] Page error: {e}")
                    page += 1
                    continue
            
            # Final save
            save_progress(self.progress)
            if self.metadata:
                save_metadata(self.metadata)
            
            print(f"[{self.category_name.upper()}] ✓ Complete: {downloaded} TTF fonts")
            
        except KeyboardInterrupt:
            print(f"[{self.category_name.upper()}] Interrupted")
            save_progress(self.progress)
            if self.metadata:
                save_metadata(self.metadata)
        except Exception as e:
            print(f"[{self.category_name.upper()}] Fatal error: {e}")
            save_progress(self.progress)
            if self.metadata:
                save_metadata(self.metadata)
        finally:
            if self.driver:
                self.driver.quit()

def download_category(category_name, category_id, start_page):
    """Process function for downloading a category"""
    downloader = FontDownloader(category_name, category_id, start_page)
    downloader.run()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Download fonts in parallel')
    parser.add_argument('--sans-start', type=int, default=1, help='Starting page for sans-serif (default: 1)')
    parser.add_argument('--serif-start', type=int, default=1, help='Starting page for serif (default: 1)')
    args = parser.parse_args()
    
    print("="*60)
    print("Parallel Font Downloader")
    print(f"Download directory: {DOWNLOADS_DIR}")
    print(f"Target: {TARGET_FONTS_PER_CATEGORY} fonts per category")
    print(f"Sans-serif starting page: {args.sans_start}")
    print(f"Serif starting page: {args.serif_start}")
    print("="*60)
    
    # Create processes for parallel download
    sans_process = Process(target=download_category, args=("sans_serif", SANS_SERIF_CAT, args.sans_start))
    serif_process = Process(target=download_category, args=("serif", SERIF_CAT, args.serif_start))
    
    # Start both processes
    sans_process.start()
    serif_process.start()
    
    # Wait for both to complete
    sans_process.join()
    serif_process.join()
    
    # Final summary
    final_sans, final_serif = count_existing_fonts()
    print(f"\n{'='*60}")
    print(f"ALL DOWNLOADS COMPLETE!")
    print(f"Sans-serif: {final_sans} TTF fonts in {SANS_SERIF_DIR}")
    print(f"Serif: {final_serif} TTF fonts in {SERIF_DIR}")
    print(f"{'='*60}")

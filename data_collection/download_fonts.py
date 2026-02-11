"""
Single Category Font Downloader
Usage:
  python download_fonts.py sans-serif          # Download sans-serif fonts from page 1
  python download_fonts.py serif                # Download serif fonts from page 1
  python download_fonts.py sans-serif --start 5 # Start from page 5
  python download_fonts.py serif --start 3      # Start from page 3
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

# Constants
CATEGORY_MAP = {
    "sans-serif": 501,
    "serif": 502
}
TARGET_FONTS = 2000
DELAY_BETWEEN_DOWNLOADS = 2

# Paths
BASE_DIR = Path(__file__).parent.parent
DOWNLOADS_DIR = BASE_DIR / "fonts"
SERIF_DIR = DOWNLOADS_DIR / "serif"
SANS_SERIF_DIR = DOWNLOADS_DIR / "sans-serif"
METADATA_FILE = BASE_DIR / "fonts_metadata.json"
PROGRESS_FILE = BASE_DIR / "download_progress.json"

# Create directories
SERIF_DIR.mkdir(parents=True, exist_ok=True)
SANS_SERIF_DIR.mkdir(parents=True, exist_ok=True)

def is_regular_font(filename):
    """Check if font is regular variant"""
    filename_lower = filename.lower()
    base_name = filename_lower.replace('.ttf', '').replace('.otf', '')
    
    skip_patterns = [
        'bold', 'italic', 'light', 'thin', 'black', 'heavy',
        'medium', 'semi', 'extra', 'ultra', 'condensed', 'expanded',
        'oblique', 'slanted', 'demi', 'narrow', 'wide', 'compressed',
        '-i.', '-b.', '-bi.', '-it.', '-i_', '-b_',
        '_bold', '_italic', '_light', '_thin', '_black', '_heavy',
        '_medium', '_semi', '_extra', '_ultra', '_narrow',
        'ital', 'obl', 'demo', 'trial', 'outline',
        # Abbreviations used in font names
        ' bd.', ' bd ', '_bd.', '_bd_', '-bd.', '-bd-',  # Bold
        ' it.', ' it ', '_it.', '_it_', '-it.', '-it-',  # Italic
        ' lt.', ' lt ', '_lt.', '_lt_', '-lt.', '-lt-',  # Light
        ' eb.', ' eb ', '_eb.', '_eb_', '-eb.', '-eb-',  # Extra Bold
        ' sb.', ' sb ', '_sb.', '_sb_', '-sb.', '-sb-',  # Semi Bold
        ' th.', ' th ', '_th.', '_th_', '-th.', '-th-',  # Thin
        ' md.', ' md ', '_md.', '_md_', '-md.', '-md-',  # Medium
        ' bl.', ' bl ', '_bl.', '_bl_', '-bl.', '-bl-',  # Black
        ' rg it', ' rg_it', '-rg_it', '-rg-it'  # Regular Italic combos
    ]
    
    # Check for variant patterns
    for pattern in skip_patterns:
        if pattern in base_name:
            return False
    
    return True

def count_fonts(category):
    """Count existing TTF fonts"""
    dir_path = SANS_SERIF_DIR if category == "sans-serif" else SERIF_DIR
    return len(list(dir_path.glob("*.ttf")))

def load_progress():
    """Load progress"""
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE, 'r') as f:
            return json.load(f)
    return {"serif": [], "sans_serif": []}

def save_progress(progress):
    """Save progress"""
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(progress, f, indent=2)

def save_metadata(metadata):
    """Append metadata"""
    existing = []
    if METADATA_FILE.exists():
        with open(METADATA_FILE, 'r') as f:
            try:
                existing = json.load(f)
            except:
                existing = []
    existing.extend(metadata)
    with open(METADATA_FILE, 'w') as f:
        json.dump(existing, f, indent=2)

class FontDownloader:
    def __init__(self, category, start_page=1):
        self.category = category
        self.category_id = CATEGORY_MAP[category]
        self.category_key = category.replace("-", "_")
        self.start_page = start_page
        
        # Separate temp and download dirs per category to avoid conflicts
        self.temp_dir = DOWNLOADS_DIR / "temp" / category
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Each category monitors its own subfolder in Downloads
        self.chrome_download_dir = Path(os.path.expanduser("~")) / "Downloads" / f"fonts_{category}"
        self.chrome_download_dir.mkdir(parents=True, exist_ok=True)
        
        self.dest_dir = SANS_SERIF_DIR if category == "sans-serif" else SERIF_DIR
        self.driver = None
        self.metadata = []
        self.progress = load_progress()
    
    def setup_driver(self):
        """Setup Chrome"""
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        
        prefs = {
            "download.default_directory": str(self.chrome_download_dir.absolute()),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        self.driver = webdriver.Chrome(options=chrome_options)
        print(f"[{self.category.upper()}] Chrome initialized")
    
    def wait_for_download(self):
        """Wait for ZIP"""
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
                        # Move to temp
                        dest = self.temp_dir / zip_file.name
                        shutil.move(str(zip_file), str(dest))
                        return dest
            
            time.sleep(1)
        return None
    
    def extract_fonts(self, zip_path):
        """Extract regular TTF fonts"""
        extracted = []
        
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
                
                # Prefer TTF
                fonts_to_extract = ttf_files if ttf_files else otf_files
                
                if not fonts_to_extract:
                    return []
                
                for file_info in fonts_to_extract:
                    filename = file_info.filename
                    z.extract(filename, self.temp_dir)
                    base_name = os.path.basename(filename)
                    
                    src = self.temp_dir / filename
                    dest = self.dest_dir / base_name
                    
                    counter = 1
                    while dest.exists():
                        name, ext = os.path.splitext(base_name)
                        dest = self.dest_dir / f"{name}_{counter}{ext}"
                        counter += 1
                    
                    shutil.copy2(src, dest)
                    extracted.append(str(dest))
            
            zip_path.unlink()
            for f in self.temp_dir.glob("*"):
                if f.is_file():
                    f.unlink()
                    
        except Exception as e:
            print(f"[{self.category.upper()}] Extract error: {e}")
        
        return extracted
    
    def download_font(self, font_url):
        """Download single font"""
        try:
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
                    self.progress[self.category_key].append(font_url)
                    print(f"[{self.category.upper()}] ✓ {font_name} ({len(fonts)} files)")
                    return True
                else:
                    # Mark as processed
                    self.progress[self.category_key].append(font_url)
                    return True
            
            return False
            
        except Exception as e:
            print(f"[{self.category.upper()}] ✗ Error: {e}")
            return False
    
    def run(self):
        """Main loop"""
        try:
            self.setup_driver()
            
            existing_count = count_fonts(self.category)
            print(f"[{self.category.upper()}] Starting from page {self.start_page}")
            print(f"[{self.category.upper()}] Existing: {existing_count}/{TARGET_FONTS}")
            
            page = self.start_page
            downloaded = existing_count
            
            while downloaded < TARGET_FONTS:
                url = f"https://www.dafont.com/theme.php?cat={self.category_id}&page={page}"
                print(f"[{self.category.upper()}] Page {page}")
                
                try:
                    self.driver.get(url)
                    time.sleep(2)
                    
                    links = self.driver.find_elements(By.CSS_SELECTOR, "a[href$='.font']")
                    if not links:
                        print(f"[{self.category.upper()}] No more fonts")
                        break
                    
                    # Extract URLs first
                    font_urls = [link.get_attribute('href') for link in links]
                    
                    for font_url in font_urls:
                        if downloaded >= TARGET_FONTS:
                            break
                        
                        if font_url in self.progress[self.category_key]:
                            continue
                        
                        if self.download_font(font_url):
                            downloaded = count_fonts(self.category)
                        
                        # Save every 5
                        if len(self.progress[self.category_key]) % 5 == 0:
                            save_progress(self.progress)
                            if self.metadata:
                                save_metadata(self.metadata)
                                self.metadata = []
                        
                        time.sleep(DELAY_BETWEEN_DOWNLOADS)
                    
                    page += 1
                    
                except Exception as e:
                    print(f"[{self.category.upper()}] Page error: {e}")
                    page += 1
            
            # Final save
            save_progress(self.progress)
            if self.metadata:
                save_metadata(self.metadata)
            
            print(f"[{self.category.upper()}] ✓ COMPLETE: {downloaded} TTF fonts")
            
        except KeyboardInterrupt:
            print(f"\n[{self.category.upper()}] Interrupted")
            save_progress(self.progress)
            if self.metadata:
                save_metadata(self.metadata)
        except Exception as e:
            print(f"[{self.category.upper()}] Fatal: {e}")
            import traceback
            traceback.print_exc()
        finally:
            if self.driver:
                self.driver.quit()
                print(f"[{self.category.upper()}] Browser closed")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Download fonts by category')
    parser.add_argument('category', choices=['sans-serif', 'serif'], help='Font category')
    parser.add_argument('--start', type=int, default=1, help='Starting page (default: 1)')
    args = parser.parse_args()
    
    print("="*60)
    print(f"Font Downloader - {args.category.upper()}")
    print(f"Target: {TARGET_FONTS} fonts")
    print(f"Starting page: {args.start}")
    print("="*60)
    
    downloader = FontDownloader(args.category, args.start)
    downloader.run()
    
    final_count = count_fonts(args.category)
    print(f"\n{'='*60}")
    print(f"DONE: {final_count} fonts in {DOWNLOADS_DIR / args.category}")
    print(f"{'='*60}")

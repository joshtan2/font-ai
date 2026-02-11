"""
DaFont Font Downloader
Downloads serif and sans-serif fonts from DaFont for AI model training.
"""

import os
import time
import json
import zipfile
import shutil
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
try:
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
    USE_WEBDRIVER_MANAGER = True
except ImportError:
    USE_WEBDRIVER_MANAGER = False

# Constants
SANS_SERIF_CAT = 501
SERIF_CAT = 502
TARGET_FONTS_PER_CATEGORY = 500
DELAY_BETWEEN_DOWNLOADS = 3  # seconds
MAX_RETRIES = 3
DOWNLOAD_TIMEOUT = 30  # seconds

# Paths
BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "fonts"
SERIF_DIR = DOWNLOADS_DIR / "serif"
SANS_SERIF_DIR = DOWNLOADS_DIR / "sans-serif"
TEMP_DIR = DOWNLOADS_DIR / "temp"
METADATA_FILE = BASE_DIR / "fonts_metadata.json"
PROGRESS_FILE = BASE_DIR / "download_progress.json"


class DaFontDownloader:
    """Downloads fonts from DaFont website."""
    
    def __init__(self):
        """Initialize the downloader with Chrome WebDriver."""
        self.driver = None
        self.metadata = []
        self.progress = self.load_progress()
        self.setup_directories()
        
    def setup_directories(self):
        """Create necessary directories."""
        SERIF_DIR.mkdir(parents=True, exist_ok=True)
        SANS_SERIF_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        
    def setup_driver(self):
        """Set up Chrome WebDriver with download preferences."""
        chrome_options = webdriver.ChromeOptions()
        
        # Set download directory to temp folder
        prefs = {
            "download.default_directory": str(TEMP_DIR.absolute()),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        # Visible mode for debugging
        # chrome_options.add_argument("--headless")  # Uncomment for headless mode
        
        # Try multiple methods to initialize Chrome
        try:
            if USE_WEBDRIVER_MANAGER:
                # Try with webdriver_manager first
                try:
                    service = Service(ChromeDriverManager().install())
                    self.driver = webdriver.Chrome(service=service, options=chrome_options)
                except Exception as wdm_error:
                    print(f"WebDriver Manager failed: {wdm_error}")
                    print("Trying direct Chrome initialization...")
                    self.driver = webdriver.Chrome(options=chrome_options)
            else:
                # Use direct Chrome initialization
                self.driver = webdriver.Chrome(options=chrome_options)
            
            self.driver.implicitly_wait(10)
            print("Chrome WebDriver initialized successfully")
            
        except Exception as e:
            print(f"Error setting up Chrome: {e}")
            print("\nPlease ensure:")
            print("1. Google Chrome is installed")
            print("2. ChromeDriver is installed and in your PATH")
            print("   Download from: https://chromedriver.chromium.org/downloads")
            print("   Or run: pip install webdriver-manager")
            raise
        
    def load_progress(self):
        """Load download progress from file."""
        if PROGRESS_FILE.exists():
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"serif": [], "sans_serif": []}
    
    def save_progress(self):
        """Save download progress to file."""
        with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, indent=2, ensure_ascii=False)
    
    def save_metadata(self):
        """Save font metadata to file."""
        with open(METADATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, indent=2, ensure_ascii=False)
    
    def scrape_category(self, category_id, category_name, target_count):
        """
        Scrape font URLs from a category.
        
        Args:
            category_id: DaFont category ID
            category_name: Name for logging (serif or sans_serif)
            target_count: Number of fonts to collect
            
        Returns:
            List of font page URLs
        """
        print(f"\n{'='*60}")
        print(f"Scraping {category_name} fonts (target: {target_count})")
        print(f"{'='*60}")
        
        font_urls = []
        page = 1
        
        while len(font_urls) < target_count:
            url = f"https://www.dafont.com/theme.php?cat={category_id}&page={page}"
            print(f"\nPage {page}: {url}")
            
            try:
                self.driver.get(url)
                time.sleep(2)  # Wait for page load
                
                # Find all font links (ending with .font)
                font_links = self.driver.find_elements(By.CSS_SELECTOR, "a[href$='.font']")
                
                if not font_links:
                    print(f"No more fonts found on page {page}. Stopping.")
                    break
                
                # Extract URLs
                page_urls = []
                for link in font_links:
                    href = link.get_attribute('href')
                    if href and href not in font_urls:
                        page_urls.append(href)
                        font_urls.append(href)
                        
                        if len(font_urls) >= target_count:
                            break
                
                print(f"  Found {len(page_urls)} fonts on this page (total: {len(font_urls)})")
                page += 1
                
            except Exception as e:
                print(f"Error scraping page {page}: {e}")
                page += 1
                continue
        
        print(f"\nCollected {len(font_urls)} {category_name} font URLs")
        return font_urls[:target_count]
    
    def wait_for_download(self, timeout=DOWNLOAD_TIMEOUT):
        """Wait for download to complete."""
        end_time = time.time() + timeout
        check_count = 0
        
        while time.time() < end_time:
            check_count += 1
            
            # Check if any new zip files exist
            zip_files = list(TEMP_DIR.glob("*.zip"))
            
            if zip_files:
                # ZIP file exists - verify it's complete
                zip_file = zip_files[-1]
                current_size = zip_file.stat().st_size
                
                if current_size > 0:
                    # Wait a moment and check size hasn't changed (truly complete)
                    time.sleep(0.3)
                    final_size = zip_file.stat().st_size
                    
                    if current_size == final_size:
                        # Size stable - download complete
                        print(f"    Downloaded: {zip_file.name} ({final_size} bytes)")
                        return zip_file
            
            time.sleep(1)
        
        print(f"    Timeout after {timeout}s - no ZIP file found")
        # Show what's in temp directory
        temp_contents = list(TEMP_DIR.glob("*"))
        if temp_contents:
            print(f"    Temp directory contents: {[f.name for f in temp_contents]}")
        return None
    
    def extract_font_metadata(self, font_url):
        """
        Extract metadata from a font page.
        
        Args:
            font_url: URL of the font page
            
        Returns:
            Dictionary with font metadata
        """
        try:
            # Extract font name from heading
            font_name = self.driver.find_element(By.CSS_SELECTOR, "h1, .lv1left strong").text
        except:
            font_name = "Unknown"
        
        try:
            # Extract author
            author = self.driver.find_element(By.CSS_SELECTOR, "a[href*='.d']").text
        except:
            author = "Unknown"
        
        try:
            # Extract license info
            license_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Free') or contains(text(), 'GPL') or contains(text(), 'OFL') or contains(text(), 'Public')]")
            license_info = " | ".join([el.text for el in license_elements[:3]]) if license_elements else "Unknown"
        except:
            license_info = "Unknown"
        
        return {
            "name": font_name,
            "author": author,
            "license": license_info,
            "source_url": font_url
        }
    
    def download_font(self, font_url, category_name, retries=0):
        """
        Download a single font.
        
        Args:
            font_url: URL of the font page
            category_name: Category name (serif or sans_serif)
            retries: Current retry count
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Navigate to font page
            print(f"  Navigating to font page...")
            self.driver.get(font_url)
            time.sleep(2)
            
            # Extract metadata
            metadata = self.extract_font_metadata(font_url)
            print(f"  Font name: {metadata['name']}")
            
            # Clear temp directory
            print(f"  Clearing temp directory...")
            for file in TEMP_DIR.glob("*"):
                if file.is_file():
                    file.unlink()
            
            # Find and click download link
            try:
                download_link = self.driver.find_element(By.CSS_SELECTOR, "a[href*='dl.dafont.com/dl/?f=']")
                download_url = download_link.get_attribute('href')
                print(f"  Download URL: {download_url}")
                
                # Navigate to download URL directly
                self.driver.get(download_url)
                
                # Wait for download to complete
                zip_file = self.wait_for_download()
                
                if zip_file and zip_file.exists():
                    print(f"  ZIP file downloaded: {zip_file.name}")
                    # Extract fonts
                    extracted_files = self.extract_fonts(zip_file, category_name)
                    
                    if extracted_files:
                        metadata["files"] = extracted_files
                        self.metadata.append(metadata)
                        self.progress[category_name].append(font_url)
                        print(f"  ✓ {metadata['name']} - {len(extracted_files)} file(s)")
                        return True
                    else:
                        print(f"  ✗ No font files found in ZIP")
                        return False
                else:
                    print(f"  ✗ Download timeout - no ZIP file found in {TEMP_DIR}")
                    # List what's in temp dir
                    temp_contents = list(TEMP_DIR.glob("*"))
                    print(f"  Temp directory contents: {[f.name for f in temp_contents]}")
                    return False
                    
            except NoSuchElementException:
                print(f"  ✗ Download link not found")
                return False
                
        except Exception as e:
            print(f"  ✗ Error: {e}")
            
            if retries < MAX_RETRIES:
                print(f"  Retrying ({retries + 1}/{MAX_RETRIES})...")
                time.sleep(2)
                return self.download_font(font_url, category_name, retries + 1)
            
            return False
    
    def extract_fonts(self, zip_path, category_name):
        """
        Extract font files from ZIP.
        
        Args:
            zip_path: Path to ZIP file
            category_name: Category name for destination folder
            
        Returns:
            List of extracted file paths
        """
        extracted_files = []
        dest_dir = SERIF_DIR if category_name == "serif" else SANS_SERIF_DIR
        
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # Extract all files
                for file_info in zip_ref.filelist:
                    filename = file_info.filename
                    
                    # Check if it's a font file
                    if filename.lower().endswith(('.ttf', '.otf', '.woff', '.woff2')):
                        # Extract to temp
                        zip_ref.extract(filename, TEMP_DIR)
                        
                        # Get just the filename without path
                        base_filename = os.path.basename(filename)
                        
                        # Copy to destination
                        src_path = TEMP_DIR / filename
                        dest_path = dest_dir / base_filename
                        
                        # Handle duplicates
                        counter = 1
                        while dest_path.exists():
                            name, ext = os.path.splitext(base_filename)
                            dest_path = dest_dir / f"{name}_{counter}{ext}"
                            counter += 1
                        
                        shutil.copy2(src_path, dest_path)
                        extracted_files.append(str(dest_path))
            
            # Clean up
            zip_path.unlink()
            
        except Exception as e:
            print(f"  Error extracting ZIP: {e}")
        
        return extracted_files
    
    def download_category(self, category_id, category_name, target_count):
        """
        Download all fonts from a category.
        
        Args:
            category_id: DaFont category ID
            category_name: Category name (serif or sans_serif)
            target_count: Number of fonts to download
        """
        # Scrape font URLs
        font_urls = self.scrape_category(category_id, category_name, target_count)
        
        # Filter out already downloaded fonts
        remaining_urls = [url for url in font_urls if url not in self.progress[category_name]]
        
        if not remaining_urls:
            print(f"\nAll {category_name} fonts already downloaded!")
            return
        
        print(f"\n{'='*60}")
        print(f"Downloading {category_name} fonts: {len(remaining_urls)} remaining")
        print(f"{'='*60}")
        
        successful = 0
        failed = 0
        
        for i, font_url in enumerate(remaining_urls, 1):
            print(f"\n[{i}/{len(remaining_urls)}] {font_url}")
            
            if self.download_font(font_url, category_name):
                successful += 1
            else:
                failed += 1
            
            # Save progress periodically
            if i % 10 == 0:
                self.save_progress()
                self.save_metadata()
                print(f"\n  Progress saved (Success: {successful}, Failed: {failed})")
            
            # Delay between downloads
            if i < len(remaining_urls):
                time.sleep(DELAY_BETWEEN_DOWNLOADS)
        
        # Final save
        self.save_progress()
        self.save_metadata()
        
        print(f"\n{'='*60}")
        print(f"{category_name.upper()} COMPLETE")
        print(f"  Successful: {successful}")
        print(f"  Failed: {failed}")
        print(f"  Total: {len(self.progress[category_name])}")
        print(f"{'='*60}")
    
    def run(self):
        """Main execution method."""
        try:
            print("Setting up Chrome WebDriver...")
            self.setup_driver()
            
            print(f"\nDownload directory: {DOWNLOADS_DIR}")
            print(f"Target: {TARGET_FONTS_PER_CATEGORY} fonts per category")
            print(f"Categories: Serif (cat={SERIF_CAT}), Sans-Serif (cat={SANS_SERIF_CAT})")
            
            # Download sans-serif fonts
            self.download_category(SANS_SERIF_CAT, "sans_serif", TARGET_FONTS_PER_CATEGORY)
            
            # Download serif fonts
            self.download_category(SERIF_CAT, "serif", TARGET_FONTS_PER_CATEGORY)
            
            # Final summary
            print(f"\n{'='*60}")
            print("DOWNLOAD COMPLETE")
            print(f"{'='*60}")
            print(f"Sans-serif fonts: {len(self.progress['sans_serif'])}")
            print(f"Serif fonts: {len(self.progress['serif'])}")
            print(f"Total fonts: {len(self.metadata)}")
            print(f"\nMetadata saved to: {METADATA_FILE}")
            print(f"Fonts saved to: {DOWNLOADS_DIR}")
            print(f"{'='*60}")
            
        except KeyboardInterrupt:
            print("\n\nDownload interrupted by user.")
            self.save_progress()
            self.save_metadata()
            print("Progress saved. Run the script again to resume.")
            
        except Exception as e:
            print(f"\n\nFatal error: {e}")
            self.save_progress()
            self.save_metadata()
            
        finally:
            if self.driver:
                self.driver.quit()
                print("\nBrowser closed.")


if __name__ == "__main__":
    downloader = DaFontDownloader()
    downloader.run()

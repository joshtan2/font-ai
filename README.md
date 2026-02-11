# font-ai

Automated font downloader from DaFont for AI model training. Downloads 1,000 fonts (500 serif + 500 sans-serif) using Selenium WebDriver.

## Features

- 🤖 Automated scraping of DaFont category pages
- 📦 Downloads and extracts font files (TTF, OTF, WOFF, WOFF2)
- 📊 Progress tracking with resume capability
- 📝 Metadata logging (font name, author, license, source URL)
- 🔄 Automatic retry on failures (3 attempts)
- 🗂️ Organized folder structure (serif/sans-serif)

## Setup

1. **Install Python 3.8+** (if not already installed)

2. **Create virtual environment** (recommended):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

## Usage

Run the downloader script:
```powershell
python font_downloader.py
```

The script will:
1. Open Chrome browser (visible mode for debugging)
2. Navigate to DaFont category pages
3. Scrape font URLs (500 sans-serif + 500 serif)
4. Download each font as a ZIP file
5. Extract TTF/OTF files to organized folders
6. Save progress and metadata

## Output Structure

```
C:\Users\Josh\Downloads\fonts\
├── serif\
│   ├── Font1-Regular.ttf
│   ├── Font2-Bold.otf
│   └── ...
├── sans-serif\
│   ├── Font3-Regular.ttf
│   ├── Font4-Light.otf
│   └── ...
└── temp\  (temporary download folder, auto-cleaned)
```

## Progress Files

- **`fonts_metadata.json`**: Complete metadata for all downloaded fonts
  - Font name, author, license, source URL, file paths
  
- **`download_progress.json`**: Tracks downloaded font URLs
  - Enables resume functionality if interrupted

## Configuration

Edit constants in `font_downloader.py`:

```python
SANS_SERIF_CAT = 501          # DaFont category ID for sans-serif
SERIF_CAT = 502               # DaFont category ID for serif
TARGET_FONTS_PER_CATEGORY = 500  # Fonts per category
DELAY_BETWEEN_DOWNLOADS = 3   # Seconds between downloads
MAX_RETRIES = 3               # Retry attempts for failed downloads
```

## Resume Interrupted Downloads

If the script is interrupted (Ctrl+C or error), simply run it again:
```powershell
python font_downloader.py
```

Progress is automatically loaded from `download_progress.json` and only remaining fonts will be downloaded.

## Notes

- **Browser Mode**: Runs in visible mode for debugging. To enable headless mode, uncomment line 53 in `font_downloader.py`
- **License**: All fonts are downloaded regardless of license. Check `fonts_metadata.json` for license information before commercial use
- **Rate Limiting**: 3-second delay between downloads to avoid overwhelming DaFont servers
- **Research Purpose**: This tool is intended for research and AI model training purposes

## Requirements

- Python 3.8+
- Chrome browser
- selenium 4.16.0
- webdriver-manager 4.0.1

## Troubleshooting

**Chrome driver issues**: The script automatically downloads the correct ChromeDriver using `webdriver-manager`.

**Download timeout**: If downloads are slow, increase `DOWNLOAD_TIMEOUT` in the script (default: 30 seconds).

**Duplicate fonts**: The script automatically handles duplicates by appending numbers to filenames.

## License

MIT License - See LICENSE file for details.

---

**Note**: This tool scrapes DaFont which may have terms of service restrictions on automated access. Use responsibly and for research/educational purposes only.

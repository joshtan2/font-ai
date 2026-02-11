# Data Collection Scripts

Scripts for downloading and preparing font datasets from DaFont.

## Scripts

### Download Scripts
- **`font_downloader.py`** - Main comprehensive downloader (both categories sequentially)
- **`download_fonts.py`** - Single category downloader with CLI arguments
- **`parallel_downloader.py`** - Download serif and sans-serif in parallel
- **`quick_downloader.py`** - Fast downloader (downloads as it scrapes)

### Cleanup Scripts
- **`cleanup_fonts.py`** - Remove bold, italic, and variant fonts (keep regular only)

### Test Scripts
- **`simple_test.py`** - Test download mechanism with single font
- **`test_download.py`** - Debug download selectors and links

## Usage

```powershell
# Download sans-serif fonts starting from page 1
python download_fonts.py sans-serif

# Download serif fonts starting from page 5
python download_fonts.py serif --start 5

# Download both categories in parallel
python parallel_downloader.py

# Clean up variant fonts (keep regular only)
python cleanup_fonts.py
```

## Output

Fonts are saved to `../fonts/`:
- `../fonts/sans-serif/` - Sans-serif TTF/OTF files
- `../fonts/serif/` - Serif TTF/OTF files

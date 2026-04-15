import json
import sys
import os
import requests
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, urlunparse, urljoin
import threading
import time

from lxml import etree, html
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Create IST timezone
IST = timezone(timedelta(hours=5, minutes=30))

# Global session state for recovery
SESSION_STATE = {}

# File type mappings
FILE_TYPES = {
    'images': {
        'extensions': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg', '.ico', '.tiff'],
        'code': 'i',
        'name': 'Images'
    },
    'videos': {
        'extensions': ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v'],
        'code': 'v',
        'name': 'Videos'
    },
    'audio': {
        'extensions': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma'],
        'code': 'm',
        'name': 'Audio'
    },
    'documents': {
        'extensions': ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt'],
        'code': 'd',
        'name': 'Documents'
    },
    'archives': {
        'extensions': ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2'],
        'code': 'a',
        'name': 'Archives'
    }
}

def save_session_state(session_dir: str, state_data: dict) -> None:
    """
    Save session state to disk for crash recovery.
    
    Args:
        session_dir (str): Session directory path
        state_data (dict): Current session state
    """
    try:
        state_file = Path(session_dir) / ".session_state.json"
        state_data['last_updated'] = datetime.now(IST).isoformat()
        
        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(state_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Could not save session state: {e}")

def load_session_state(session_dir: str) -> dict:
    """
    Load session state from disk for crash recovery.
    
    Args:
        session_dir (str): Session directory path
        
    Returns:
        dict: Previous session state or empty dict
    """
    try:
        state_file = Path(session_dir) / ".session_state.json"
        if state_file.exists():
            with open(state_file, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"⚠️ Could not load session state: {e}")
    return {}

def create_session_directories(url: str) -> tuple[str, str, str]:
    """
    Create structured directories for the session.
    
    Args:
        url (str): The website URL
        
    Returns:
        tuple: (session_dir, reports_dir, downloads_dir)
    """
    try:
        domain = urlparse(url).netloc.replace('www.', '').replace('.', '_')
        timestamp = datetime.now(IST).strftime("%Y-%m-%d--%H-%M-%S")
        
        # Main session directory: results/amazon_in--2025-09-28--14-30-45/
        session_dir = Path("results") / f"{domain}--{timestamp}"
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Reports subdirectory for MD files
        reports_dir = session_dir / "reports"
        reports_dir.mkdir(exist_ok=True)
        
        # Downloads subdirectory for files
        downloads_dir = session_dir / "downloads"
        downloads_dir.mkdir(exist_ok=True)
        
        # Initialize session state
        global SESSION_STATE
        SESSION_STATE = {
            'url': url,
            'session_dir': str(session_dir),
            'reports_dir': str(reports_dir),
            'downloads_dir': str(downloads_dir),
            'status': 'initialized',
            'elements_processed': 0,
            'files_downloaded': 0,
            'start_time': datetime.now(IST).isoformat()
        }
        save_session_state(str(session_dir), SESSION_STATE)
        
        return str(session_dir), str(reports_dir), str(downloads_dir)
    
    except Exception as e:
        print(f"⚠️ Error creating directories: {e}")
        # Fallback
        timestamp = datetime.now(IST).strftime("%Y-%m-%d--%H-%M-%S")
        session_dir = Path("results") / f"session--{timestamp}"
        session_dir.mkdir(parents=True, exist_ok=True)
        return str(session_dir), str(session_dir), str(session_dir)

def get_valid_url(user_url: str) -> str:
    """
    Validate and format the input URL.
    If no scheme is present, prepend 'http://'.

    Args:
        user_url (str): The user input URL.

    Returns:
        str: Properly formatted URL.

    Raises:
        ValueError: If the URL is invalid after processing.
    """
    parsed = urlparse(user_url.strip())
    if not parsed.scheme:
        parsed = parsed._replace(scheme='http')
        url = urlunparse(parsed)
    else:
        url = user_url.strip()

    parsed = urlparse(url)
    if not parsed.netloc:
        raise ValueError(f"Invalid URL provided: '{user_url}'")
    return url

def fetch_page_html(url: str, timeout: int = 45000) -> str:
    """
    Launch a headless browser with Playwright and fetch the page HTML after full load,
    handling popups, overlays, and dialogs gracefully.

    Args:
        url (str): URL to navigate to.
        timeout (int): Maximum wait time in ms for page load.

    Returns:
        str: HTML content of the loaded page.

    Raises:
        RuntimeError: On navigation or fetching failure.
    """
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            # Handle native dialogs by automatically dismissing them
            page.on("dialog", lambda dialog: dialog.dismiss())

            # Navigate with wait_until networkidle to wait for full loading including JS
            page.goto(url, wait_until="networkidle", timeout=timeout)

            # Short delay to allow any dynamic content or overlays to appear
            page.wait_for_timeout(1000)
            
            # Try to click common buttons that might be part of popups/overlays
            try:
                for selector in ['button:has-text("Accept")', 
                               'button:has-text("I Accept")', 
                               'button:has-text("Accept All")', 
                               'button:has-text("Continue")']:
                    try:
                        page.click(selector, timeout=1000)
                    except:
                        pass  # Ignore if not found or can't click
            except:
                pass  # Ignore all errors from trying to close dialogs

            # Capture final content
            html_content = page.content()

            browser.close()
            return html_content
    except Exception as e:
        raise RuntimeError(f"Failed to fetch page content: {str(e)}")

def generate_xpath(element: etree._Element) -> str:
    """
    Generate the XPath for a given lxml element.

    Args:
        element (etree._Element): The element to generate XPath for.

    Returns:
        str: XPath string.
    """
    return element.getroottree().getpath(element)

def generate_css_selector(element: etree._Element) -> str:
    """
    Generate a CSS selector for the element based on tag, id, and classes.

    Args:
        element (etree._Element): The element to generate selector for.

    Returns:
        str: CSS selector string.
    """
    tag = element.tag
    if tag is etree.Comment:
        return ''
    
    # Handle special cases
    if not isinstance(tag, str):
        return str(tag)
        
    selector = tag
    el_id = element.get('id')
    if el_id:
        # Escape special characters in ID
        el_id = el_id.replace(' ', '\\ ').replace(':', '\\:')
        selector += f"#{el_id}"
        return selector  # id is unique, no need to add classes

    classes = element.get('class')
    if classes:
        class_list = [cls.strip() for cls in classes.split() if cls.strip()]
        for cls in class_list:
            # Escape special characters in class names
            cls = cls.replace(' ', '\\ ').replace(':', '\\:')
            selector += f".{cls}"
    return selector

def truncate_text(text: str, limit: int) -> str:
    """
    Truncate the text to a certain character limit, adding ellipsis if truncated.

    Args:
        text (str): Text to truncate.
        limit (int): Maximum allowed length.

    Returns:
        str: Truncated text.
    """
    if len(text) > limit:
        return text[:limit] + "..."
    return text

def extract_elements_data_incremental(html_content: str, session_dir: str) -> list[dict]:
    """
    Parse HTML content and extract data incrementally with real-time saving.
    """
    parser = html.HTMLParser(encoding='utf-8')
    tree = html.fromstring(html_content, parser=parser)
    
    elements_data = []
    temp_file = Path(session_dir) / "elements_temp.jsonl"
    
    print(f"🔄 Processing HTML elements (saving incrementally)...")
    
    total_elements = len(list(tree.iter()))
    processed = 0
    
    with open(temp_file, 'w', encoding='utf-8') as f:
        for index, el in enumerate(tree.iter()):
            # Skip comments and processing instructions
            if isinstance(el, etree._Comment) or isinstance(el, etree._ProcessingInstruction):
                continue

            try:
                xpath = generate_xpath(el)
                css_selector = generate_css_selector(el)
                tag = el.tag if isinstance(el.tag, str) else str(el.tag)

                attributes = {k: v for k, v in el.attrib.items()}
                attributes_json = json.dumps(attributes, ensure_ascii=False)

                text_snippet = (el.text or "").strip()
                if not text_snippet:
                    try:
                        text_snippet = el.text_content().strip()
                    except:
                        text_snippet = ""
                text_snippet = truncate_text(text_snippet, 300)

                try:
                    outer_html = etree.tostring(el, encoding="unicode", with_tail=False, pretty_print=False)
                except:
                    outer_html = f"<{tag}>"
                outer_html = truncate_text(outer_html, 800)

                element_data = {
                    "index": index + 1,
                    "xpath": xpath,
                    "css_selector": css_selector,
                    "tag": tag,
                    "attributes_json": attributes_json,
                    "text_snippet": text_snippet,
                    "outer_html": outer_html,
                }
                
                elements_data.append(element_data)
                
                # Write each element to temp file immediately
                f.write(json.dumps(element_data, ensure_ascii=False) + '\n')
                f.flush()
                
                processed += 1
                
                # Update progress every 25 elements with progress bar
                if processed % 25 == 0 or processed == total_elements:
                    progress = (processed / total_elements) * 100
                    
                    # Create progress bar
                    bar_length = 30
                    filled_length = int(bar_length * progress / 100)
                    bar = '█' * filled_length + '░' * (bar_length - filled_length)
                    
                    print(f"\r   📊 [{bar}] {processed}/{total_elements} ({progress:.1f}%)", end='', flush=True)
                    
                    # Update session state
                    global SESSION_STATE
                    SESSION_STATE['elements_processed'] = processed
                    SESSION_STATE['status'] = f'processing_elements_{progress:.1f}%'
                    save_session_state(session_dir, SESSION_STATE)
                
            except Exception as e:
                print(f"\n⚠️ Skipping element {index + 1}: {e}", file=sys.stderr)
                continue
    
    print(f"\n✅ Processed {processed} elements")
    return elements_data

def write_markdown_report_incremental(url: str, session_dir: str, elements_file: str) -> str:
    """
    Write markdown report from temporary elements file.
    
    Args:
        url (str): The URL analyzed
        session_dir (str): Session directory
        elements_file (str): Path to temporary elements file
        
    Returns:
        str: Path to markdown report
    """
    timestamp = datetime.now(IST).strftime("%Y-%m-%d--%H-%M-%S IST")
    
    # Create markdown file path
    domain = urlparse(url).netloc.replace('www.', '').replace('.', '_')
    timestamp_str = datetime.now(IST).strftime("%Y-%m-%d--%H-%M-%S")
    filename = f"{domain}_{timestamp_str}.md"
    
    reports_dir = Path(session_dir) / "reports"
    report_path = reports_dir / filename
    
    print(f"📝 Writing markdown report...")
    
    # Count total elements first
    total_elements = 0
    with open(elements_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                total_elements += 1
    
    # Write markdown report
    with open(report_path, "w", encoding="utf-8") as md_file:
        md_file.write(f"# Elements for {url}\n\n")
        md_file.write(f"**Extraction timestamp:** {timestamp}\n\n")
        md_file.write(f"**Total elements found:** {total_elements}\n\n")
        
        # Read and write elements incrementally
        with open(elements_file, 'r', encoding='utf-8') as elem_file:
            for line_num, line in enumerate(elem_file, 1):
                if not line.strip():
                    continue
                    
                try:
                    el = json.loads(line)
                    md_file.write(f"## {el['index']}. {el['tag']}\n\n")
                    md_file.write(f"- **XPath:** `{el['xpath']}`\n")
                    md_file.write(f"- **CSS selector:** `{el['css_selector']}`\n")
                    md_file.write(f"- **Tag name:** `{el['tag']}`\n")
                    md_file.write(f"- **Attributes:** `{el['attributes_json']}`\n")
                    md_file.write(f"- **Text snippet:**\n\n```\n{el['text_snippet']}\n```\n\n")
                    md_file.write(f"- **Truncated outer HTML:**\n\n```html\n{el['outer_html']}\n```\n\n")
                    
                    # Flush every 10 elements
                    if line_num % 10 == 0:
                        md_file.flush()
                        
                except json.JSONDecodeError:
                    print(f"⚠️ Skipping malformed line {line_num}")
                    continue
    
    return str(report_path)

def get_file_type(url: str) -> str:
    """
    Determine file type based on URL extension.
    
    Args:
        url (str): File URL
        
    Returns:
        str: File type category or 'other'
    """
    try:
        path = urlparse(url).path.lower()
        for file_type, config in FILE_TYPES.items():
            for ext in config['extensions']:
                if path.endswith(ext):
                    return file_type
        return 'other'
    except:
        return 'other'

def extract_files_from_html(html_content: str, base_url: str) -> dict:
    """
    Extract all file links from HTML content.
    
    Args:
        html_content (str): HTML content
        base_url (str): Base URL for resolving relative links
        
    Returns:
        dict: Dictionary of file types and their URLs
    """
    try:
        parser = html.HTMLParser(encoding='utf-8')
        tree = html.fromstring(html_content, parser=parser)
    except Exception as e:
        print(f"⚠️ Error parsing HTML for file extraction: {e}")
        return {file_type: [] for file_type in FILE_TYPES.keys()}
    
    files = {file_type: [] for file_type in FILE_TYPES.keys()}
    files['other'] = []
    
    # Extract from various HTML elements
    selectors = [
        ('img', 'src'),
        ('img', 'data-src'),  # Lazy loading images
        ('video', 'src'),
        ('audio', 'src'),
        ('source', 'src'),
        ('a', 'href'),
        ('link', 'href'),
        ('embed', 'src'),
        ('object', 'data')
    ]
    
    for tag, attr in selectors:
        try:
            elements = tree.xpath(f'//{tag}[@{attr}]')
        except Exception as e:
            print(f"⚠️ XPath error for {tag}[@{attr}]: {e}")
            continue
            
        for element in elements:
            try:
                url = element.get(attr)
                if not url or len(url.strip()) == 0:
                    continue
                    
                # Resolve relative URLs
                full_url = urljoin(base_url, url.strip())
                
                # Skip data URLs, javascript, mailto, and empty/invalid URLs
                if full_url.startswith(('data:', 'javascript:', 'mailto:', '#', 'tel:')):
                    continue
                
                # Skip URLs that don't look like actual files
                parsed_url = urlparse(full_url)
                if not parsed_url.path or parsed_url.path == '/' or parsed_url.path == '':
                    continue
                    
                file_type = get_file_type(full_url)
                
                # Create better filename
                filename = Path(parsed_url.path).name
                
                # If no filename from path, create one from URL
                if not filename or filename == '':
                    # Use last part of path or generate from URL hash
                    path_parts = [p for p in parsed_url.path.split('/') if p and len(p) > 1]
                    if path_parts:
                        filename = f"{path_parts[-1][:50]}.unknown"  # Limit length
                    else:
                        # Create filename from URL hash
                        url_hash = str(abs(hash(full_url)))[-8:]
                        filename = f"file_{url_hash}.unknown"
                
                # Ensure filename is filesystem-safe
                filename = "".join(c for c in filename if c.isalnum() or c in '._-')
                if not filename or len(filename) < 2:
                    url_hash = str(abs(hash(full_url)))[-8:]
                    filename = f"file_{url_hash}.unknown"
                
                # Limit filename length
                if len(filename) > 200:
                    name, ext = Path(filename).stem[:180], Path(filename).suffix
                    filename = f"{name}{ext}"
                
                # Check for duplicates
                if full_url not in [f['url'] for f in files[file_type]]:
                    files[file_type].append({
                        'url': full_url,
                        'element': tag,
                        'filename': filename
                    })
            except Exception as e:
                continue
    
    return files

def download_file_with_progress(url: str, download_dir: str, filename: str, session_dir: str) -> tuple[bool, str]:
    """
    Download a single file with progress tracking and better error handling.
    
    Returns:
        tuple[bool, str]: (Success status, Error message if any)
    """
    try:
        # Ensure download directory exists
        Path(download_dir).mkdir(parents=True, exist_ok=True)
        
        # Validate filename
        if not filename or filename in ['', '.', '..']:
            url_hash = str(abs(hash(url)))[-8:]
            filename = f"file_{url_hash}.unknown"
        
        # Add better headers and handle redirects
        response = requests.get(url, stream=True, timeout=30, allow_redirects=True, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        response.raise_for_status()
        
        filepath = Path(download_dir) / filename
        
        # Ensure parent directory exists
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Get content length if available
        total_size = int(response.headers.get('content-length', 0))
        
        with open(filepath, 'wb') as f:
            if total_size == 0:
                # If no content-length, just download
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            else:
                # Show mini progress for large files
                downloaded = 0
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 1024*1024:  # Show progress for files > 1MB
                            percent = (downloaded / total_size) * 100
                            print(f"\r      ⬇️ {percent:.1f}%", end='', flush=True)
                
                if total_size > 1024*1024:
                    print()  # New line after progress
        
        # Verify file was created and has content
        if filepath.exists() and filepath.stat().st_size > 0:
            # Update download progress
            global SESSION_STATE
            SESSION_STATE['files_downloaded'] += 1
            save_session_state(session_dir, SESSION_STATE)
            return True, ""
        else:
            return False, "File not created or empty"
            
    except requests.RequestException as e:
        return False, f"Network error: {str(e)}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def display_found_files(files: dict) -> None:
    """
    Display found files by category with better formatting and file info.
    """
    total_files = sum(len(file_list) for file_list in files.values())
    
    if total_files == 0:
        print("\n📁 No downloadable files found!")
        return
    
    print(f"\n📁 Found {total_files} files:")
    print("=" * 60)
    
    for file_type, file_list in files.items():
        if file_list and file_type in FILE_TYPES:
            config = FILE_TYPES[file_type]
            print(f"\n{config['code'].upper()} = {config['name']} ({len(file_list)} files)")
            for i, file_info in enumerate(file_list[:5], 1):  # Show first 5
                filename = file_info['filename'][:40] + '...' if len(file_info['filename']) > 40 else file_info['filename']
                
                # Try to get file size from URL (basic check)
                try:
                    head_response = requests.head(file_info['url'], timeout=5)
                    size = head_response.headers.get('content-length')
                    if size:
                        size_mb = int(size) / (1024 * 1024)
                        if size_mb > 1:
                            size_info = f" ({size_mb:.1f}MB)"
                        else:
                            size_info = f" ({int(size)/1024:.0f}KB)"
                    else:
                        size_info = ""
                except:
                    size_info = ""
                
                print(f"   {i}. {filename}{size_info}")
            if len(file_list) > 5:
                print(f"   ... and {len(file_list) - 5} more")
                
        elif file_list and file_type == 'other':
            # Filter out invalid other files
            valid_other_files = [f for f in file_list if f['filename'] not in ['unnamed', '', 'file_.unknown'] and len(f['filename']) > 2]
            if valid_other_files:
                print(f"\nO = Other files ({len(valid_other_files)} files)")
                for i, file_info in enumerate(valid_other_files[:3], 1):  # Show first 3
                    filename = file_info['filename'][:40] + '...' if len(file_info['filename']) > 40 else file_info['filename']
                    print(f"   {i}. {filename}")
                if len(valid_other_files) > 3:
                    print(f"   ... and {len(valid_other_files) - 3} more")
            else:
                print(f"\nO = Other files (0 valid files)")


def download_files_incremental(files: dict, base_url: str, downloads_dir: str, session_dir: str) -> None:
    """
    Download selected file types with enhanced progress tracking.
    """
    print(f"\n📥 Download directory: {downloads_dir}")
    
    # Filter out invalid other files
    if files['other']:
        files['other'] = [f for f in files['other'] if f['filename'] not in ['unnamed', '', 'file_.unknown'] and len(f['filename']) > 2]
    
    # Get user selection
    print("\nWhich file types to download?")
    print("Enter codes (e.g., 'iv' for images+videos, 'all' for everything):")
    
    codes_display = []
    for file_type, config in FILE_TYPES.items():
        if files[file_type]:
            codes_display.append(f"{config['code']}={config['name'].lower()}")
    
    if files['other']:
        codes_display.append("o=other")
    
    if not codes_display:
        print("❌ No valid files to download!")
        return
    
    print(f"Available: {', '.join(codes_display)}")
    
    selection = input("Your choice: ").lower().strip()
    
    if selection == 'all':
        selected_types = [ft for ft in files.keys() if files[ft]]
    else:
        selected_types = []
        for char in selection:
            for file_type, config in FILE_TYPES.items():
                if char == config['code'] and files[file_type]:
                    selected_types.append(file_type)
                    break
            if char == 'o' and files['other']:
                selected_types.append('other')
    
    if not selected_types:
        print("❌ No valid selection made!")
        return
    
    # Save download progress to file
    progress_file = Path(session_dir) / "download_progress.jsonl"
    
    # Update session state
    global SESSION_STATE
    SESSION_STATE['status'] = 'downloading_files'
    SESSION_STATE['files_downloaded'] = 0
    save_session_state(session_dir, SESSION_STATE)
    
    # Download selected files
    total_downloaded = 0
    total_failed = 0
    failed_downloads = []
    
    with open(progress_file, 'w', encoding='utf-8') as progress_f:
        for file_type in selected_types:
            if not files[file_type]:
                continue
                
            type_name = FILE_TYPES[file_type]['name'] if file_type in FILE_TYPES else 'Other'
            print(f"\n📂 Downloading {type_name}...")
            
            # Create subdirectory inside downloads
            type_dir = Path(downloads_dir) / file_type
            type_dir.mkdir(parents=True, exist_ok=True)
            
            for i, file_info in enumerate(files[file_type], 1):
                url = file_info['url']
                filename = file_info['filename']
                
                # Skip invalid filenames
                if not filename or filename in ['unnamed', ''] or len(filename) < 2:
                    print(f"   {i}/{len(files[file_type])}: ❌ Skipping invalid filename")
                    total_failed += 1
                    continue
                
                # Handle duplicate filenames
                filepath = type_dir / filename
                counter = 1
                original_filename = filename
                while filepath.exists():
                    name, ext = Path(original_filename).stem, Path(original_filename).suffix
                    filename = f"{name}_{counter}{ext}"
                    filepath = type_dir / filename
                    counter += 1
                
                # Show progress with file number
                truncated_filename = filename[:45] + '...' if len(filename) > 45 else filename
                print(f"   {i}/{len(files[file_type])}: {truncated_filename}")
                
                # Log download attempt
                download_log = {
                    'timestamp': datetime.now(IST).isoformat(),
                    'file_type': file_type,
                    'filename': filename,
                    'url': url,
                    'status': 'attempting'
                }
                progress_f.write(json.dumps(download_log, ensure_ascii=False) + '\n')
                progress_f.flush()
                
                # Download with enhanced error handling
                success, error_msg = download_file_with_progress(url, str(type_dir), filename, session_dir)
                
                if success:
                    total_downloaded += 1
                    download_log['status'] = 'success'
                    print(f"      ✅ Downloaded successfully")
                else:
                    total_failed += 1
                    download_log['status'] = 'failed'
                    download_log['error'] = error_msg
                    failed_downloads.append({'filename': filename, 'error': error_msg, 'url': url})
                    print(f"      ❌ Failed: {error_msg}")
                
                # Update log with final status
                progress_f.write(json.dumps(download_log, ensure_ascii=False) + '\n')
                progress_f.flush()
    
    # Enhanced summary
    print(f"\n📊 Download Summary:")
    print(f"   ✅ Successfully downloaded: {total_downloaded}")
    print(f"   ❌ Failed downloads: {total_failed}")
    print(f"   📁 Location: {downloads_dir}")
    
    # Show failed downloads if any
    if failed_downloads and len(failed_downloads) <= 10:
        print(f"\n❌ Failed Downloads:")
        for i, failed in enumerate(failed_downloads[:10], 1):
            print(f"   {i}. {failed['filename']} - {failed['error']}")
    elif len(failed_downloads) > 10:
        print(f"\n❌ {len(failed_downloads)} downloads failed. Check download_progress.jsonl for details.")
    
    # Show actual directory structure
    print(f"\n📁 Files saved in:")
    downloads_path = Path(downloads_dir)
    if downloads_path.exists():
        total_size = 0
        for subfolder in downloads_path.iterdir():
            if subfolder.is_dir():
                files_in_folder = list(subfolder.glob('*'))
                file_count = len(files_in_folder)
                folder_size = sum(f.stat().st_size for f in files_in_folder if f.is_file())
                folder_size_mb = folder_size / (1024 * 1024)
                total_size += folder_size
                
                if folder_size_mb > 1:
                    size_info = f" ({folder_size_mb:.1f}MB)"
                else:
                    size_info = f" ({folder_size/1024:.0f}KB)"
                
                print(f"   📂 {subfolder.name}/ ({file_count} files{size_info})")
        
        total_size_mb = total_size / (1024 * 1024)
        if total_size_mb > 1:
            print(f"   💾 Total size: {total_size_mb:.1f}MB")
    
    # Final state update
    SESSION_STATE['status'] = 'downloads_completed'
    SESSION_STATE['total_downloaded'] = total_downloaded
    SESSION_STATE['total_failed'] = total_failed
    save_session_state(session_dir, SESSION_STATE)

def write_session_info_final(session_dir: str, url: str, total_elements: int, total_files: int) -> None:
    """
    Write final session information summary.
    """
    try:
        summary_path = Path(session_dir) / "session_info.txt"
        timestamp = datetime.now(IST).strftime("%Y-%m-%d--%H-%M-%S IST")
        
        # Load session state for additional info
        state = load_session_state(session_dir)
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(f"Web Scraping Session Summary\n")
            f.write(f"=" * 40 + "\n\n")
            f.write(f"URL: {url}\n")
            f.write(f"Session Time: {timestamp}\n")
            f.write(f"Start Time: {state.get('start_time', 'Unknown')}\n")
            f.write(f"HTML Elements Found: {total_elements}\n")
            f.write(f"Downloadable Files Found: {total_files}\n")
            f.write(f"Files Downloaded: {state.get('total_downloaded', 'N/A')}\n")
            f.write(f"Download Failures: {state.get('total_failed', 'N/A')}\n\n")
            f.write(f"Directory Structure:\n")
            f.write(f"├── reports/              (Markdown analysis files)\n")
            f.write(f"├── downloads/            (Downloaded files by type)\n")
            f.write(f"├── elements_temp.jsonl   (Backup elements data)\n")
            f.write(f"├── download_progress.jsonl (Download log)\n")
            f.write(f"├── .session_state.json   (Session state backup)\n")
            f.write(f"└── session_info.txt      (This summary)\n")
    except Exception as e:
        print(f"⚠️ Could not write session info: {e}")

def check_recovery_options():
    """Check if there are any incomplete sessions that can be recovered."""
    results_dir = Path("results")
    if not results_dir.exists():
        return
    
    incomplete_sessions = []
    for session_dir in results_dir.iterdir():
        if session_dir.is_dir():
            state_file = session_dir / ".session_state.json"
            if state_file.exists():
                try:
                    with open(state_file, 'r', encoding='utf-8') as f:
                        state = json.load(f)
                    if state.get('status') != 'completed':
                        incomplete_sessions.append({
                            'dir': str(session_dir),
                            'url': state.get('url', 'Unknown'),
                            'status': state.get('status', 'Unknown'),
                            'last_updated': state.get('last_updated', 'Unknown'),
                            'elements_processed': state.get('elements_processed', 0),
                            'files_downloaded': state.get('files_downloaded', 0)
                        })
                except:
                    continue
    
    if incomplete_sessions:
        print(f"\n🔄 Found {len(incomplete_sessions)} incomplete session(s):")
        print("-" * 60)
        for i, session in enumerate(incomplete_sessions, 1):
            print(f"   {i}. {session['url']}")
            print(f"      📊 Status: {session['status']}")
            print(f"      📂 Directory: {session['dir']}")
            print(f"      ⏰ Last updated: {session['last_updated']}")
            print(f"      🔢 Elements processed: {session['elements_processed']}")
            print(f"      📥 Files downloaded: {session['files_downloaded']}")
            print()
        
        print(f"💡 You can manually check these directories for recovered data.")
        print(f"🔄 Data is automatically backed up during processing for recovery.")

def main():
    """Main entry point with crash recovery support."""
    
    # Check for incomplete sessions
    check_recovery_options()
    
    try:
        user_url = input("\nEnter a URL: ")
        url = get_valid_url(user_url)
    except ValueError as ve:
        print(f"Error: {ve}")
        sys.exit(1)

    # Create session directories
    session_dir, reports_dir, downloads_dir = create_session_directories(url)
    print(f"\n📁 Session directory: {session_dir}")
    print(f"💾 Real-time backup enabled - data loss protection active!")

    try:
        print(f"Fetching page content from {url} ...")
        html_content = fetch_page_html(url)
        
        # Update session state
        global SESSION_STATE
        SESSION_STATE['status'] = 'html_fetched'
        save_session_state(session_dir, SESSION_STATE)
        
    except RuntimeError as re:
        print(f"Error: {re}")
        sys.exit(1)

    try:
        # Extract elements with incremental saving
        elements = extract_elements_data_incremental(html_content, session_dir)
        
        SESSION_STATE['status'] = 'elements_extracted'
        save_session_state(session_dir, SESSION_STATE)
        
    except Exception as e:
        print(f"Error during HTML parsing: {e}")
        sys.exit(1)

    # Extract files from HTML
    files = {}
    total_files = 0
    try:
        print("🔍 Scanning for downloadable files...")
        files = extract_files_from_html(html_content, url)
        display_found_files(files)
        
        total_files = sum(len(file_list) for file_list in files.values())
        
        SESSION_STATE['status'] = 'files_scanned'
        SESSION_STATE['total_files_found'] = total_files
        save_session_state(session_dir, SESSION_STATE)
        
        # Ask user if they want to download files
        if total_files > 0:
            download_choice = input("\n💾 Download files? (y/n): ").lower().strip()
            if download_choice == 'y':
                download_files_incremental(files, url, downloads_dir, session_dir)
    except Exception as e:
        print(f"⚠️ Error scanning files: {e}")

    # Generate markdown report from temp file
    temp_elements_file = Path(session_dir) / "elements_temp.jsonl"
    
    try:
        report_path = write_markdown_report_incremental(url, session_dir, str(temp_elements_file))
        print(f"\n📝 Markdown report: {report_path}")
        
        SESSION_STATE['status'] = 'report_generated'
        save_session_state(session_dir, SESSION_STATE)
        
    except IOError as ioe:
        print(f"Error writing the markdown file: {ioe}")
        sys.exit(1)

    # Write final session summary
    write_session_info_final(session_dir, url, len(elements), total_files)
    
    SESSION_STATE['status'] = 'completed'
    SESSION_STATE['end_time'] = datetime.now(IST).isoformat()
    save_session_state(session_dir, SESSION_STATE)
    
    print(f"\n🎉 Session completed!")
    print(f"📂 All files saved in: {session_dir}")
    print(f"💾 Session state backed up for recovery")

if __name__ == "__main__":
    main()

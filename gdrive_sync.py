#!/usr/bin/env python3
import os
import sys
import argparse
import hashlib
import mimetypes
import logging
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from tqdm import tqdm

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("gdrive_sync")

# Scopes required for Google Drive API
SCOPES = ['https://www.googleapis.com/auth/drive']

def get_gdrive_service(credentials_path='credentials.json', token_path='token.json'):
    """Authenticates the user and returns the Google Drive service object."""
    creds = None
    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception as e:
            logger.warning(f"Failed to load token from {token_path}: {e}")

    # If there are no valid credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                logger.info("Refreshing login token...")
                creds.refresh(Request())
            except Exception as e:
                logger.warning(f"Token refresh failed: {e}. A new login will be required.")
                creds = None
        
        if not creds:
            if not os.path.exists(credentials_path):
                logger.error(
                    f"Credentials file '{credentials_path}' not found!\n"
                    "Please follow the instructions in google_auth_setup.md to download it from Google Cloud Console."
                )
                sys.exit(1)
            
            logger.info("Starting authorization process in browser...")
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
            
        # Save credentials for the next run
        with open(token_path, 'w') as token_file:
            token_file.write(creds.to_json())
            logger.info(f"Authorization token saved to '{token_path}'.")

    try:
        service = build('drive', 'v3', credentials=creds)
        return service
    except Exception as e:
        logger.error(f"Failed to initialize Google Drive service: {e}")
        sys.exit(1)

def get_folder_metadata_by_id(service, folder_id):
    """Attempts to retrieve folder metadata by ID to verify its existence."""
    try:
        file_meta = service.files().get(
            fileId=folder_id,
            fields='id, name, mimeType'
        ).execute()
        if file_meta.get('mimeType') == 'application/vnd.google-apps.folder':
            return file_meta
    except HttpError:
        pass
    return None

def search_folder_by_name(service, folder_name, parent_id=None):
    """Searches for a folder by name (optionally under a specific parent)."""
    q = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent_id:
        q += f" and '{parent_id}' in parents"
    
    try:
        results = service.files().list(
            q=q,
            spaces='drive',
            fields='files(id, name)'
        ).execute()
        files = results.get('files', [])
        if files:
            return files[0]  # Return the first folder found
    except HttpError as e:
        logger.error(f"Error searching for folder '{folder_name}': {e}")
    return None

def create_gdrive_folder(service, folder_name, parent_id=None):
    """Creates a new folder on Google Drive."""
    file_metadata = {
        'name': folder_name,
        'mimeType': 'application/vnd.google-apps.folder'
    }
    if parent_id:
        file_metadata['parents'] = [parent_id]
        
    try:
        folder = service.files().create(
            body=file_metadata,
            fields='id'
        ).execute()
        logger.info(f"Created new folder on Drive: '{folder_name}' (ID: {folder['id']})")
        return folder['id']
    except HttpError as e:
        logger.error(f"Failed to create folder '{folder_name}': {e}")
        sys.exit(1)

def parse_path_specifier(target_specifier):
    """Splits path specifier by separators (>, /, \\) and cleans it."""
    cleaned = target_specifier.replace('>', '/').replace('\\', '/')
    parts = [p.strip() for p in cleaned.split('/') if p.strip()]
    
    # If the first part indicates root (My Drive), skip it
    if parts and parts[0].lower() in ('mydrive', 'my drive', 'muj disk', 'můj disk'):
        parts = parts[1:]
        
    return parts

def get_or_create_destination_folder(service, target_specifier):
    """
    Attempts to interpret target_specifier as folder ID.
    If it doesn't exist, parses it as a folder path (e.g. 'myDrive > Plocha > vyrus > Camera')
    and traverses/creates folders sequentially.
    """
    # 1. Try ID (only if specifier does not contain path separators)
    if '/' not in target_specifier and '>' not in target_specifier and '\\' not in target_specifier:
        folder_meta = get_folder_metadata_by_id(service, target_specifier)
        if folder_meta:
            logger.info(f"Using existing Drive folder by ID: '{folder_meta['name']}' (ID: {folder_meta['id']})")
            return folder_meta['id'], folder_meta['name']
    
    # 2. Parse path into subfolders
    parts = parse_path_specifier(target_specifier)
    if not parts:
        logger.info("No folder specified. Using My Drive root.")
        return 'root', 'My Drive'
    
    current_parent_id = 'root'
    current_parent_name = 'My Drive'
    
    for part in parts:
        logger.info(f"Searching for folder '{part}' under '{current_parent_name}'...")
        found = search_folder_by_name(service, part, parent_id=current_parent_id)
        if found:
            current_parent_id = found['id']
            current_parent_name = found['name']
            logger.info(f"Found existing folder: '{current_parent_name}' (ID: {current_parent_id})")
        else:
            logger.info(f"Folder '{part}' under '{current_parent_name}' not found. Creating...")
            current_parent_id = create_gdrive_folder(service, part, parent_id=current_parent_id)
            current_parent_name = part
            
    return current_parent_id, current_parent_name

def list_files_in_gdrive_folder(service, folder_id):
    """Returns a list of all direct children of the given Drive folder."""
    results = []
    page_token = None
    try:
        while True:
            q = f"'{folder_id}' in parents and trashed = false"
            response = service.files().list(
                q=q,
                spaces='drive',
                fields='nextPageToken, files(id, name, mimeType, md5Checksum, size)',
                pageToken=page_token
            ).execute()
            results.extend(response.get('files', []))
            page_token = response.get('nextPageToken', None)
            if not page_token:
                break
    except HttpError as e:
        logger.error(f"Error loading folder contents from Drive: {e}")
    return results

def build_drive_map(service, folder_id, current_path=""):
    """
    Recursively builds a map of files and folders on Google Drive.
    Key: relative path (e.g. 'sub/file.txt')
    Value: metadata dict
    """
    drive_map = {}
    items = list_files_in_gdrive_folder(service, folder_id)
    for item in items:
        name = item['name']
        # Create relative path with forward slashes for cross-platform consistency
        item_path = os.path.join(current_path, name).replace("\\", "/")
        
        if item['mimeType'] == 'application/vnd.google-apps.folder':
            # Record for folder itself
            drive_map[item_path] = {
                'id': item['id'],
                'mimeType': item['mimeType'],
                'is_folder': True
            }
            # Recurse into subfolder
            sub_map = build_drive_map(service, item['id'], item_path)
            drive_map.update(sub_map)
        else:
            drive_map[item_path] = {
                'id': item['id'],
                'mimeType': item['mimeType'],
                'md5Checksum': item.get('md5Checksum'),
                'size': int(item.get('size', 0)),
                'is_folder': False
            }
    return drive_map

def calculate_local_md5(file_path):
    """Calculates MD5 hash of a local file."""
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        logger.error(f"Error calculating MD5 for {file_path}: {e}")
        return None

def build_local_map(local_dir):
    """
    Builds a map of local files and folders.
    Key: relative path (e.g. 'sub/file.txt')
    Value: metadata dict
    """
    local_map = {}
    if not os.path.exists(local_dir):
        logger.error(f"Local folder '{local_dir}' does not exist!")
        sys.exit(1)
        
    for root, dirs, files in os.walk(local_dir):
        rel_root = os.path.relpath(root, local_dir)
        if rel_root == ".":
            rel_root = ""
            
        for d in dirs:
            dir_path = os.path.join(rel_root, d).replace("\\", "/")
            local_map[dir_path] = {
                'is_folder': True,
                'full_path': os.path.join(root, d)
            }
            
        for f in files:
            file_path = os.path.join(rel_root, f).replace("\\", "/")
            full_path = os.path.join(root, f)
            try:
                size = os.path.getsize(full_path)
                local_map[file_path] = {
                    'is_folder': False,
                    'full_path': full_path,
                    'size': size
                }
            except Exception as e:
                logger.warning(f"Cannot read local file {full_path}: {e}")
                
    return local_map

def upload_file_with_progress(request, file_size, desc):
    """Executes file upload with a tqdm progress bar."""
    response = None
    with tqdm(total=file_size, unit='B', unit_scale=True, desc=desc, leave=False) as pbar:
        while response is None:
            try:
                status, response = request.next_chunk()
                if status:
                    pbar.n = int(status.resumable_progress)
                    pbar.refresh()
            except Exception as e:
                logger.error(f"\nUpload error: {e}")
                raise e
    return response

def sync_folders(service, local_dir, dest_folder_id, recursive=True, dry_run=False):
    """Performs synchronization of local folder to Google Drive."""
    logger.info("Scanning local files...")
    local_map = build_local_map(local_dir)
    
    logger.info("Loading Google Drive files (this may take a while)...")
    drive_map = build_drive_map(service, dest_folder_id)
    
    logger.info(f"Found {len(local_map)} local items and {len(drive_map)} items on Google Drive.")

    # 1. Folder processing (only if syncing recursively)
    if recursive:
        # Filter missing folders and sort alphabetically (to create parents before children)
        missing_folders = [p for p, meta in local_map.items() if meta['is_folder'] and p not in drive_map]
        missing_folders.sort()
        
        for folder_path in missing_folders:
            logger.info(f"Need to create folder: {folder_path}")
            if dry_run:
                logger.info(f"[DRY-RUN] Would create folder: {folder_path}")
                # Simulated ID for dry-run
                drive_map[folder_path] = {'id': f'dry_run_id_{folder_path}', 'is_folder': True}
                continue
                
            # Find parent ID
            parts = folder_path.rsplit('/', 1)
            if len(parts) == 1:
                # Parent is the main destination folder
                parent_id = dest_folder_id
            else:
                parent_path = parts[0]
                parent_id = drive_map.get(parent_path, {}).get('id')
                if not parent_id:
                    logger.error(f"Critical error: Parent folder ID not found for '{folder_path}'")
                    continue
            
            folder_name = parts[-1]
            new_folder_id = create_gdrive_folder(service, folder_name, parent_id)
            drive_map[folder_path] = {'id': new_folder_id, 'is_folder': True}

    # 2. File processing
    files_to_process = {p: meta for p, meta in local_map.items() if not meta['is_folder']}
    
    uploaded_count = 0
    updated_count = 0
    skipped_count = 0
    failed_count = 0

    for rel_path, local_meta in files_to_process.items():
        # If not recursive, skip files in subdirectories
        if not recursive and '/' in rel_path:
            continue
            
        local_path = local_meta['full_path']
        filename = os.path.basename(local_path)
        file_size = local_meta['size']
        
        # Determine MIME type
        mime_type, _ = mimetypes.guess_type(local_path)
        if mime_type is None:
            mime_type = 'application/octet-stream'

        # Find parent folder ID
        parts = rel_path.rsplit('/', 1)
        if len(parts) == 1:
            parent_id = dest_folder_id
        else:
            parent_path = parts[0]
            parent_id = drive_map.get(parent_path, {}).get('id')
            if not parent_id:
                logger.error(f"Skipping file '{rel_path}' because its parent folder is missing on Drive.")
                failed_count += 1
                continue

        if rel_path in drive_map:
            drive_meta = drive_map[rel_path]
            drive_id = drive_meta['id']
            drive_md5 = drive_meta.get('md5Checksum')
            drive_size = drive_meta.get('size', 0)
            
            if drive_meta.get('is_folder'):
                logger.warning(f"Conflict: Local file '{rel_path}' corresponds to a folder on Google Drive! Skipping.")
                failed_count += 1
                continue

            # Compare size and optionally MD5 hash
            if drive_size == file_size:
                # If size matches, calculate MD5 on demand
                local_md5 = calculate_local_md5(local_path)
                if local_md5 and drive_md5 and local_md5.lower() == drive_md5.lower():
                    logger.debug(f"File is identical: {rel_path}")
                    skipped_count += 1
                    continue
                else:
                    logger.info(f"File differs in content (MD5): {rel_path}")
            else:
                logger.info(f"File differs in size (local: {file_size} B, Drive: {drive_size} B): {rel_path}")
                
            # File differs - update it
            logger.info(f"Updating modified file: {rel_path} ({file_size / 1024:.1f} KB)")
            if dry_run:
                logger.info(f"[DRY-RUN] Would update file: {rel_path}")
                updated_count += 1
                continue
                
            try:
                media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
                request = service.files().update(
                    fileId=drive_id,
                    media_body=media
                )
                upload_file_with_progress(request, file_size, f"Updating {filename[:20]}")
                updated_count += 1
            except Exception as e:
                logger.error(f"Failed to update file '{rel_path}': {e}")
                failed_count += 1
        else:
            # File is not on Drive - upload as new
            logger.info(f"Uploading new file: {rel_path} ({file_size / 1024:.1f} KB)")
            if dry_run:
                logger.info(f"[DRY-RUN] Would upload new file: {rel_path}")
                uploaded_count += 1
                continue
                
            try:
                file_metadata = {
                    'name': filename,
                    'parents': [parent_id]
                }
                media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
                request = service.files().create(
                    body=file_metadata,
                    media_body=media,
                    fields='id'
                )
                upload_file_with_progress(request, file_size, f"Uploading {filename[:20]}")
                uploaded_count += 1
            except Exception as e:
                logger.error(f"Failed to upload file '{rel_path}': {e}")
                failed_count += 1

    logger.info("=== Synchronization Complete ===")
    logger.info(f"Uploaded new: {uploaded_count}")
    logger.info(f"Updated: {updated_count}")
    logger.info(f"Skipped (unchanged): {skipped_count}")
    if failed_count > 0:
        logger.error(f"Errors (failed): {failed_count}")

def main():
    parser = argparse.ArgumentParser(
        description="Synchronizes a local folder to Google Drive (incrementally)."
    )
    parser.add_argument(
        '-s', '--source',
        required=True,
        help="Path to the local folder to sync."
    )
    parser.add_argument(
        '-d', '--destination',
        required=True,
        help="Name or ID of the destination folder on Google Drive."
    )
    parser.add_argument(
        '-c', '--credentials',
        default='credentials.json',
        help="Path to the credentials.json downloaded from Google Cloud Console."
    )
    parser.add_argument(
        '-t', '--token',
        default='token.json',
        help="Path to the token.json where authorization tokens will be saved."
    )
    parser.add_argument(
        '--no-recursive',
        action='store_true',
        help="If set, do not sync subfolders (only files directly in the source folder)."
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help="Simulates synchronization without making actual changes on Google Drive."
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help="Show detailed debug prints (including skipped files)."
    )

    args = parser.parse_args()

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    # Initialize Google Drive
    service = get_gdrive_service(args.credentials, args.token)

    # Prepare destination folder
    dest_id, dest_name = get_or_create_destination_folder(service, args.destination)

    # Run synchronization
    sync_folders(
        service=service,
        local_dir=args.source,
        dest_folder_id=dest_id,
        recursive=not args.no_recursive,
        dry_run=args.dry_run
    )

if __name__ == '__main__':
    main()

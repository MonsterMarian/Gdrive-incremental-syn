# gdrive-incremental-sync
## Upload only missing or modified files to Google Drive

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/downloads/)

A command-line script to incrementally sync a local folder to Google Drive.

I wrote it because uploading 69 GB of camera footage crashed halfway through, and I had no idea which files made it and which didn't. I was too lazy to manually check 2,600 files, so I built this script to do it for me.

To keep scanning fast, it compares file sizes first. It only calculates MD5 hashes if the sizes match, making directory scans take milliseconds instead of minutes.

---

```mermaid
graph TD
    A[Start Sync] --> B[Scan Local Folder]
    B --> C[Fetch Google Drive Folder Tree]
    C --> D[Compare Local & Drive Structures]
    D --> E{File Exists on Drive?}
    E -- No --> F[Upload New File]
    E -- Yes --> G{File Sizes Match?}
    G -- No --> H[Update Existing File]
    G -- Yes --> I[Calculate Local MD5 Hash]
    I --> J{MD5 Hashes Match?}
    J -- No --> H
    J -- Yes --> K[Skip File (Identical)]
    F --> L[Next File]
    H --> L
    K --> L
    L --> M[Sync Complete]
```

---

## Installation

```bash
# Clone the repository
git clone https://github.com/your-username/gdrive-incremental-sync.git
cd gdrive-incremental-sync

# Set up a virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> [!NOTE]
> Setting up Google API client credentials requires obtaining a `credentials.json` file. Follow the step-by-step instructions in [google_auth_setup.md](google_auth_setup.md) to set it up.

---

## Usage

Basic syntax:
```powershell
.venv\Scripts\python gdrive_sync.py -s "<local_source_folder>" -d "<gdrive_destination_folder>"
```

### Examples

**Nested folder sync**:
```powershell
.venv\Scripts\python gdrive_sync.py -s "C:\Users\YourName\Desktop\FolderToSync" -d "myDrive > Backup > DestinationFolder"
```

**Simulation (Dry-run)**:
```powershell
.venv\Scripts\python gdrive_sync.py -s "C:\Users\YourName\Desktop\FolderToSync" -d "myDrive > Backup > DestinationFolder" --dry-run
```

### Options

* `-s`, `--source`: Path to the local folder to sync. (Required)
* `-d`, `--destination`: Name, path, or ID of the destination folder on Google Drive. (Required)
* `-c`, `--credentials`: Cesta k credentials.json file (default: `credentials.json`).
* `-t`, `--token`: Cesta k token.json file (default: `token.json`).
* `--dry-run`: Runs a simulation without making any changes on Google Drive.
* `--no-recursive`: Syncs only the root folder, ignoring subdirectories.
* `-v`, `--verbose`: Enables detailed debug prints.

---

## ⭐ The 10K Stars Challenge

This repository is part of my **daily coding challenge** where I build practical, real-world solutions every day until I reach **10,000 stars on GitHub**!

If this script saved you time, solved a pain point, or inspired you, **please drop a star (⭐) on this repository!** Your support keeps me coding every single day. Thank you!

---

## License

MIT – viz [LICENSE](LICENSE) (TBD)

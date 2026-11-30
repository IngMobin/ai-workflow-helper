# ai-workflow-helper

Automated local document helper that compresses oversized PDFs under strict upload size limits (e.g., 19 MB), extracts key metadata, and batch-organizes administrative files using lightweight Python workflows.

## Features
- **Size-Threshold Compression:** Automatically downsamples heavy embedded images in scanned PDFs until the file fits under a target MB ceiling.
- **Metadata Extraction:** Reads page count, title, author, and before/after file sizes.
- **Batch Processing:** Processes entire folders in one command without uploading sensitive documents to external cloud tools.

## Installation
```bash
git clone [https://github.com/YOUR-USERNAME/ai-workflow-helper.git](https://github.com/YOUR-USERNAME/ai-workflow-helper.git)
cd ai-workflow-helper
pip install -r requirements.txt

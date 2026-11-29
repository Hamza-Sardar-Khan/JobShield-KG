"""Fetch and verify the pinned CPU model once; the application then works offline."""
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path
from jobshield.llm import model_path, DOWNLOAD, SHA256, digest

def main():
    dest = model_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and digest(dest)==SHA256:
        print("Verified:",dest); return
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix=".part") as temp:
        name = Path(temp.name)
    try:
        with urllib.request.urlopen(DOWNLOAD,timeout=120) as src, name.open("wb") as out:
            shutil.copyfileobj(src,out,1024*1024)
        if digest(name)!=SHA256:
            raise ValueError("Downloaded model failed the SHA-256 check.")
        os.replace(name,dest)
        print("Verified:",dest)
    finally:
        name.unlink(missing_ok=True)

if __name__=="__main__":
    main()

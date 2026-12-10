"""Download the PbPb data and simulation samples from Google Drive."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

import gdown


FOLDER_URL = "https://drive.google.com/drive/folders/1K9I33wll4jbsyhfssnait1_3vphh-Wx1"
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SAMPLE_SHA256 = {
    "PbPb2025_upsilon_all_small.root": "0a97b0ba0b750ac74893c4ffd097c43b72bd08db25a025997772522a508f5b8c",
    "PbPb2025_upsilon1s_veloopen_MC_small.root": "4a861b7e690fef671e20fdfd83b37a0439da80fc94b3b4e40b0b3fd65e8a5d4b",
}


def valid_sample(path):
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open("rb") as sample:
        while chunk := sample.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest() == SAMPLE_SHA256[path.name]


def download_data():
    DATA_DIR.mkdir(exist_ok=True)
    missing = [name for name in SAMPLE_SHA256 if not valid_sample(DATA_DIR / name)]
    if not missing:
        print("Both samples are verified and ready in data/.")
        return

    files = gdown.download_folder(url=FOLDER_URL, skip_download=True, use_cookies=False)
    if files is None:
        raise RuntimeError("Check that the Google Drive folder can be opened without signing in.")
    file_ids = {item.path: item.id for item in files}
    for name in missing:
        if name not in file_ids:
            raise RuntimeError(f"The Google Drive folder is missing {name}.")

    with TemporaryDirectory(prefix=".download-", dir=DATA_DIR) as staging:
        for name in missing:
            temporary = Path(staging) / name
            print(f"Downloading {name}", flush=True)
            result = gdown.download(id=file_ids[name], output=str(temporary), use_cookies=False)
            if not result or not valid_sample(temporary):
                raise RuntimeError(f"The download is incomplete or the SHA-256 checksum is incorrect for {name}.")
            temporary.replace(DATA_DIR / name)
            print(f"Verified and saved data/{name}")


if __name__ == "__main__":
    try:
        download_data()
    except (OSError, RuntimeError) as error:
        raise SystemExit(f"Download stopped. {error}") from None

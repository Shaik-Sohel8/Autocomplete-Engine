import ssl
import urllib.request

PRIMARY_URL = "https://norvig.com/ngrams/count_1w.txt"
BACKUP_URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/en/en_50k.txt"
OUTPUT_FILE = "words.txt"


def download_dataset():
    ssl_context = ssl._create_unverified_context()

    sources = [
        ("Google Trillion Word Corpus (333,333 words)", PRIMARY_URL),
        ("GitHub FrequencyWords Backup (50,000 words)", BACKUP_URL),
    ]

    for name, url in sources:
        try:
            print(f"Downloading {name}...")
            with urllib.request.urlopen(url, context=ssl_context) as response:
                data = response.read()
            with open(OUTPUT_FILE, "wb") as f:
                f.write(data)
            print(f"Success! Saved to {OUTPUT_FILE}")
            return
        except Exception as e:
            print(f"Failed ({e}). Trying next source...")

    print("Auto-download failed. Run this in terminal instead:")
    print("curl -L -o words.txt https://norvig.com/ngrams/count_1w.txt")


if __name__ == "__main__":
    download_dataset()
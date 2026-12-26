from pathlib import Path
import secrets
import argparse

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--postgres",action="store_true")
    args=parser.parse_args()
    file=Path(".env")
    if file.exists():
        print(".env exists; leaving all values unchanged.")
        return
    text=Path(".env.example").read_text()
    text=text.replace("REPLACE_WITH_RANDOM_SECRET",secrets.token_hex(32))
    if args.postgres:
        text=text.replace("DATABASE_URL=sqlite+aiosqlite:///./twiggy.db",
            "DATABASE_URL=postgresql+asyncpg://twiggy_user:twiggy_dev_password@localhost:5434/twiggy_db")
    file.write_text(text,encoding="utf-8")
    print("Created .env with a random signing key. Add GOOGLE_API_KEY if you want Gemini.")

if __name__=="__main__": main()

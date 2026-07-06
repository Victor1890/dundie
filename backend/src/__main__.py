"""Entry point for `python -m src`."""

import uvicorn

from config import AppConfig


def main() -> None:
    config = AppConfig()
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port,
        reload=False,
    )


if __name__ == "__main__":
    main()

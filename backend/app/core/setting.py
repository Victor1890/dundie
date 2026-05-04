import os

from dotenv import load_dotenv


class _Settings:
    def __init__(self, env_file: str = ".env"):
        load_dotenv(env_file, override=True, interpolate=True)

        databse_setting = {
            "DB_USER": os.environ.get("DB_USER", "postgres"),
            "DB_PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "DB_HOST": os.environ.get("DB_HOST", "localhost"),
            "DB_PORT": os.environ.get("DB_PORT", "5432"),
            "DB_NAME": os.environ.get("DB_NAME", "dundie_db"),
        }

        self._defaults = {
            "APP_ENV": os.getenv("APP_ENV"),
            "APP_NAME": os.getenv("APP_NAME"),
            **databse_setting,
        }

        if "DB_URL" not in os.environ:
            os.environ["DB_URL"] = (
                f"postgresql+psycopg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            )

    def __getattr__(self, name: str):
        value = os.environ.get(name, self._defaults.get(name))
        if value is None:
            raise AttributeError(f"Setting {name} not found")
        return self.__cast(value)

    def __repr__(self):
        return f"<Settings {os.environ}>"

    def __cast(self, value):
        if not isinstance(value, str):
            return value

        val = value.strip().lower()
        if val in ["true", "false"]:
            return val == "true"
        if val.isdigit():
            return int(val)
        try:
            return float(val)
        except ValueError:
            return val


settings = _Settings()

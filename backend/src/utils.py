import platform
import sys


def is_apple_silicon() -> bool:
    """
    Returns True if the current platform is Apple Silicon (M1/M2).
    """

    return sys.platform == "darwin" and platform.machine() == "arm64"

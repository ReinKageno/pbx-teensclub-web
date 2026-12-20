import asyncio
import secrets


class System(str):
    NAME = "system"
    SPACE = "community"


sys_rand = secrets.SystemRandom()


async def apply_auth_jitter(failed_attempts: int = 0) -> None:
    """
    Adds exponential backoff + cryptographic random jitter on failed logins.
    """
    # Exponential base: 0.5s, 1s, 2s, 4s... capped at 15s
    base_delay = min(15.0, 0.5 * (2 ** max(0, failed_attempts - 1)))

    # Random jitter between 0.2s and 1.5s
    jitter = sys_rand.uniform(0.2, 1.5)

    await asyncio.sleep(base_delay + jitter)
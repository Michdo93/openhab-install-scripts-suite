"""Connection settings from the environment or a .env file."""

from __future__ import annotations

import contextlib
import io
import os
from dataclasses import dataclass
from pathlib import Path

import requests
from dotenv import find_dotenv, load_dotenv
from openhab import OpenHABClient


class SetupError(Exception):
    """A problem that the user has to solve before the setup can continue."""


@dataclass
class Config:
    url: str
    token: str | None = None
    username: str | None = None
    password: str | None = None
    verify: bool | str = True
    conf_dir: Path | None = None
    binding_dirs: tuple[Path, ...] = ()

    @classmethod
    def from_env(cls) -> Config:
        load_dotenv(find_dotenv(usecwd=True))

        def env(name: str) -> str | None:
            return os.getenv(name, "").strip() or None

        url = env("OPENHAB_URL")
        if not url:
            raise SetupError("OPENHAB_URL is missing. Copy .env.example to .env and edit it.")
        if not url.startswith(("http://", "https://")):
            raise SetupError(f"OPENHAB_URL must start with http:// or https://, not '{url}'.")
        token, username, password = (env("OPENHAB_TOKEN"), env("OPENHAB_USERNAME"),
                                     env("OPENHAB_PASSWORD"))
        if not token and not (username and password):
            raise SetupError("Set OPENHAB_TOKEN, or OPENHAB_USERNAME and OPENHAB_PASSWORD.")
        verify: bool | str = env("OPENHAB_VERIFY") or True
        if isinstance(verify, str) and verify.lower() in ("true", "false"):
            verify = verify.lower() == "true"
        conf = env("OPENHAB_CONF")
        if conf and not (Path(conf) / "things").is_dir():
            raise SetupError(f"OPENHAB_CONF={conf} is not an openHAB configuration folder.")
        extra = env("OH_SUITE_BINDINGS")
        return cls(url.rstrip("/"), token, username, password, verify,
                   Path(conf) if conf else None,
                   tuple(Path(p) for p in extra.split(os.pathsep)) if extra else ())

    def client(self) -> OpenHABClient:
        """Returns a client that is known to work, or explains what is wrong."""
        auth = ({"token": self.token} if self.token
                else {"username": self.username, "password": self.password})
        with contextlib.redirect_stdout(io.StringIO()):  # the errors are explained below
            client = OpenHABClient(self.url, verify=self.verify, timeout=30, **auth)
        try:
            client.get("/addons/types")  # only administrators may read this
        except requests.exceptions.SSLError as exc:
            raise SetupError(f"The certificate of {self.url} is not trusted. Set "
                             "OPENHAB_VERIFY to the file of your own CA.") from exc
        except requests.ConnectionError as exc:
            raise SetupError(f"openHAB does not answer at {self.url}.") from exc
        except requests.HTTPError as exc:
            status = exc.response.status_code
            if status not in (401, 403):
                raise
            hint = ("Is the token valid, and does it belong to an administrator?"
                    if self.token else "Is Basic Authentication enabled in openHAB "
                    "(Settings > API Security), and is the user an administrator?")
            raise SetupError(f"openHAB refused the login (HTTP {status}). {hint}") from exc
        return client

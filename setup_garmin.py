#!/usr/bin/env python3
"""Inicia sesion en Garmin Connect una vez y guarda el token. La contraseña no se guarda. Ejecutalo tu, en un terminal."""
import getpass
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "server"))
from garminconnect import Garmin  # noqa: E402

import config  # noqa: E402

os.makedirs(config.TOKENS, mode=0o700, exist_ok=True)
g = Garmin(input("Email de Garmin: "), getpass.getpass("Contraseña: "), prompt_mfa=lambda: input("Código de verificación: "))
g.login()
g.client.dump(config.TOKENS)
os.chmod(config.TOKENS, 0o700)
print("Token guardado en", config.TOKENS)

# Dejarlo siempre encendido

## Linux (systemd de usuario)
`~/.config/systemd/user/reino10k.service`:
```
[Unit]
Description=Reino 10K
[Service]
WorkingDirectory=%h/reino-10k
ExecStart=%h/reino-10k/.venv/bin/python server/server.py
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
Restart=on-failure
[Install]
WantedBy=default.target
```
`systemctl --user enable --now reino10k && loginctl enable-linger $USER`. El `PATH` tiene que incluir el CLI del agente.

En macOS, un `launchd` equivalente; en cualquier caso el ordenador tiene que estar encendido.

## Desde el móvil
La opción sencilla es Tailscale: `tailscale serve 5010` da una URL HTTPS privada sin abrir nada a internet. Ponla en `server.public_url`
(si no, los envíos desde el móvil se rechazan por origen) y añade la web a la pantalla de inicio.
Alternativa: proxy inverso con HTTPS y `server.password`.

## Telegram (opcional)
Variables `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en el servicio: el coach manda copia de lo importante.

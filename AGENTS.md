# Setaspeed

App de entreno con coach de IA: mapa de niveles 16-bit (PWA), plan en SQLite, Garmin Connect dentro y fuera.

Nivel: N0 (personal, un atleta por instalación, sin cuentas). No exponer a internet sin `server.password` y HTTPS.

## Instalar (el agente lo hace con su usuario)
Requisitos: Python 3.11+, un CLI de agente con sesión iniciada (`claude` o `codex`), cuenta de Garmin Connect. Node opcional (widget y reloj).

1. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
2. `./test.sh` (todo OK antes de seguir).
3. `cp athlete.example.toml athlete.toml` y rellénalo PREGUNTANDO a la persona: nombre, 10K de hoy, objetivo, fechas, pulso máximo, umbral y banda suave, CLI a usar.
4. Escribe `data/notes/profile.md` preguntando: días que puede entrenar, gym, lesiones, horarios, viajes previstos, manías.
5. Garmin: `.venv/bin/python setup_garmin.py`. **Lo ejecuta la persona en su terminal**: nunca le pidas la contraseña en el chat.
6. `.venv/bin/python server/sync.py --days 120` (historia para el coach; tarda unos minutos).
7. `.venv/bin/python server/server.py` y abrir http://localhost:5010. En el mapa, "Invocar al búho" escribe las primeras semanas; nada llega al reloj hasta aceptarlas.
8. Dejarlo fijo: ver `docs/always-on.md`.
9. Skill del coach para el agente: `ln -s "$PWD/skills/running-coach" ~/.claude/skills/running-coach` (o la carpeta de skills de tu agente).

## Mapa del código
| Quiero cambiar | Mirar |
|---|---|
| Cómo piensa y habla el coach | `server/coach.py` (reglas del chat), `skills/running-coach/references/` |
| Ficha que ve el coach | `server/athlete.py` |
| Fase, veredicto semanal y auditor del plan | `server/estado.py` |
| Zonas de pulso y ritmo | `server/zonas.py` |
| Memoria del coach (`data/notes/memoria/`) | `server/memo.py` |
| Forma, sensores, cuestas, comida | `server/pmc.py`, `sensors.py`, `hills.py`, `comida.py` |
| Voz del búho | `skills/running-coach/references/owl_voice.md` |
| Formato de sesión y ritmos válidos | `server/workout.py` |
| Reglas del plan | `server/planner.py` |
| Iniciativa, excesos, fiestas, semanas nuevas | `server/lead.py`, `overload.py`, `party.py`, `generator.py` |
| Lo automático (sin cron) | `server/scheduler.py` |
| Garmin | `server/sync.py`, `garmin_ops.py` |
| App | `app/` (módulos ES, sin build) |
| Widget de iPhone y cara del reloj | `docs/extras.md` |

## Reglas
- `athlete.toml`, `data/` y tokens de Garmin nunca van a git.
- Nada personal en el código: sale de `athlete.toml` o `data/notes/`. En los prompts el nombre es `ATLETA`.
- Arte y personajes originales siempre; nada de marcas ni personajes ajenos.
- Las medallas premian clavar el objetivo, nunca correr de más.
- Probar el coach con situaciones raras sobre una copia: `REINO_DATA=/tmp/copia`.

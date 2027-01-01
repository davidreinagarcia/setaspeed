# Escribir el plan

El plan vive en `data/training.db`, tabla `plan_sessions`. Cada sesión nace de UNA línea; de ella salen título, minutos, km, explicación y pasos del reloj.

```
suave 9 +6r | nota
tirada 14 fin4@4:40-4:50
umbral 5x1km@4:20-4:25 r90 fc178
ritmo10k 3x2km@4:10-4:16 r90 + 4x400m@3:55-4:02 r60 b180
cuestas 8x90s r150
test 5          carrera 10          simulada 5
torso 45: Press banca 3x8, Remo 3x10, Plancha 3x40 s     (también pierna y core)
descanso
```
Los ritmos del ejemplo son de un corredor de 45 min en 10K: usa los del atleta. El código rechaza ritmos absurdos para su nivel.

Cambios como operaciones: `"47 = suave 7 | nota"`, `"47 > 2027-03-02"`, `"47 x motivo"`, `"+ 2027-03-04 umbral 5x1km@4:20-4:25 r90"`.

## Desde un agente en terminal
No escribas la tabla a mano. Valida y aplica con el mismo código que usa la app (desde la raíz del repo):

```python
import sys; sys.path.insert(0, "server")
import planner, store
store.init()
with store.conn() as c:
    rows, touched, errs = planner.simulate(c, [planner.read_op("+ 2027-03-04 suave 8 | vuelta tranquila")])
    assert not errs, errs          # reglas de entreno y de formato
    sync = planner.apply(c, rows, touched)
planner.garmin_sync(sync)          # retira o reenvia lo que ya estaba en el reloj
```
Para mandar al reloj los próximos 14 días: botón de la app, o `POST /api/entreno/garmin/send`.

# Widget de iPhone y cara Garmin (opcionales)

Los dos leen `/widget/plan.json`, la única ruta sin clave (título, nivel y personaje de cada día; del último entreno, km, tiempo, ritmo y medallas).
Necesitan que esa ruta sea accesible por HTTPS desde el móvil y `node` instalado en el servidor.

- Widget: `widget/widget.js` (para el generador de widgets de la app de Claude). Cambia `reino.example.com` por tu dominio.
- La noche desde el reloj (opcional): pon una clave larga en `server.watch_key` y compila con `CLAVE=la_misma ./build.sh`. La cara manda la nota
  de sueño al despertar a `/widget/noche`.
- Pantalla de entreno (campo de datos, `campo/`) y una cara de agujas sin red (`rosa/`), con el mismo `build.sh`.
- Reloj: `extras/watch/` (Monkey C, Forerunner 970). Cambia el dominio en `source/ReinoApp.mc` y `noche/source/Noche.mc`, instala el SDK de
  Connect IQ, descarga el perfil de tu reloj y compila con `CIQ_SDK=ruta_del_sdk ./build.sh` (necesita `java` y `node`). **No está probada en un reloj real.**

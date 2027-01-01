# Widget de iPhone y cara Garmin (opcionales)

Los dos leen `/widget/plan.json`, la única ruta sin clave (título, nivel y personaje de cada día; del último entreno, km, tiempo, ritmo y medallas).
Necesitan que esa ruta sea accesible por HTTPS desde el móvil y `node` instalado en el servidor.

- Widget: `widget/widget.js` (para el generador de widgets de la app de Claude). Cambia `reino.example.com` por tu dominio.
- Reloj: `extras/watch/` (Monkey C, Forerunner 970). Cambia el dominio en `source/ReinoApp.mc` y `noche/source/Noche.mc`, instala el SDK de
  Connect IQ, descarga el perfil de tu reloj y compila con `build.sh`. **No está probada en un reloj real.**

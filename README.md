<h1 align="center">Setaspeed</h1>
<p align="center"><b>Tu plan para el 10K convertido en un juego de 16 bits, con un búho entrenador de IA que lo adapta a tu vida.</b></p>
<p align="center"><a href="https://davidreinagarcia.github.io/setaspeed/">Web</a> · <a href="#instalación">Instalación</a> · <a href="AGENTS.md">Guía para tu agente</a></p>

<p align="center">
<img src="docs/img/mapa.jpg" width="24%" alt="Mapa: cada semana es un mundo y cada día un nivel">
<img src="docs/img/nivel.jpg" width="24%" alt="Un día del plan">
<img src="docs/img/coach.jpg" width="24%" alt="Chat con el búho entrenador">
<img src="docs/img/stats.jpg" width="24%" alt="Estadísticas">
</p>

## Qué hace
- **Plan como mapa.** Cada semana es un mundo, cada día un nivel, con jefes, medallas y cómic semanal. Las medallas premian clavar el objetivo, no correr de más.
- **Un coach que conversa.** Le cuentas que has dormido mal o que has quedado para correr y reordena el plan. Protesta, pero manda quien corre.
- **El código calcula, el coach decide.** Fase de la temporada, carga, zonas de pulso que se recalculan solas y un auditor del plan, sin gastar tokens.
- **Memoria.** Lo que le cuentas (horarios, molestias, material, metas) queda en notas que puedes leer. Solo son intocables las fechas que tú fijas.
- **Tus datos, explicados.** Forma y fatiga, cuestas en ritmo llano, sensores del reloj y qué comer según la sesión.
- **Garmin de ida y vuelta.** Lee sueño, HRV y entrenos, manda las sesiones al reloj y analiza lo que haces.
- **Reajustes solos.** Si te pasas, bloqueas días o sales de fiesta, afloja lo de después.
- **Tuyo.** Corre en tu ordenador, con tus datos en un SQLite local. Al modelo solo viaja el texto que el coach necesita para contestar.

## Instalación
Clona el repo, ábrelo con tu agente (Claude Code o Codex) y dile:

> Instala esto siguiendo AGENTS.md

Te preguntará tu objetivo, tus pulsaciones y tus horarios. Lo único que haces a mano es iniciar sesión en Garmin.

Necesitas Python 3.11+, un agente de línea de comandos con sesión iniciada y una cuenta de Garmin Connect. Los pasos manuales están en [AGENTS.md](AGENTS.md).

## Antes de usarlo
- Un corredor por instalación, pensado para preparar un 10K. La app está en castellano.
- El coach gasta de tu plan de IA. Probado con Claude Code; el modo Codex todavía no se ha probado.
- Garmin se usa con [`garminconnect`](https://github.com/cyberjunky/python-garminconnect), una librería no oficial que puede romperse. Sin relación con Garmin.
- No es consejo médico. Con dolor en el pecho, mareos o una lesión, ve al médico.
- Los mapas son de Atlanta y Alicante, que es donde nació.

## Licencia
[MIT](LICENSE). Las tipografías (Jersey 10 y Atkinson Hyperlegible) van bajo SIL OFL. El arte está generado con IA.

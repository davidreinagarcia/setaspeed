// Sincronizar el reloj a demanda. Nadie puede ordenarselo desde fuera, pero Garmin Connect si: el enlace la abre y, al volver, se espera la subida y se traen los datos.
import { S, refresh, notice, fail } from './main.js';
import { api } from './api.js';
import { $ } from './util.js';
const LINK = 'https://connect.garmin.com/modern/home', KEY = 'reino:sync', wait = ms => new Promise(r => setTimeout(r, ms));
let running = false;
const since = () => { try { const t = +localStorage.getItem(KEY); return Date.now() - t < 9e5 ? t : 0; } catch { return 0; } };
const clear = () => { try { localStorage.removeItem(KEY); } catch { /* sin almacenamiento */ } };
export const syncButton = big => `<a class="btn ${big ? '' : 'alt'} wide sync" href="${LINK}" target="_blank" rel="noopener">Sincronizar el reloj</a>`;
addEventListener('click', e => { if (e.target.closest?.('.sync')) { try { localStorage.setItem(KEY, Date.now()); } catch { /* sin almacenamiento */ } notice('Deja Garmin Connect abierto hasta que acabe y vuelve aquí.'); setTimeout(back, 4000); } });
async function back() {
  const t = since(); if (!t || running || document.hidden) return; running = true; notice('Esperando a que el reloj suba los datos…');
  try {
    for (let i = 0; i < 15 && !document.hidden; i++) {
      const r = await api('reino/watch/pull', { method: 'POST', body: { since: t }, timeout: 100000 });
      if (r.done) {
        let night = r.night; if (!night && new Date().getHours() < 12) { notice('Reloj sincronizado. Garmin está calculando tu noche…'); await wait(20000); night = (await api('reino/watch/pull', { method: 'POST', body: { since: t }, timeout: 100000 })).night; }
        clear(); await refresh(); setTimeout(refresh, 30000);
        return notice(night ? 'Reloj sincronizado: noche y entrenos al día.' : 'Reloj sincronizado, pero Garmin aún no da tu noche.');
      }
      await wait(5000);
    }
    if (!document.hidden) { clear(); notice('El reloj no ha subido nada nuevo. Acércalo al iPhone con el Bluetooth puesto y prueba otra vez.'); }
  } catch (e) { clear(); if (e.kind === 'auth') fail(e); else notice(e.message); } finally { running = false; }
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) back(); }); addEventListener('pageshow', back);

#!/bin/bash
# Compila la cara. Necesita los archivos oficiales del FR970 en ~/.Garmin/ConnectIQ/Devices/fr970 (SDK Manager de Garmin, con cuenta)
set -e; cd "$(dirname "$0")"; mkdir -p build
node check.mjs
mkdir -p clave  # CLAVE: la misma que server.watch_key de athlete.toml (CLAVE=... ./build.sh). Nunca a git
(umask 077; printf 'import Toybox.Lang;\n\n// Generado por build.sh: no subir a git\n(:background)\nmodule Clave {\n    const RELOJ = "%s";\n}\n' "${CLAVE:-}" > clave/Clave.mc)
node campo/prueba.mjs; node campo/vista.mjs > /dev/null  # reglas de los avisos y pantallas de entreno
[ -f ~/.Garmin/ConnectIQ/Devices/fr970/compiler.json ] || { echo "Faltan los archivos del FR970"; exit 1; }
mc() { java -Xmx2g -Dfile.encoding=UTF-8 -Djava.awt.headless=true -classpath "${CIQ_SDK:?pon la ruta del SDK de Connect IQ}"/bin/monkeybrains.jar com.garmin.monkeybrains.Monkeybrains \
  -d fr970 -f $1 -y ~/.config/connectiq/developer_key.der -o build/$2.prg -r -w -l 2; }
mc monkey.jungle Setaspeed; mc noche/monkey.jungle SetaspeedNoche; mc rosa/monkey.jungle Rosa; mc campo/monkey.jungle SetaspeedCampo  # modo sueno, dias formales y pantalla de entreno
ls -la build/*.prg

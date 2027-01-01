#!/bin/bash
# Compila la cara. Necesita los archivos oficiales del FR970 en ~/.Garmin/ConnectIQ/Devices/fr970 (SDK Manager de Garmin, con cuenta)
set -e; cd "$(dirname "$0")"; mkdir -p build
~/bin22/node check.mjs
[ -f ~/.Garmin/ConnectIQ/Devices/fr970/compiler.json ] || { echo "Faltan los archivos del FR970"; exit 1; }
mc() { ~/tools/jdk-17.0.21.1+2/bin/java -Xmx2g -Dfile.encoding=UTF-8 -Djava.awt.headless=true -classpath ~/tools/connectiq/sdk/bin/monkeybrains.jar com.garmin.monkeybrains.Monkeybrains \
  -d fr970 -f $1 -y ~/.config/connectiq/developer_key.der -o build/$2.prg -r -w -l 2; }
mc monkey.jungle Setaspeed; mc noche/monkey.jungle SetaspeedNoche  # la segunda es la del modo sueno
ls -la build/*.prg

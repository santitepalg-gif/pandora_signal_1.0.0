# Skull Guardian (Forge 1.20.1)

Cuando un jugador pasa a **modo espectador**, el servidor le manda a **todos los jugadores** la animación del
Guardián Calavera (pantalla completa + sonido, ~7 s). Calavera pixel-art morada de ojos rojos en perspectiva, rayos rojos/violetas, luz roja y glitch final (sin manos).

- Minecraft **1.20.1**, Forge **47.3.0** (cualquier 47.x), Java 17.
- Va en la carpeta `mods` del **servidor** y de los **clientes**. Los jugadores que no lo tengan pueden entrar igual,
  pero no verán ni oirán la animación.
- Funciona con `/gamemode spectator`, F3+N, plugins/mods que cambien el modo, etc.

## Compilar con GitHub (sin instalar nada)
1. Crea un repositorio nuevo en GitHub y sube **todo el contenido** de esta carpeta (incluida `.github/`).
2. Entra en la pestaña **Actions** → se ejecuta solo "Build mod" (también con *Run workflow*).
3. Al terminar (unos minutos), abre la ejecución y descarga el artefacto **skullguardian-jar**: ahí está
   `skullguardian-1.1.0.jar`.
4. Para publicar una release con el jar: crea un tag, p. ej. `git tag v1.0.0 && git push --tags`.

## Configuración
- Servidor: `config/skullguardian-common.toml`
  - `playForEveryone` (true) · `includeTriggeringPlayer` (true) · `cooldownSeconds` (0)
- Cliente: `config/skullguardian-client.toml` → `enabled`, `volume`.

## Animaciones y comandos
- **Guardián Calavera** (la de siempre, mejorada): se reproduce al pasar a espectador.
- **Momento Revil** (nueva): misma animación, música y duración (10,4 s) que el video de referencia, con la calavera nueva.
- **Vista previa**: reproduce las dos animaciones seguidas, con un rótulo "Vista previa 1/2 · …".

| Comando | Qué hace | Permiso |
|---|---|---|
| `/skullguardian play [jugadores]` | Guardián Calavera | OP |
| `/skullguardian momentorevil [jugadores]` | Momento Revil | OP |
| `/skullguardian preview` | Vista previa de las 2 (solo la ves tú) | todos |
| `/skullguardian preview <jugadores>` | Vista previa para otros | OP |
| `/skullguardian stop [jugadores]` | Detiene la animación | OP |

## Cambiar las animaciones
- Guardián Calavera: frames en `textures/anim/` (`f000`…`f139`, 854x480, 20 fps) y sonido `sounds/animation.ogg`.
  Se generan con `tools/render_animation.py` (`pip install pillow numpy scipy`). El dibujo de la calavera
  (mapa de pixeles de la referencia) está en `tools/skullmap.py`; la paleta morada, los ojos rojos, los rayos
  y la luz roja están en `tools/render_animation.py`.
- Momento Revil: frames en `textures/anim2/` (`f000`…`f258`, 854x480, 25 fps) y sonido `sounds/momento.ogg`.
  Se generan con `python3 tools/render_momento.py video.mp4` (necesita ffmpeg). El audio:
  `ffmpeg -i video.mp4 -vn -ac 1 -c:a libvorbis -q:a 4 src/main/resources/assets/skullguardian/sounds/momento.ogg`
- Si cambias FPS, número de frames o resolución, actualiza el enum `Anim` y `FRAME_W/FRAME_H` de
  `client/ClientAnimation.java`.

## Compilar en tu PC (opcional)
Con Gradle 8.1.1+ y JDK 17: `gradle build` → `build/libs/skullguardian-1.1.0.jar`.

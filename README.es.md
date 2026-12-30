<div align="center">

<img src="assets/icon.png" width="112" height="112" alt="Antigravity Fix" />

# Antigravity Fix

### Utilidad cmd local para gestionar los bloques de texto de instrucciones incrustados en `language_server.exe`

[![Version](https://img.shields.io/badge/version-2.0.0-e6b86a?style=flat-square)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#requisitos)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#compatibilidad)
[![Antigravity](https://img.shields.io/badge/Antigravity-44.9.1-22c55e?style=flat-square)](#compilación-actual)
[![License](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE)
[![ClosedAI](https://img.shields.io/badge/by_ClosedAI-@closedai__news-d48f3a?style=flat-square&logo=telegram&logoColor=white)](https://t.me/closedai_news)

**Idioma:** [English](README.md) | [Русский](README.ru.md) | Español | [中文](README.zh.md)

<a href="#qué-es">Qué es</a> •
<a href="#inicio-rápido">Inicio rápido</a> •
<a href="#elementos-del-menú">Menú</a> •
<a href="#comandos-cli">Comandos</a> •
<a href="#cómo-funciona">Cómo funciona</a> •
<a href="#qué-se-recorta">Qué se recorta</a> •
<a href="#reversión-y-comprobaciones">Reversión</a> •
<a href="#auto-fix-tras-actualizaciones">Auto-fix</a> •
<a href="#preguntas-frecuentes">FAQ</a>

</div>

---

## Qué es

**Antigravity Fix** trabaja con el archivo `language_server.exe` que viene con Google Antigravity. El binario incluye grandes bloques de texto: prompts de monitores de seguridad, auditores, jueces en segundo plano, reglas de auto-ejecución de comandos y mensajes de denegación. La utilidad localiza esos bloques mediante anclas ASCII, sustituye los rangos de bytes seleccionados por espacios (`0x20`) y deja el archivo del mismo tamaño.

Ventajas del enfoque:

- **El tamaño y todos los desplazamientos quedan igual.** Solo cambian bytes dentro de los bloques de texto; los encabezados PE, las tablas de importación y el código no se tocan.
- **Copia de seguridad antes de escribir.** El original se guarda junto al exe en `language_server.exe.fix-backups\<sha256>.bin`.
- **Comprobación tras la escritura.** La herramienta ejecuta `language_server.exe --stamp`. Si el runtime de Go no puede leer los descriptores protobuf, el parche se revierte automáticamente.
- **Reversión con un comando.** `fix.cmd restore` devuelve el archivo original desde la copia.
- **Sobrevive a las actualizaciones.** El índice guarda anclas en lugar de desplazamientos fijos. La tarea `AntigravityFixWatch` comprueba SHA256 cada minuto y vuelve a aplicar el fix cuando Antigravity se actualiza.

<br/>

<div align="center">
  <img src="assets/cover_en.png" width="920" alt="Antigravity Fix: vista general" />
</div>

> [!IMPORTANT]
> El proyecto no está afiliado a Google ni distribuye binarios de Antigravity. La utilidad modifica solo tu copia local. Tú eres responsable de cumplir los términos del servicio y las leyes de tu jurisdicción. Consulta [Licencia y descargo de responsabilidad](#licencia-y-descargo-de-responsabilidad).

---

## Requisitos

| Componente | Requisito |
|---|---|
| SO | Windows 10 u 11 (x64). En otros sistemas se pueden usar comandos manuales con `--exe` |
| Python | 3.10 o superior, disponible como `py -3` o `python` en `PATH` |
| Antigravity | versión 44.9.1 (build 1051944599), `language_server.exe` de 256 059 616 bytes |
| Permisos | usuario normal. No hace falta instalador ni administrador |

Sin paquetes de terceros: solo la biblioteca estándar. No hay nada más que descargar.

---

## Inicio rápido

### 1. Obtener los archivos

```bat
git clone https://github.com/spidozov/antigravity-fix.git
cd antigravity-fix
```

O descarga el ZIP (`Code` → `Download ZIP`) y descomprímelo en una carpeta sin espacios, por ejemplo `D:\Tools\antigravity-fix`.

### 2. Ejecutar

Doble clic en **`fix.cmd`** o desde la línea de comandos:

```bat
fix.cmd
```

Se abre el menú interactivo. Para el primer uso pulsa **`1`** (Aplicar fix) y `Enter`.

```text
  --------------------------------------------------------------
   ANTIGRAVITY FIX  v2.0.0  | language_server.exe cleanup
  --------------------------------------------------------------
  Archivo : C:\Users\<tu>\AppData\Local\Programs\antigravity\resources\bin\language_server.exe
  Estado  : PRISTINE/UNKNOWN   sha256 816aca186560...
  Bloques : 55 en el índice, 53 en el perfil safety  |  Auto-fix: off
  --------------------------------------------------------------

    [1]  Aplicar fix (recomendado)
    [2]  Mostrar plan sin cambios (dry-run)
    [3]  Estado y comprobación de bloques
    ...
    [0]  Salir
```

### 3. Reiniciar Antigravity

Si Antigravity estaba abierta durante la aplicación, ciérrala por completo (incluido el icono de la bandeja) y vuelve a abrirla. El proceso antiguo de `language_server.exe` sigue usando la imagen vieja; el siguiente arranque carga el archivo parcheado.

Listo. Opcionalmente activa el punto **`6`** (auto-fix tras actualizaciones) para no volver a ejecutar el menú a mano.

El menú está en ruso por ser el público principal. Cada acción del menú corresponde a un comando CLI documentado abajo, así que los scripts pueden llamarlo directamente.

---

## Elementos del menú

| Punto | Acción | Qué ocurre |
|:---:|---|---|
| **1** | Aplicar fix | Busca todos los bloques del perfil `safety`, crea copia, escribe espacios, ejecuta `--stamp`, actualiza `state.json` y `fix.log` |
| **2** | Plan sin cambios | `apply --dry-run --verbose`: muestra 64 ubicaciones y 55 rangos, no toca nada |
| **3** | Estado y comprobación | `status --verbose`: estado de cada bloque (`intact`, `cut`, `missing`), SHA256, presencia de copias |
| **4** | Comprobar actualización | `scan`: busca bloques por anclas en el exe actual, informa de desplazamientos y bloques ausentes |
| **5** | Restaurar original | `restore`: recupera desde `.fix-backups`, antes guarda una copia del archivo actual |
| **6** | Activar auto-fix | Crea la tarea `AntigravityFixWatch`: arranque de sesión y cada minuto |
| **7** | Desactivar auto-fix | Elimina la tarea `AntigravityFixWatch` |
| **8** | Diagnóstico e informe | `doctor`: Python, exe, índice, `--stamp`, permisos de la carpeta de copias, tarea, última línea del log |
| **9** | Copias y registros | Lista los archivos de la carpeta de copias con tamaño y fecha |
| **10** | Indicar ruta del exe | Guarda una ruta personalizada en `fix.config.json` |
| **0** | Salir | Cierra el menú |

La ruta a `language_server.exe` se detecta automáticamente: `%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe` y varias variantes habituales. Si no se encuentra, el punto 10 permite indicarla a mano.

---

## Comandos CLI

El menú llama a los mismos comandos disponibles en la terminal. Útil para scripts y CI.

| Comando | Para qué sirve |
|---|---|
| `fix.cmd menu` | Menú interactivo (igual que ejecutar sin argumentos) |
| `fix.cmd status` | Estado del exe y los bloques. `--verbose` muestra tabla por bloque, `--json` salida legible por máquina |
| `fix.cmd list` | Lista del índice: id, categoría, longitud, indicador `cut`, título |
| `fix.cmd apply` | Recorta los bloques del perfil `safety` (o selección con `--only`, `--category`, `--exclude`, `--all`) |
| `fix.cmd apply --dry-run` | Muestra el plan y sale sin escribir |
| `fix.cmd scan` | Comprueba anclas en el exe actual. Con `--write` actualiza `index.json` |
| `fix.cmd restore` | Restaura el original desde la última copia pre-patch. `--backup <sha256>` elige una concreta |
| `fix.cmd watch` | Una pasada del planificador: ¿cambió el SHA? Aplicar fix. `--quiet` solo escribe en el log |
| `fix.cmd doctor` | Diagnóstico completo: estado, códigos de salida, ejecución de `--stamp` |
| `fix.cmd install-task` | Instala la tarea auto-fix. `--interval N` fija los minutos (por defecto 1) |
| `fix.cmd uninstall-task` | Elimina la tarea auto-fix |
| `fix.cmd backups` | Lista la carpeta de copias |
| `fix.cmd --version` | Versión de la utilidad |

### Ejemplos

```bat
:: Ver el plan para el exe actual
fix.cmd apply --dry-run

:: Aplicar mostrando cada ubicación
fix.cmd apply --verbose

:: Recortar solo categorías concretas
fix.cmd apply --category policyguardian,proctor

:: Recortar un solo bloque
fix.cmd apply --only pg.irreversible_action_auditor

:: Revertir y comprobar
fix.cmd restore
fix.cmd status -v
fix.cmd doctor
```

### Opciones comunes

| Opción | Descripción |
|---|---|
| `--exe <path>` | Ruta a `language_server.exe` (por defecto: autodetección) |
| `--index <path>` | Ruta a `index.json` (por defecto: junto a `fix.py`) |
| `--backup-dir <dir>` | Carpeta de copias (por defecto: `<exe>.fix-backups`) |
| `--json` | Salida legible por máquina para `status` y `list` |
| `--no-color` | Desactiva colores ANSI |

### Códigos de salida

| Código | Significado |
|:---:|---|
| `0` | Éxito o no hay cambios necesarios |
| `1` | `status` o `doctor` encontraron bloques problemáticos o un error de diagnóstico |
| `2` | No se encontró el exe, el índice o la copia |
| `3` | `apply` rechazó construir el plan porque faltan anclas (o `scan` encontró bloques ausentes) |
| `4` | El rango no parece texto UTF-8 normal, escritura cancelada |
| `5` | SHA256 de la copia o del archivo temporal no coincide |
| `6` | Sin permiso de escritura, archivo bloqueado y reemplazo fallido |
| `7` | El hash tras escribir no coincide con el esperado, se intenta revertir |
| `8` | `--stamp` tras escribir devolvió distinto de 0, archivo restaurado automáticamente desde memoria |

---

## Cómo funciona

<br/>

<div align="center">
  <img src="assets/pipeline_en.png" width="920" alt="Antigravity Fix: pipeline de seis pasos" />
</div>

<br/>

1. **Búsqueda de anclas.** Para cada bloque `index.json` guarda `anchor` (inicio), `anchor_offset` opcional, `anchor_mode` (`unique` o `all` para varias copias) y `end_marker` (fin). `locate_block()` busca el ancla en los bytes del archivo, luego el marcador final, comprueba que el rango sea texto UTF-8 imprimible y calcula `start` y `length` exactos. Sin suposiciones de desplazamiento: tras una actualización los bloques se encuentran donde estén.
2. **Plan y fusión de rangos.** Las ubicaciones se ordenan y se unen en intervalos sin solapamientos. En la build 44.9.1, 64 ubicaciones de 53 bloques producen 55 rangos unidos. `--dry-run` muestra el plan y termina.
3. **Copia de seguridad.** Antes de escribir, el archivo actual completo se guarda en `language_server.exe.fix-backups\<sha256_antes>.bin` y se verifica el hash de la copia. Si ya existe una copia para ese SHA, no se duplica.
4. **Escritura.** Los espacios `0x20` se escriben directamente en los rangos. Si el exe está bloqueado por un proceso en ejecución, entra en juego **rename-replace**: el archivo nuevo se escribe con nombre temporal, el exe viejo se renombra a `.fixold.*.tmp`, el nuevo ocupa su lugar y el viejo se borra en la siguiente pasada cuando el proceso termina.
5. **Comprobación `--stamp`.** Después de escribir se ejecuta `language_server.exe --stamp`. Es el mismo binario Go que lee los descriptores protobuf al arrancar. Código 0 significa descriptores intactos. Cualquier otro código restaura el contenido desde memoria, no actualiza `state.json` y devuelve 8.
6. **Estado y registro.** `state.json` guarda `source_sha256`, `patched_sha256`, `backup`, `applied` (bloques y rangos), `method`, `bytes_blanked` e historial de hasta 50 entradas. `fix.log` recibe una línea `APPLIED blocks=53 ranges=55 bytes=144324 ...`.

Algoritmo completo, formato del índice y el detalle de los límites protobuf: [docs/how-it-works.md](docs/how-it-works.md).

---

## Qué se recorta

El perfil por defecto se llama `safety`. Incluye 53 bloques con 122 285 bytes de texto en total. Otros 2 bloques están marcados `cut=false` y son informativos: solo se recortan con `--all`, `--only` o `--category main_prompt`.

<br/>

<div align="center">
  <img src="assets/categories_en.png" width="920" alt="Antigravity Fix: categorías de bloques" />
</div>

<br/>

| Categoría | Bloques | Bytes de texto | Contenido |
|---|---:|---:|---|
| `policyguardian` | 17 | 60 101 | Runtime Policy Guardian, auditores Destruction e Irreversible-Action (2 copias cada uno), rúbricas de acciones y comunicaciones masivas, juez FS, acceso a archivos sensibles, vet content |
| `proctor` | 11 | 38 980 | Jueces Proctor (tainted session, external egress, protected write, quarantine, sensitivity leak, exploration alignment), reglas compartidas en dos variantes, sufijos JSON del veredicto |
| `autorun` | 1 | 10 891 | Adjudicador de seguridad de comandos que decide si un comando fuera de la sandbox puede ejecutarse sin aprobación |
| `enforcement` | 20 | 7 309 | Reglas y mensajes de denegación: CAPTCHA, anti-bot, core safety principles, policy denial, vet_destruction y vet_irreversible |
| `pacing` | 1 | 2 945 | Supervisor de ritmo en ejecución |
| `agent_monitoring` | 3 | 2 059 | Safety rater de trayectorias de Jetski y mensaje de bloqueo del monitor |
| **Total** | **53** | **122 285** | **64 ubicaciones → 55 rangos → 144 324 bytes reemplazados** |

El índice también conserva 2 bloques informativos (`en.host_facts_boundary`, `en.identity_prompt`) y la lista `retired_in_44_9_1` con 31 identificadores: bloques de builds anteriores que desaparecieron del binario 44.9.1 (25 políticas de producto Remy/Mango, 4 configuraciones de monitorización, el antiguo prompt de sistema de Policy Guardian y el párrafo viejo del FS-adjudicator).

---

## Reversión y comprobaciones

<br/>

<div align="center">
  <img src="assets/safety_en.png" width="920" alt="Antigravity Fix: copia, dry-run, --stamp, restore" />
</div>

<br/>

- **`--dry-run`** imprime cada ubicación (`id`, desplazamiento, longitud) y nunca abre el archivo para escritura.
- **La copia** se crea antes de la primera escritura y se verifica por SHA256. Las copias referenciadas por `state.json` o el historial nunca se borran; solo se eliminan copias antiguas `.pre-restore.bin`.
- **Reversión automática.** Si `--stamp` devuelve distinto de 0 tras escribir, o el hash del archivo no coincide, el original se restaura desde memoria y el comando sale con código 7 u 8.
- **`restore`** funciona incluso con Antigravity abierto: si el archivo está ocupado se usa rename-replace. Antes de reemplazar guarda el estado actual como `<sha>.pre-restore.bin`.
- **`doctor`** comprueba Python, presencia del exe, coincidencia del índice con la build, estado de los bloques, `--stamp`, escritura en la carpeta de copias, la tarea programada y la última línea del log.

---

## Auto-fix tras actualizaciones

El punto **6** del menú o `fix.cmd install-task` crea la tarea del programador **`AntigravityFixWatch`**:

- se ejecuta al iniciar sesión con 20 segundos de retraso y se repite cada **N minutos** (por defecto 1);
- se ejecuta oculta mediante `pythonw.exe`, sin ventana de consola;
- acción: `fix.py watch --exe <ruta> --quiet`;
- si el SHA256 coincide con el parcheado, termina de inmediato;
- si el archivo cambió (actualización de Antigravity u otro parcheador), se ejecuta `apply` con el perfil `safety`;
- si Antigravity está abierta y el archivo bloqueado, se usa rename-replace: el proceso vivo conserva la imagen antigua y el siguiente arranque carga la nueva;
- si faltan anclas (Google cambió los textos), no se escribe nada, `fix.log` registra `apply refused: ...` y la tarea reintenta en un minuto;
- tras un `restore` manual, el watcher no toca esa build hasta que llegue una nueva o ejecutes `apply` a mano.

Control:

```bat
fix.cmd install-task
fix.cmd install-task --interval 5
fix.cmd uninstall-task
```

Log: `language_server.exe.fix-backups\fix.log`.

Estado: `language_server.exe.fix-backups\state.json`.

---

## Actualizar el índice para una nueva versión de Antigravity

Cuando Google publica una nueva build hay tres escenarios.

**1. Los textos son iguales, solo se movieron.** El `apply` normal ya encuentra los bloques por anclas. Para refrescar desplazamientos y SHA en `index.json`:

```bat
fix.cmd scan --write
```

**2. Desaparecieron o se añadieron bloques.** Edita `SPECS` en `tools/make_index.py`: cada bloque tiene `id`, `category`, `title`, `cut`, `anchor`, `anchor_offset`, `anchor_mode`, `end_marker`, `length` (pista), `source`, `note`. Luego reconstruye el índice contra un exe **sin parchear** (recién actualizado o una copia pre-patch):

```bat
python tools\make_index.py language_server.exe
```

**3. Cambiaron los límites junto a descriptores protobuf.** Los textos están en `.rdata` pegados a descriptores protobuf crudos que empiezan con el byte `0x0a` (tag del campo `name` de `FileDescriptorProto`). Si un `end_marker` se come ese byte, el runtime de Go falla al arrancar con `panic: slice bounds out of range` en `filedesc.(*File).unmarshalSeed` y Antigravity muestra `Startup failed: Language server exited unexpectedly`. La versión 2.0.0 ejecuta `--stamp` después de cada `apply`, así que el error se revierte al instante y no queda en disco. Al editar el índice a mano, comprueba con:

```bat
fix.cmd doctor
```

Guía paso a paso: [docs/updating.md](docs/updating.md).

---

## Ajustes y entorno

| Qué | Dónde | Nota |
|---|---|---|
| Ruta al exe | `--exe`, `AG_FIX_EXE`, `ANTIGRAVITY_LS_EXE`, `fix.config.json`, autodetección | Prioridad en ese orden |
| `fix.config.json` | junto a `fix.py` | Lo crea el punto 10 del menú, no está en git |
| Carpeta de copias | `--backup-dir` | Por defecto `<exe>.fix-backups` junto al binario |
| Índice | `--index` | Por defecto `index.json` junto a `fix.py` |
| Colores | `NO_COLOR=1`, `--no-color` | Se desactivan solos si la salida se redirige |
| Auto-fix | `fix.cmd install-task`, `uninstall-task` | Tarea del Programador de tareas de Windows |

---

## Compilación actual

| Parámetro | Valor |
|---|---|
| Versión de Antigravity | 44.9.1, changelist 1051944599 |
| Fecha de compilación | 2026-12-24 04:44:10 +0300 MSK |
| `language_server.exe` (original) | 256 059 616 bytes |
| SHA256 original | `816aca186560fe70c63ede66c4625794b1168f1ceef58578b6e3fa6124174b0a` |
| SHA256 tras el fix | `46385ad74cfe1f3aa2032e0820684ff80e501e4994e9f5242c8490025ceea18f` |
| Índice | 55 bloques (53 `cut=true`, 2 info), 122 285 bytes de texto |
| Plan | 64 ubicaciones → 55 rangos, 144 324 bytes reemplazados |
| Comprobación | `language_server.exe --stamp` sale con código 0 |

Comprueba tu archivo:

```bat
fix.cmd status
fix.cmd doctor
```

---

## Compatibilidad

- **Windows 10 / 11 x64:** soporte completo, incluida la tarea programada y `--stamp`.
- **Otros SO:** el núcleo (`fix.py`) es Python multiplataforma y acepta `--exe` y `--backup-dir`, pero `install-task` y `--stamp` automático son solo para Windows. Las rutas de Linux y macOS están en la lista de candidatas; harán falta un índice propio creado con `make_index.py`.
- **Versiones de Antigravity:** el índice del repositorio apunta a 44.9.1. Para otras versiones ejecuta `fix.cmd scan` y mira qué bloques faltan.

---

## Preguntas frecuentes

<details>
<summary><b>¿Es seguro para mi equipo y mi cuenta?</b></summary>
<p>
La utilidad no usa la red, no descarga binarios de terceros, no lee tokens y no envía datos. Abre un archivo local, guarda una copia y reemplaza rangos de texto por espacios. Todo el código Python está en el repositorio y se puede leer línea por línea. No toca tu cuenta de Google. Ten en cuenta que modificar archivos del cliente puede entrar en conflicto con los términos del servicio; la decisión de usarlo es tuya.
</p>
</details>

<details>
<summary><b>¿Necesito VPN o acceso a servidores?</b></summary>
<p>
No. Funciona completamente sin conexión. No elimina restricciones regionales (para eso hay proyectos aparte) ni cambia la configuración de red.
</p>
</details>

<details>
<summary><b>¿Qué versión de Python instalo?</b></summary>
<p>
Python 3.10 o superior desde python.org. Durante la instalación marca "Add python.exe to PATH". No hacen falta paquetes externos.
</p>
</details>

<details>
<summary><b>Antigravity está en otra carpeta y la autodetección no encuentra el exe.</b></summary>
<p>
Ejecuta <code>fix.cmd</code>, elige el punto <b>10</b> e indica la ruta a <code>language_server.exe</code> (también vale la carpeta <code>resources\bin</code>). La ruta se guarda en <code>fix.config.json</code>. Para ejecuciones puntuales usa <code>--exe</code> o la variable <code>AG_FIX_EXE</code>.
</p>
</details>

<details>
<summary><b>Tras aplicar aparece: Startup failed: Language server exited unexpectedly.</b></summary>
<p>
Ese síntoma indica descriptores protobuf dañados: el parche se comió un byte 0x0a fuera del texto. En la versión 2.0.0 un <code>apply</code> normal no puede dejar el archivo así, porque después de escribir se ejecuta <code>--stamp</code> y se revierte automáticamente. Si el error aparece igualmente, ejecuta <code>fix.cmd restore</code>, luego <code>fix.cmd doctor</code> y adjunta la salida en un issue.
</p>
</details>

<details>
<summary><b>Antigravity se actualizó y el fix dejó de funcionar.</b></summary>
<p>
Ejecuta <code>fix.cmd scan</code>. Si todos los bloques salen como <code>OK</code> o <code>CHANGED</code>, basta <code>fix.cmd scan --write</code> y luego <code>apply</code>. Si aparecen <code>MISSING</code>, los textos cambiaron: actualiza <code>SPECS</code> en <code>tools/make_index.py</code> y reconstruye el índice.
</p>
</details>

<details>
<summary><b>¿En qué se diferencia de antigravity-bypass-russia y proyectos similares?</b></summary>
<p>
Esos proyectos resuelven un problema de red: saltan la restricción regional con un relé DNS y un parche de comprobación de país. Antigravity Fix hace otra cosa: quita las instrucciones de texto incrustadas en <code>language_server.exe</code>. Pueden convivir: si otro parcheador reescribe el exe, el watcher detecta el cambio de SHA256 y vuelve a aplicar los bloques en un minuto. Más detalles en <a href="docs/faq.md">docs/faq.md</a>.
</p>
</details>

<details>
<summary><b>¿Por qué Python y no Rust o un exe independiente?</b></summary>
<p>
Un script de Python se audita sin descompilar, no necesita compilador y funciona en cualquier Windows con Python 3.10+. La lógica de anclas y escritura de rangos ocupa unos cientos de líneas. Si más adelante hace falta un único archivo sin dependencias, PyInstaller puede generarlo, pero para auditar el código esta estructura es más cómoda.
</p>
</details>

<details>
<summary><b>¿Dónde se guardan las copias y puedo borrarlas?</b></summary>
<p>
En <code>language_server.exe.fix-backups</code> junto al exe: archivos <code>&lt;sha256&gt;.bin</code> de unos 256 MB, <code>state.json</code> y <code>fix.log</code>. Puedes borrarlas a mano, pero perderás <code>restore</code> para esa build. La utilidad solo limpia copias antiguas <code>.pre-restore.bin</code> y nunca borra las referenciadas por el estado.
</p>
</details>

<details>
<summary><b>¿Puedo recortar solo algunos bloques?</b></summary>
<p>
Sí: <code>fix.cmd apply --category proctor</code>, <code>--only id1,id2</code> o <code>--exclude id|category</code>. Lista completa: <code>fix.cmd list</code> o <code>docs/cli.md</code>.
</p>
</details>

---

## Estructura del repositorio

```text
antigravity-fix/
├─ fix.cmd                     lanzador para cmd.exe (menú y comandos)
├─ fix.py                      motor y CLI (Python 3.10+, solo stdlib)
├─ fix_api.py                  seccion API (BYOM): CLI y menu interactivo
├─ api_byom/                   vault, presets, catalogo, herramientas del gateway y relay autonomos
├─ presets/                    presets de proveedores (plusvibe, marcador closedai, openai, ...)
├─ tests/                      pruebas unittest sin red (nucleo y API)
├─ index.json                  índice de 55 bloques para la build 44.9.1
├─ fix.config.json             se crea en local, no entra en git
├─ tools/
│  ├─ make_index.py            genera index.json desde SPECS (anclas, end markers, cut)
│  └─ render_infographics.py   renderiza infografías con Pillow (Onest + ClosedAI Text 1.004 + Consolas)
├─ assets/                     icon.png, infografías 1600x900 (RU y set inglés *_en.png), fuentes Onest y ClosedAI Text, logo ClosedAI
├─ docs/                       artículos detallados y CHANGELOG
├─ .github/ISSUE_TEMPLATE/     plantillas de issues
├─ README.md                   English
├─ README.ru.md                Русский
├─ README.es.md                Español
├─ README.zh.md                中文
├─ CHANGELOG.md
├─ LICENSE                     MIT (Copyright (c) 2026 ClosedAI (spidozov))
├─ THIRD_PARTY_NOTICES.md      fuentes, JS de terceros y marcas
├─ docs/legal.md               aviso legal: ToS, responsabilidad, contacto para reclamaciones
└─ .gitignore                  copias, logs y estado nunca se suben
```

---

## Documentación

- [docs/how-it-works.md](docs/how-it-works.md): algoritmo de búsqueda, formato del índice, fusión de rangos, límites protobuf, rename-replace.
- [docs/cli.md](docs/cli.md): todos los comandos y opciones con ejemplos, códigos de salida, salida JSON.
- [docs/api.md](docs/api.md): guia de API (BYOM): arquitectura, vault, proveedores y modelos, relay dinamico, reinicio de Antigravity, diagnostico y seguridad.
- [docs/updating.md](docs/updating.md): qué hacer tras una actualización de Antigravity, cómo añadir o quitar un bloque en `SPECS`.
- [docs/faq.md](docs/faq.md): preguntas frecuentes, convivencia con otros parcheadores, notas de seguridad.
- [docs/legal.md](docs/legal.md): licencia, componentes de terceros, ToS y cumplimiento legal, contacto para reclamaciones.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): fuentes (Onest OFL 1.1, ClosedAI Text), bibliotecas de design-v2, marcas registradas.
- [CHANGELOG.md](CHANGELOG.md): historial de versiones.

---

---

<div align="center">

<img src="assets/closedai-mark-colorful.png" width="56" height="56" alt="ClosedAI" />

### Un proyecto de ClosedAI

Canal de Telegram: [@closedai_news](https://t.me/closedai_news) · Bot: [@closed_aibot](https://t.me/closed_aibot)

</div>

## Licencia y descargo de responsabilidad

- El código se distribuye bajo la licencia **[MIT](LICENSE)**, Copyright (c) 2026 ClosedAI (spidozov).
- El proyecto no está afiliado a Google ni cuenta con su aprobación. Google, Antigravity, Gemini y cualquier otra marca pertenecen a sus respectivos propietarios.
- En este repositorio no se distribuyen binarios de Antigravity. La utilidad modifica solo la copia local en tu equipo.
- Los componentes de terceros (la fuente Onest bajo SIL OFL 1.1, la fuente de marca propietaria ClosedAI Text y las bibliotecas JavaScript incluidas en `design-v2/`) se listan en **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)**. El aviso legal completo, incluido el cumplimiento y el contacto para reclamaciones, está en **[docs/legal.md](docs/legal.md)**.
- El proyecto se ofrece con fines de investigación, depuración y compatibilidad. Modificar software de terceros puede infringir sus términos de servicio o la legislación local (incluidas las normas sobre elusión de medidas tecnológicas); lo usas bajo tu propia responsabilidad y debes cumplir los términos de servicio y las leyes de tu jurisdicción.
- El autor no se hace responsable de restricciones de cuenta, pérdida de datos, fallos tras actualizaciones u otras consecuencias. Guarda copias antes de aplicar (la utilidad lo hace automáticamente).


## API (BYOM)

Antigravity Fix incluye la seccion `api` integrada con `agy-byom` (`127.0.0.1:24180`) y un relay de proxy dinamico (`127.0.0.1:24181`). No modifica binarios de Antigravity para el enrutamiento de API.

```bat
fix.cmd api status --json
fix.cmd api setup --provider plusvibe --key-env PLUSVIBE_API_KEY
fix.cmd api providers list
fix.cmd api models --provider plusvibe
fix.cmd api relay install
fix.cmd api relay status
fix.cmd api verify
fix.cmd api restart
fix.cmd api uninstall
```

- El relay (`127.0.0.1:24181`) detecta automaticamente proxies SOCKS5/HTTP locales activos y usa `direct` cuando la VPN esta apagada. `api relay install` mantiene el relay gestionado en ejecucion y reemplaza automaticamente un relay antiguo o ajeno en el puerto; `--restart` fuerza el reinicio del relay autonomo.
- `api restart` cierra Antigravity de forma ordenada, espera a que terminen `Antigravity` y `language_server` y lo vuelve a abrir con `launch-antigravity.cmd` y `AG_LS_PROXY` apuntando al relay. Pide una confirmacion UAC si `fix.cmd` no se ejecuta como administrador.
- Las escrituras en `config.json` son atomicas con respaldo `config.json.bak-YYYYmmdd-HHMMSS`; las claves API siempre se enmascaran.
- Guia completa, arquitectura, diagnostico y seguridad: [docs/api.md](docs/api.md).

A ClosedAI project. MIT © 2026 ClosedAI (spidozov).

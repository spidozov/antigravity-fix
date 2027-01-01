<!-- closedai-family -->
<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-white.png"><img src="assets/docs/closedai-black.png" width="34" alt="ClosedAI"></picture>

# Antigravity Fix

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-title-dark.png"><img src="assets/docs/closedai-title-light.png" width="362" alt="Antigravity Fix"></picture>

**ClosedAI · Puerta de enlace local para modelos**

[![License: MIT](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](#requisitos) [![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#requisitos)

[Русский](README.ru.md) | [English](README.md) | **Español** | [中文](README.zh.md)

[Resumen](#resumen) · [Inicio rápido](#inicio-rápido) · [Arquitectura](#arquitectura) · [Diagnóstico](#diagnóstico) · [Legal](#información-legal)

</div>

<a href="#arquitectura"><img src="assets/docs/closedai-es-1.png" height="54" alt="Puerta de enlace y relé"></a>
<a href="#diagnóstico"><img src="assets/docs/closedai-es-2.png" height="54" alt="Comprobar puertos"></a>

## Resumen

Antigravity Fix incluye un flujo API local (BYOM, modelos propios) para proveedores compatibles. La puerta de enlace estándar `agy-byom` sirve el catálogo en `127.0.0.1:24180`; un relé loopback independiente en `127.0.0.1:24181` maneja el tráfico proxy. El enrutamiento API no modifica los binarios de Antigravity.

El repositorio incluye también un flujo anterior para el archivo local `language_server.exe`. Depende de la versión de Antigravity y no es necesario para conectar modelos. El [historial](CHANGELOG.md) permite consultar los cambios del proyecto sin confundirlos con la versión instalada de Antigravity.

| Si quieres… | Empieza aquí |
|---|---|
| Conectar un proveedor | [Configuración de BYOM](#inicio-rápido) |
| Saber qué guarda e inicia `setup` | [Ciclo de la configuración](docs/api.md#configuration-lifecycle) |
| Investigar por qué no responde el puerto `24181` después de iniciar sesión | [Arranque del relé en Windows](docs/api.md#windows-background-startup) |

## Requisitos

Para el flujo de Windows se requieren Windows 10/11 y Python 3.10+. Node.js 18+ solo es necesario si la configuración instala `agy-byom` mediante `npx`. Ten disponibles un proveedor compatible y sus credenciales API. El acceso de red depende del proveedor.

El repositorio, la instalación de Antigravity y la configuración de usuario están en directorios distintos. Si cambias la carpeta del repositorio, `%APPDATA%\agy-byom\config.json` no se borra, pero la entrada de inicio del relé puede seguir apuntando al `fix.py` anterior.

## Inicio rápido

Desde el directorio del repositorio en una terminal de Windows:

```bat
fix.cmd api status --json
fix.cmd api setup --provider openai --key-env OPENAI_API_KEY --no-restart
fix.cmd api models --provider openai
fix.cmd api verify --json
```

Define `OPENAI_API_KEY` de forma segura antes de empezar, o elimina `--key-env` para introducirla de forma oculta. La configuración puede cambiar ajustes locales y el inicio automático del relé. Después, `fix.cmd api restart` recarga la sesión de escritorio; revisa la confirmación antes de continuar. Consulta opciones y desinstalación en la [guía API](docs/api.md).

### Qué cambia con cada comando

| Situación | Comando | Efecto |
|---|---|---|
| Consultar el estado | `fix.cmd api status --json` | No cambia la configuración. Puede devolver `0` aunque falte un componente. |
| Volver a iniciar los procesos | `fix.cmd api start` | Inicia la puerta de enlace y el relé si hace falta. No instala el inicio automático ni sincroniza modelos. |
| Actualizar la lista tras guardar un proveedor | `fix.cmd api setup --no-restart` | Configura, sincroniza y verifica sin reiniciar el editor. |
| Ver los modelos guardados | `fix.cmd api models --provider openai --json` | Lee la configuración. No solicita una generación al proveedor. |
| Retirar la integración del relé | `fix.cmd api uninstall` | Conserva la puerta de enlace y los proveedores. |

### Conectar un servicio local que ya está en marcha

Si tienes un servicio compatible con OpenAI que escucha en tu equipo y no requiere clave, sustituye la URL por la raíz de su API:

```bat
fix.cmd api providers add local --api openai-compatible --base-url http://127.0.0.1:1234/v1 --auth none
fix.cmd api models --provider local --json
```

Guardar un proveedor no garantiza que el catálogo devuelva modelos. Comprueba el catálogo y la sincronización del editor por separado. Consulta los [ejemplos y campos de modelos](docs/api.md#provider-examples).

## Arquitectura

```mermaid
flowchart LR
    A[Antigravity] -->|catálogo| G[agy-byom :24180]
    A -->|tráfico proxy| R[Relé loopback :24181]
    G -->|server.proxyUrl| R
    R --> U[Proxy local disponible o conexión directa]
    U --> P[Destino remoto]
    G -.->|sin relay configurado| P
```

La puerta de enlace y el relé usan puertos distintos. `--port` en la herramienta selecciona el puerto del relé; el de la puerta de enlace se guarda en la bóveda. Mantén el mismo puerto del relé en todos los comandos. El relé no tiene autenticación: mantenlo en loopback.

### Mapa del proceso · de la configuración a la señal

```mermaid
flowchart TD
    A[Elegir proveedor] --> B[Validar y guardar configuración]
    B --> C[Recargar gateway si está disponible]
    C --> D[Comprobar gateway y relé]
    D --> E[Reiniciar escritorio si hace falta]
    B -->|datos inválidos| X[Revisar entrada; sin escritura]
```

Guardar la configuración no demuestra que la puerta de enlace la haya recargado. La bóveda y sus copias contienen credenciales: restringe el acceso y no las compartas ni las subas al repositorio.

<details>
<summary>Archivos que conviene consultar después de configurar</summary>

| En `%APPDATA%\agy-byom` | Para qué sirve |
|---|---|
| `config.json`, `config.json.bak-*` | Comparar proveedores, modelos y ajustes de proxy. Ambos contienen credenciales. |
| `data\relay-state.json` | Ver el PID y la ruta del script que ejecuta el relé. |
| `logs\relay.log` | Consultar el inicio del relé y sus cambios de proxy local. |
| `antigravity-relaunch.log` | Ver hasta dónde llegó el reinicio de la aplicación. |

</details>

## Diagnóstico

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
```

| Señal | Qué revisar |
|---|---|
| Gateway desconectado | Comprueba disponibilidad; `fix.cmd api start` inicia los servicios si hace falta. |
| Sin modelos | Revisa `fix.cmd api providers list`, `fix.cmd api models` y los proveedores habilitados. |
| Relé activo, túnel fallido | Revisa el estado y el registro del relé, la conectividad y posibles conflictos de puerto. |
| Proxy no coincide | Revisa la verificación y los ajustes del relé; consulta la [guía API](docs/api.md). |
| Verificación correcta | Pasaron las comprobaciones locales, no una prueba de autorización o generación del proveedor. |

`api verify` devuelve 0 solo si pasan todas las comprobaciones; `api status` puede devolver 0 aunque falten componentes. Para regresión sin conexión: `python -m unittest discover -s tests -v`.

### Si `127.0.0.1:24181` rechaza la conexión

Ejecuta `fix.cmd api relay status --json`. Una conexión rechazada en ese puerto ocurre antes de comprobar un certificado remoto. Compara la ruta del script registrada con la carpeta actual del repositorio. Si el puerto escucha pero `relay_tunnel_ok` es `false`, consulta `relay_tunnel_detail`: puede indicar un tiempo de espera agotado o un error de TLS. Una respuesta HTTP confirma que hubo conexión, no que el proveedor haya aceptado las credenciales.

## Más información

- [Guía API (BYOM)](docs/api.md): configuración, ciclo de vida, seguridad y diagnóstico.
- [Preguntas frecuentes](docs/faq.md) · [Historial](CHANGELOG.md)

## Información legal

Código: [MIT](LICENSE), © 2026 ClosedAI (spidozov). Consulta el [aviso legal](docs/legal.md) y los [avisos de terceros](THIRD_PARTY_NOTICES.md). El proyecto no está afiliado a Google ni cuenta con su aprobación; las marcas pertenecen a sus titulares. No se distribuyen binarios de Antigravity. Cumple los términos y las leyes aplicables.

---

<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-white.png"><img src="assets/docs/closedai-black.png" width="25" alt="ClosedAI"></picture>

<strong>ClosedAI</strong> · <a href="https://t.me/closedai_news">Noticias del proyecto</a> · <a href="https://t.me/closed_aibot">Bot de IA</a>

</div>

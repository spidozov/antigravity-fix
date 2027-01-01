<div align="center">

<img src="assets/closedai-mark-colorful.png" width="64" alt="ClosedAI" />

# Antigravity Fix

**ClosedAI · Puerta de enlace local para modelos**

[![License: MIT](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](#requisitos) [![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#requisitos)

[Русский](README.ru.md) | [English](README.md) | **Español** | [中文](README.zh.md)

[Resumen](#resumen) · [Inicio rápido](#inicio-rápido) · [Arquitectura](#arquitectura) · [Diagnóstico](#diagnóstico) · [Legal](#información-legal)

</div>

## Resumen

Antigravity Fix incluye un flujo API local (BYOM, modelos propios) para proveedores compatibles. La puerta de enlace estándar `agy-byom` sirve el catálogo en `127.0.0.1:24180`; un relé loopback independiente en `127.0.0.1:24181` maneja el tráfico proxy. El enrutamiento API no modifica los binarios de Antigravity.

El repositorio también contiene un **flujo heredado de gestión de binarios locales**, separado de BYOM y dependiente de la versión de la aplicación. Tras una actualización no se garantiza la compatibilidad. Esta página se centra en la integración API estándar.

## Requisitos

Para el flujo de Windows se requieren Windows 10/11 y Python 3.10+. Node.js 18+ solo es necesario si la configuración instala `agy-byom` mediante `npx`. Ten disponibles un proveedor compatible y sus credenciales API. El acceso de red depende del proveedor.

## Inicio rápido

Desde el directorio del repositorio en una terminal de Windows:

```bat
fix.cmd api status --json
fix.cmd api setup --provider openai --key-env OPENAI_API_KEY --no-restart
fix.cmd api models --provider openai
fix.cmd api verify --json
```

Define `OPENAI_API_KEY` de forma segura antes de empezar, o elimina `--key-env` para introducirla de forma oculta. La configuración puede cambiar ajustes locales y el inicio automático del relé. Después, `fix.cmd api restart` recarga la sesión de escritorio; revisa la confirmación antes de continuar. Consulta opciones y desinstalación en la [guía API](docs/api.md).

## Arquitectura

<img src="assets/docs/es-architecture.png" height="46" alt="">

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

## Diagnóstico

<img src="assets/docs/es-diagnostics.png" height="46" alt="">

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

## Más información

- [Guía API (BYOM)](docs/api.md): configuración, ciclo de vida, seguridad y diagnóstico.
- [Preguntas frecuentes](docs/faq.md) · [Historial](CHANGELOG.md)

## Información legal

Código: [MIT](LICENSE), © 2026 ClosedAI (spidozov). Consulta el [aviso legal](docs/legal.md) y los [avisos de terceros](THIRD_PARTY_NOTICES.md). El proyecto no está afiliado a Google ni cuenta con su aprobación; las marcas pertenecen a sus titulares. No se distribuyen binarios de Antigravity. Cumple los términos y las leyes aplicables.

<div align="center">

**Un proyecto de ClosedAI** · [Telegram](https://t.me/closedai_news) · [Bot](https://t.me/closed_aibot)

</div>

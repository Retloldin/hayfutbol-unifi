# hayfutbol-unifi

Sincroniza automáticamente las IPs bloqueadas por LaLiga —publicadas por [hayahora.futbol](https://hayahora.futbol)— en una regla de **Policy-Based Routing (PBR)** de UniFi. Pensado para enrutar esos destinos por una WAN o VPN ya configurada, evitando cortes de servicio durante eventos deportivos.

---

## Tabla de contenidos

1. [Descripción](#descripción)
2. [Características](#características)
3. [Requisitos](#requisitos)
4. [Instalación](#instalación)
5. [Uso](#uso)
6. [Configuración](#configuración)
7. [Agregación CIDR](#agregación-cidr)
8. [Notificaciones](#notificaciones)
9. [systemd](#systemd)
10. [Arquitectura técnica](#arquitectura-técnica)
11. [Documentación oficial](#documentación-oficial)
12. [Nota sobre el uso de IA](#nota-sobre-el-uso-de-ia)
13. [Aviso legal](#aviso-legal)
14. [Licencia](#licencia)

---

## Descripción

Cuando LaLiga ordena bloqueos DNS/IPs a los operadores, muchos usuarios pierden acceso a servicios legítimos. Este proyecto consulta las listas de IPs bloqueadas existentes en `hayahora.futbol`, agrega las direcciones IPv4 en rangos CIDR y actualiza una regla PBR existente en un controlador UniFi (UCG, UDM, etc.).

El objetivo es **automatizar el bypass** de esos bloqueos en tu red propia, enviando el tráfico hacia esos destinos por una ruta alternativa (VPN, WAN secundaria, etc.) sin intervención manual.

---

## Características

- **Fuente parametrizable**: Por defecto consulta `hayahora.futbol` (any, movistar, digi, vodafone, orange, masmovil) pero se pueden añadir otras fuentes personalizadas.
- **Agregación IPv4 inteligente**:
  - Colapso conservador de IPs contiguas.
  - Sobreinclusión configurable por prefijos mayores si hay demasiadas entradas.
  - Exclusión de rangos privados, loopback, multicast, etc.
- **Autopausa**: pausa la regla cuando no hay bloqueos activos y la reactiva cuando reaparecen.
- **Intervalos adaptativos**: configurable para balancear rapidez de reacción y carga en el controlador.
- **Cliente UniFi local**: sin necesidad de SSH, usando endpoints V2 de UniFi OS.
- **Notificaciones**: Telegram, Discord y Slack.
- **CLI completa**: `sync`, `dry-run`, `status`, `run`, `routes`, `test-notify`.

---

## Requisitos

- Python >= 3.11
- Controlador UniFi con acceso local o API key (UniFi Network 10.x+)
- Una regla PBR preexistente en UniFi (ver [Configuración](#configuración))
- Conectividad a Internet para consultar `hayahora.futbol`

---

## Instalación

```bash
# Clonar el repositorio
git clone https://github.com/tu-usuario/hayfutbol-unifi.git
cd hayfutbol-unifi

# Crear entorno virtual
python3.11 -m venv .venv
source .venv/bin/activate

# Instalar
pip install -e .

# Copiar y editar configuración
cp config.example.toml config.toml
```

Edita `config.toml` con los datos de tu controlador UniFi y el `_id` de la regla PBR.

---

## Uso

### Ver qué haría sin modificar UniFi

```bash
hayfutbol -c config.toml dry-run
```

### Sincronizar una vez

```bash
hayfutbol -c config.toml sync
```

### Ejecutar como servicio continuo

```bash
hayfutbol -c config.toml run
```

### Ver el último estado local guardado

```bash
hayfutbol -c config.toml status
```

### Listar traffic routes para copiar el `_id`

```bash
hayfutbol -c config.toml routes
```

### Exportar el JSON de la regla configurada

```bash
hayfutbol -c config.toml export
```

### Enviar una notificación de prueba

```bash
hayfutbol -c config.toml test-notify
```

---

## Configuración

El archivo `config.toml` tiene las siguientes secciones:

### `source`

| Campo | Descripción |
|-------|-------------|
| `provider` | Endpoint a consultar: `any`, `movistar`, `digi`, `vodafone`, `orange`, `masmovil` |
| `endpoints.*` | URLs de cada proveedor (personalizables) |
| `timeout_seconds` | Timeout para la petición HTTP |

### `aggregation`

| Campo | Descripción |
|-------|-------------|
| `target_max_entries` | Máximo de entradas deseadas en la regla UniFi |
| `allow_overinclude` | Permitir agrupar en prefijos mayores si se excede el límite |
| `initial_overinclude_prefix` | Prefijo inicial para sobreinclusión (ej. `/29`) |
| `minimum_overinclude_prefix` | Prefijo mínimo permitido (ej. `/24`) |
| `exclude_private` | Excluir rangos privados, loopback, multicast, etc. |

### `unifi`

| Campo | Descripción |
|-------|-------------|
| `base_url` | URL del controlador UniFi (ej. `https://192.168.1.1`) |
| `site` | Sitio de UniFi (normalmente `default`) |
| `verify_tls` | Verificar certificado TLS |
| `auth_method` | `auto`, `api_key` o `local` |
| `api_key` | API key de UniFi Network 10.x (recomendado) |
| `username` / `password` | Credenciales de usuario local (sin MFA) |
| `rule_id` | `_id` de la regla PBR existente a modificar |

### `runtime`

| Campo | Descripción |
|-------|-------------|
| `empty_interval_seconds` | Intervalo de comprobación cuando no hay bloqueos (por defecto 600s = 10min) |
| `active_interval_seconds` | Intervalo cuando hay bloqueos activos (por defecto 60s) |
| `state_file` | Fichero JSON para persistir estado local |
| `log_file` | Fichero de logs |
| `log_level` | Nivel de logging (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

### `notifications`

Soporte para Telegram (`bot_token`, `chat_id`), Discord (`webhook_url`) y Slack (`webhook_url`). Cada canal puede habilitarse individualmente.

---

## Agregación CIDR

Por defecto:

1. Se ignoran todas las direcciones que no sean IPv4.
2. Se excluyen rangos privados, loopback, multicast, link-local y reservados.
3. Se colapsan IPs contiguas sin incluir direcciones extra (agregación conservadora).
4. Si el resultado supera `target_max_entries`, se agrupa por prefijos mayores empezando en `initial_overinclude_prefix` hasta intentar bajar del número máximo de entradas configuradas.

Ejemplo de configuración:

```toml
[aggregation]
target_max_entries = 250
allow_overinclude = true
initial_overinclude_prefix = 29
minimum_overinclude_prefix = 23
exclude_private = true
```

---

## Notificaciones

Cada vez que se actualiza la regla PBR (activación, pausa o modificación de destinos), el sistema puede notificar vía:

- **Telegram**: usando un bot y un `chat_id`.
- **Discord**: mediante un webhook URL.
- **Slack**: mediante un webhook URL.

Las notificaciones informan del número de rangos/IPs sincronizados y del estado de la regla.

---

## systemd

Es recomendable ejecutar el script como un servicio para mantener la sincronización automática. Hay un ejemplo de unidad systemd (`systemd.service.example`) que puedes adaptar. Estos son los pasos básicos para configurarlo en un sistema Debian/Ubuntu:

```bash
# Crear usuario sin privilegios
sudo useradd -r -s /usr/sbin/nologin hayfutbol

# Clonar en /opt
sudo git clone https://github.com/Retloldin/hayfutbol-unifi /opt/hayfutbol-unifi
cd /opt/hayfutbol-unifi
sudo python3 -m venv .venv
sudo .venv/bin/pip install -e .
sudo cp config.example.toml config.toml
sudo vi config.toml

# Ajustar permisos
sudo chown -R hayfutbol:hayfutbol /opt/hayfutbol-unifi

# Copiar la unidad systemd y activar
sudo cp systemd.service.example /etc/systemd/system/hayfutbol-unifi.service
sudo systemctl daemon-reload
sudo systemctl enable --now hayfutbol-unifi
```

Se recomienda ejecutar el servicio con un usuario sin privilegios.

---

## Arquitectura técnica

### Endpoints UniFi OS V2 utilizados

- `POST /api/auth/login` — autenticación con usuario local.
- `GET /proxy/network/v2/api/site/{site}/trafficroutes` — listar reglas PBR.
- `PUT /proxy/network/v2/api/site/{site}/trafficroutes/{rule_id}` — actualizar regla.

Si se configura `api_key`, se usa el header `X-API-KEY` y se omite el login.

### Payload de la regla

El script busca la regla por `_id`, conserva el resto del payload original y actualiza exclusivamente:

- `enabled` — activar o pausar la regla.
- `matching_target = "IP"` — fuerza el matching por IP.
- `ip_addresses` — destinos `/32`.
- `ip_ranges` — CIDR mayores, en formato `ip_start/ip_stop/ip_version`.
- `domains` y `regions` — se vacían para que el destino sea exclusivamente IP.

### Flujo de ejecución

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  hayahora   │────▶│   Parseo    │────▶│ Agregación  │────▶│   UniFi     │
│  .futbol    │     │    IPv4     │     │    CIDR     │     │    PBR      │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                                                              │
                                                              ▼
                                                        ┌─────────────┐
                                                        │  Notificar  │
                                                        │  (opcional) │
                                                        └─────────────┘
```

---

## Documentación oficial

- [UniFi Gateway: Policy-Based Routing](https://help.ui.com/hc/en-us/articles/12566175125783-UniFi-Gateway-Policy-Based-Routing)
- [Traffic & Policy Management](https://help.ui.com/hc/en-us/articles/5546542486551-Traffic-Policy-Management-in-UniFi)
- [Getting Started with UniFi API](https://help.ui.com/hc/en-us/articles/30076656117655-Getting-Started-with-UniFi-API)

---

## Nota sobre el uso de IA

Parte del código, la documentación y la estructura de este proyecto fueron generados o asistidos por herramientas de inteligencia artificial. Todo el contenido ha sido revisado, verificado y adaptado manualmente para garantizar su corrección técnica y adecuación al propósito del proyecto.

---

## Aviso legal

Este proyecto se publica con fines de automatización, auditoría y gestión de redes propias. Úsalo solo en infraestructuras que administras o donde tienes autorización expresa. El operador de la red es responsable de cumplir la normativa aplicable, los contratos de servicio y las condiciones de uso de UniFi, proveedores VPN/WAN y fuentes consultadas.

---

## Licencia

[MIT License](LICENSE)

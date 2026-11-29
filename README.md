# Hop Lab

[🇪🇸 Español](#-español) · [🇬🇧 English](#-english)

---

## 🇪🇸 Español

Kali Linux en Docker, con las herramientas que suelo usar ya instaladas y un menú en Python para no tener que recordar los comandos. La imagen se construye con **Docker Compose** a partir de un `dockerfile`, así que actualizar el lab es simplemente volver a construir: no hay que "parchear" un contenedor en caliente ni pelearse con snapshots.

### Archivos del proyecto

| Archivo | Para qué sirve |
|---|---|
| `dockerfile` | Define la imagen: base Kali rolling + herramientas + Tor/proxychains |
| `compose.yaml` | Servicio `kali`, red del host, privilegios y el volumen compartido |
| `.env` | Carpeta del host que se monta en `/home/kali` (`HOP_HOME`) |
| `Hop_Lab_Manager.py` | Menú interactivo: iniciar, shell, detener, actualizar |
| `constructor.sh` | Atajo para construir la imagen con Compose |
| `config/proxychains.conf` | Configuración de proxychains apuntando a Tor |

### Qué incluye la imagen

| Categoría | Herramientas |
|---|---|
| Reconocimiento | `nmap`, `arp-scan`, `net-tools` |
| Explotación | `metasploit-framework`, `sqlmap`, `hydra`, `evil-winrm`, `nikto`, `nuclei` |
| Web | `dirb`, `dirbuster`, `wfuzz`, `whatweb`, `wpscan`, `gophish` |
| Post-explotación | `python3-impacket`, `enum4linux` |
| Forense / estego | `exiftool`, `steghide` |
| OSINT | `theharvester` |
| Vulnerabilidades | `nessus` (Tenable, se activa en `https://localhost:8834`) |
| Anonimato | `tor` + `proxychains` (ya configurado) |
| Utilidades | `git`, `nano`, `python3`, `pip`, `netcat-traditional`, `iproute2`, `iputils-ping`, `ftp` |

Además: wordlists en `/root` (`rockyou.txt` y las de `dirbuster` en `/root/wordlists/`).

### Requisitos

- Docker con el plugin **Compose v2** (`docker compose`). También funciona con `docker-compose` v1.
- Python 3 y `colorama` → `pip install colorama`
- Si tu usuario está en el grupo `docker`, el script no pide contraseña; si no, usa `sudo` automáticamente.

### Instalación

```bash
git clone <este-repo>
cd dockerfile
pip install colorama
./constructor.sh        # opcional: la opción 1 del menú también construye si falta la imagen
```

### Uso

```bash
python3 Hop_Lab_Manager.py
```

| Opción | Acción | Qué hace exactamente |
|---|---|---|
| `1` | Iniciar | `docker compose up -d`. Si la imagen aún no existe, la construye mostrando el progreso. Si ya existe, levanta en segundos (no reconstruye). Funciona desde cualquier carpeta |
| `2` | Shell | `docker exec -ti hop_lab /bin/bash` (en Windows, `cmd`) |
| `3` | Detener / eliminar | `docker compose down`. Elimina el contenedor; la imagen y la carpeta compartida se conservan |
| `4` | Actualizar / rebuild | Reconstruye la imagen (`build --pull --no-cache`) mostrando el progreso en directo, recrea el contenedor y borra la imagen vieja |
| `5` | Salir | Cierra el menú (no para el contenedor) |

### Volumen compartido

Dentro del contenedor tu "escritorio" es **`/home/kali`**, y está conectado a una carpeta del host:

```yaml
# compose.yaml
volumes:
  - ${HOP_HOME:-/home/hop/Descargas/jueguitos}:/home/kali
```

La ruta se cambia en **`.env`**:

```dotenv
HOP_HOME=/home/hop/Descargas/jueguitos
```

Todo lo que guardes en `/home/kali` (dentro del contenedor) aparece en esa carpeta del host y **persiste** entre reinicios y actualizaciones. Lo que escribas fuera de esa ruta vive en la capa del contenedor y se pierde al recrearlo.

> ¿Por qué no montar la carpeta desde la que lanzas el script, como antes? Porque Compose está atado al directorio del `compose.yaml`: si el volumen dependiera del `$PWD`, la carpeta compartida cambiaría según desde donde abras el menú. Con `.env` es siempre la misma y el menú se puede lanzar desde cualquier sitio.

### Actualizar (opción 4)

Kali es una distribución *rolling*: se queda vieja rápido. En vez de entrar al contenedor y hacer `apt upgrade` (que además deja paquetes retenidos y ensucia la imagen), la opción 4 reconstruye la imagen desde cero:

> 🧠 **¿No basta con la opción 1?** No. La opción 1 usa `up` y no reconstruye nunca si la imagen ya existe. La 4 es la única que vuelve a ejecutar el `apt update/full-upgrade` del `dockerfile` (con `--no-cache`, porque si no Docker reutiliza las capas cacheadas).

```bash
docker compose build --pull --no-cache   # base Kali nueva + apt update/full-upgrade + herramientas
docker compose up -d --force-recreate    # contenedor nuevo con la imagen nueva
docker rmi <id-imagen-vieja>             # borra la anterior
```

- `--pull` coge la última `kalilinux/kali-rolling`.
- `--no-cache` obliga a repetir el `apt update && apt full-upgrade` del `dockerfile`; sin esto Docker reutilizaría la caché y no actualizaría nada.
- La imagen nueva se construye desde la base, **no es hija de la anterior**, así que la vieja se puede borrar de verdad (con `docker commit` era imposible: Docker responde `image has dependent child images`).
- Si el build falla, no se toca nada: sigues con la imagen y el contenedor que tenías.

> ⚠️ Al reconstruir se pierde lo que hayas instalado a mano dentro del contenedor. Si quieres conservarlo, añádelo al `dockerfile` y forma parte de la imagen.
>
> ⚠️ La imagen antigua se elimina. Si prefieres guardarla para volver atrás, comenta el `docker rmi` al final de `actualizar()`.
>
> 🧹 Si vienes de la versión con `docker commit`, la primera actualización deja atrás las cadenas de imágenes viejas. Puedes limpiarlas con `docker image prune -f` (solo borra imágenes colgantes).

### Nessus

La imagen trae **Nessus 10.12.7**, descargado del `.deb` oficial de Tenable (no está en los repos de Kali). Arranca solo al levantar el contenedor y escucha en **https://localhost:8834** (y, como la red es `host`, también en la IP del anfitrión).

La primera vez hay que activarlo:

1. Abre `https://localhost:8834` y acepta el aviso del certificado autofirmado.
2. Elige **Nessus Essentials** (gratis hasta 16 IPs) y pide el código de activación con tu correo.
3. Pega el código y deja que descargue el feed de plugins (~1,5 GB).

También se puede hacer por consola:

```bash
docker exec -ti hop_lab /opt/nessus/sbin/nessuscli fetch --register <CODIGO>
docker exec -ti hop_lab /opt/nessus/sbin/nessuscli update --plugins-only
```

Los datos (licencia, usuarios, certificados y plugins) están en el volumen **`hop_lab_nessus_data`**, montado en `/opt/nessus/var/nessus`: sobreviven a `down` y a las actualizaciones. Solo se pierden si borras el volumen:

```bash
docker volume rm hop_lab_nessus_data
```

Para fijar otra versión en el build: `--build-arg NESSUS_VERSION=10.12.7`.

> ⚠️ Nessus es software propietario de Tenable: el build descarga el instalador oficial y usarlo implica aceptar su licencia. El feed de plugins no va en la imagen, se baja al activar. Con `network_mode: host`, el puerto 8834 queda accesible desde la red local; no lo expongas en redes que no controles.

### Detalles técnicos

- **`network_mode: host`**: comparte la red del host; las herramientas ven tus interfaces y las reverse shells funcionan sin mapear puertos.
- **`privileged: true`**: acceso a dispositivos; necesario para `arp-scan`, capturas, montajes, etc.
- El contenedor se queda dormido con `tail -f /dev/null` y entras con la opción 2.
- Las listas de `apt` se borran al construir para que la imagen pese menos: si instalas algo dentro del contenedor, haz `apt update` primero.
- `DEBIAN_FRONTEND=noninteractive` evita que `dpkg` se quede esperando respuestas durante el build.

### Problemas típicos

**Parece que se queda congelado.** Está construyendo: la primera construcción (o una actualización) descarga varios GB de paquetes. Ahora el progreso real de Docker se muestra en directo. Puedes cortar con `Ctrl+C` sin romper nada: la imagen anterior se conserva y el siguiente intento reutiliza lo ya descargado.

**Pulsé 1 y no aparecen las herramientas nuevas.** La opción 1 no reconstruye si la imagen ya existe. Añade lo que quieras al `dockerfile` y pulsa **4**.

**¿Comparte la IP con el anfitrión?** Sí, `network_mode: host`. Dentro del contenedor:

```bash
hostname -I      # o: ip -br a
```

debe devolver las mismas IPs que en el host. La imagen incluye `iproute2` e `iputils-ping` para poder comprobarlo (antes `ip` no estaba instalado y parecía que no había red).

### Avisos

- Es un contenedor `--privileged` con red del host: úsalo en tu máquina de laboratorio, nunca en producción.
- Al recrear el contenedor se pierde su capa de escritura, salvo lo que esté en `/home/kali`.
- Usa todo esto solo en sistemas y redes para los que tengas permiso.

---

## 🇬🇧 English

Kali Linux in Docker, preloaded with the tools I actually use, plus a Python menu so I don't have to remember Docker commands. The image is built with **Docker Compose** from a `dockerfile`, so updating the lab is just rebuilding it — no hot-patching a container and no snapshot hacks.

### Project files

| File | Purpose |
|---|---|
| `dockerfile` | Image definition: Kali rolling base + tools + Tor/proxychains |
| `compose.yaml` | `kali` service, host networking, privileges and the shared volume |
| `.env` | Host folder mounted at `/home/kali` (`HOP_HOME`) |
| `Hop_Lab_Manager.py` | Interactive menu: start, shell, stop, update |
| `constructor.sh` | Shortcut to build the image through Compose |
| `config/proxychains.conf` | Proxychains config routing traffic through Tor |

### What's inside the image

| Category | Tools |
|---|---|
| Recon | `nmap`, `arp-scan`, `net-tools` |
| Exploitation | `metasploit-framework`, `sqlmap`, `hydra`, `evil-winrm`, `nikto`, `nuclei` |
| Web | `dirb`, `dirbuster`, `wfuzz`, `whatweb`, `wpscan`, `gophish` |
| Post-exploitation | `python3-impacket`, `enum4linux` |
| Forensics / stego | `exiftool`, `steghide` |
| OSINT | `theharvester` |
| Vulnerabilities | `nessus` (Tenable, activated at `https://localhost:8834`) |
| Anonymity | `tor` + `proxychains` (preconfigured) |
| Utilities | `git`, `nano`, `python3`, `pip`, `netcat-traditional`, `iproute2`, `iputils-ping`, `ftp` |

Plus wordlists in `/root` (`rockyou.txt` and the `dirbuster` lists under `/root/wordlists/`).

### Requirements

- Docker with the **Compose v2** plugin (`docker compose`). `docker-compose` v1 also works.
- Python 3 and `colorama` → `pip install colorama`
- If your user is in the `docker` group the script won't ask for a password; otherwise it falls back to `sudo`.

### Install

```bash
git clone <this-repo>
cd dockerfile
pip install colorama
./constructor.sh        # optional: menu option 1 also builds the image if missing
```

### Usage

```bash
python3 Hop_Lab_Manager.py
```

| Option | Action | What it actually does |
|---|---|---|
| `1` | Start | `docker compose up -d`. Builds the image with live progress if it doesn't exist yet; if it does, it starts in seconds (no rebuild). Works from any directory |
| `2` | Shell | `docker exec -ti hop_lab /bin/bash` (falls back to `cmd` on Windows) |
| `3` | Stop / remove | `docker compose down`. Removes the container; the image and the shared folder stay |
| `4` | Update / rebuild | Rebuilds the image (`build --pull --no-cache`) with live progress, recreates the container and deletes the old image |
| `5` | Quit | Leaves the menu (does **not** stop the container) |

### Shared volume

Inside the container your "desktop" is **`/home/kali`**, bind-mounted to a host folder:

```yaml
# compose.yaml
volumes:
  - ${HOP_HOME:-/home/hop/Descargas/jueguitos}:/home/kali
```

Change the path in **`.env`**:

```dotenv
HOP_HOME=/home/hop/Descargas/jueguitos
```

Anything you save in `/home/kali` shows up in that host folder and **persists** across restarts and updates. Anything outside that path lives in the container layer and is lost when the container is recreated.

> Why not mount the directory you launch the script from, like before? Because Compose is tied to the `compose.yaml` directory: a `$PWD`-based volume would change the shared folder depending on where you run the menu. With `.env` it's always the same folder and the menu works from anywhere.

### Updating (option 4)

Kali is a *rolling* distro, so it ages fast. Instead of `apt upgrade` inside a running container (which keeps packages back and dirties the image), option 4 rebuilds the image from scratch:

> 🧠 **Isn't option 1 enough?** No. Option 1 runs `up` and never rebuilds an existing image. Option 4 is the only one that re-runs the `apt update/full-upgrade` from the `dockerfile` (using `--no-cache`, otherwise Docker reuses cached layers).

```bash
docker compose build --pull --no-cache   # fresh Kali base + apt update/full-upgrade + tools
docker compose up -d --force-recreate    # new container from the new image
docker rmi <old-image-id>                # delete the previous image
```

- `--pull` fetches the latest `kalilinux/kali-rolling`.
- `--no-cache` forces the `apt update && apt full-upgrade` in the `dockerfile` to run again; without it Docker reuses the cache and nothing gets updated.
- The new image is built from the base, **not as a child of the old one**, so the old image really can be deleted (with `docker commit` it was impossible: Docker answers `image has dependent child images`).
- If the build fails, nothing is touched: your current image and container stay as they were.

> ⚠️ Rebuilding discards anything you installed by hand inside the container. Add it to the `dockerfile` so it becomes part of the image.
>
> ⚠️ The old image is deleted. If you'd rather keep it as a rollback point, comment out the `docker rmi` call at the end of `actualizar()`.
>
> 🧹 Coming from the `docker commit` version? The first update leaves the old image chains behind. Clean them up with `docker image prune -f` (only dangling images are removed).

### Nessus

The image ships **Nessus 10.12.7**, downloaded from Tenable's official `.deb` (it's not in the Kali repos). It starts automatically with the container and listens on **https://localhost:8834** (and, since networking is `host`, on the host IP too).

First run needs activation:

1. Open `https://localhost:8834` and accept the self-signed certificate warning.
2. Pick **Nessus Essentials** (free for up to 16 IPs) and request an activation code by email.
3. Paste the code and let it download the plugin feed (~1.5 GB).

You can also do it from the CLI:

```bash
docker exec -ti hop_lab /opt/nessus/sbin/nessuscli fetch --register <CODE>
docker exec -ti hop_lab /opt/nessus/sbin/nessuscli update --plugins-only
```

Data (license, users, certificates and plugins) lives in the **`hop_lab_nessus_data`** volume, mounted at `/opt/nessus/var/nessus`: it survives `down` and rebuilds. It's only lost if you delete the volume:

```bash
docker volume rm hop_lab_nessus_data
```

To pin a different version at build time: `--build-arg NESSUS_VERSION=10.12.7`.

> ⚠️ Nessus is proprietary Tenable software: the build downloads the official installer and using it means accepting their license. The plugin feed is not baked into the image; it's fetched on activation. With `network_mode: host`, port 8834 is reachable from your local network, so don't expose it on networks you don't control.

### Technical details

- **`network_mode: host`**: shares the host network, so tools see your interfaces and reverse shells work without port mapping.
- **`privileged: true`**: device access; needed for `arp-scan`, packet capture, mounts, etc.
- The container idles with `tail -f /dev/null`; jump in with option 2.
- APT lists are wiped during the build to keep the image small: run `apt update` first if you install packages inside the container.
- `DEBIAN_FRONTEND=noninteractive` keeps `dpkg` from waiting for input during the build.

### Common issues

**It looks frozen.** It's building: the first build (or an update) downloads several GB of packages. Docker's real progress is now streamed live. You can hit `Ctrl+C` safely: the previous image stays and the next attempt reuses what was already downloaded.

**I pressed 1 and the new tools aren't there.** Option 1 never rebuilds an existing image. Add what you need to the `dockerfile` and press **4**.

**Does it share the host IP?** Yes, `network_mode: host`. Inside the container:

```bash
hostname -I      # or: ip -br a
```

should return the same IPs as the host. The image now ships `iproute2` and `iputils-ping` so you can check it (previously `ip` wasn't installed, which made it look like networking was broken).

### Disclaimer

- This is a `--privileged` container with host networking: run it on your own lab machine, never in production.
- Recreating the container wipes its writable layer except whatever lives in `/home/kali`.
- Only use this against systems and networks you are allowed to test. Anything else is illegal, and that's on you.

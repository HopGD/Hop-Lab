import os
import subprocess
import sys
import threading
import time
from colorama import init, Fore, Style

init(autoreset=True)

#   Variables:

CONTAINER_NAME = "hop_lab"
IMAGEN = "hop_lab:latest"
SERVICIO = "kali"
PROYECTO = "hop_lab"  # Debe coincidir con "name:" de compose.yaml

DIR_PROYECTO = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_COMPOSE = os.path.join(DIR_PROYECTO, "compose.yaml")
ARCHIVO_ENV = os.path.join(DIR_PROYECTO, ".env")

HOST_HOME_POR_DEFECTO = "/home/hop/Descargas/jueguitos"
HOME_CONTENEDOR = "/home/kali"

_sudo = None
_compose = None

# Funciones auxiliares:

# Prefijo sudo solo si hace falta (si el usuario está en el grupo docker no molesta pidiendo contraseña)
def sudo_prefix():
    global _sudo
    if _sudo is None:
        if sys.platform.startswith("win"):
            _sudo = ""
        else:
            listo = subprocess.call("docker info", shell=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
            _sudo = "" if listo else "sudo "
    return _sudo

# Comando de compose (v2 "docker compose" o v1 "docker-compose")
def compose_cmd():
    global _compose
    if _compose is None:
        v2 = subprocess.call(f"{sudo_prefix()}docker compose version", shell=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
        _compose = f"{sudo_prefix()}docker compose" if v2 else f"{sudo_prefix()}docker-compose"
    return _compose

# Compose + ruta absoluta al proyecto (funciona desde cualquier directorio)
def compose():
    return f'{compose_cmd()} -f "{ARCHIVO_COMPOSE}"'

# Lee HOP_HOME de .env; si no existe, usa la ruta por defecto
def leer_env():
    valor = None
    if os.path.isfile(ARCHIVO_ENV):
        try:
            with open(ARCHIVO_ENV, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.strip()
                    if not linea or linea.startswith("#") or "=" not in linea:
                        continue
                    clave, val = linea.split("=", 1)
                    if clave.strip() == "HOP_HOME":
                        val = val.strip().strip('"').strip("'")
                        if val:
                            valor = os.path.expandvars(os.path.expanduser(val))
        except OSError:
            pass
    return valor or HOST_HOME_POR_DEFECTO

# Crea la carpeta compartida si no existe
def preparar_carpeta():
    ruta = leer_env()
    try:
        os.makedirs(ruta, exist_ok=True)
    except OSError as e:
        print(f"{Fore.RED}✖ ERROR: no se pudo crear la carpeta compartida {ruta}{Style.RESET_ALL}")
        print(f"{Fore.RED}  {e}{Style.RESET_ALL}")
        return None
    return ruta

# Recorta la salida para no inundar la terminal
def cola(texto, limite=1500):
    texto = (texto or "").strip()
    return texto[-limite:] if texto else ""

# Spinner simple
def spinner(proc):
    spin_chars = ['▓', '▒', '░', '▒']
    i = 0
    inicio = time.time()
    while proc.poll() is None:
        seg = int(time.time() - inicio)
        sys.stdout.write(f"\r{Fore.CYAN}▸{Style.RESET_ALL} Procesando... {seg:>4}s {Fore.CYAN}{spin_chars[i % 4]}{Style.RESET_ALL}")
        sys.stdout.flush()
        time.sleep(0.1)
        i += 1
    print(f"\r{Fore.GREEN}✓{Style.RESET_ALL} Operación completada{Style.RESET_ALL}          "
          if proc.returncode == 0 else
          f"\r{Fore.RED}✖{Style.RESET_ALL} Operación terminada con errores{Style.RESET_ALL}     ")

# Ejecutar comando con spinner y devolver también el código de salida
def run_cmd_full(cmd):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
    spin_thread = threading.Thread(target=spinner, args=(proc,))
    spin_thread.start()
    stdout, stderr = proc.communicate()
    spin_thread.join()
    return stdout.decode(errors="replace").strip(), stderr.decode(errors="replace").strip(), proc.returncode

# Ejecutar comando con spinner
def run_cmd(cmd):
    stdout, stderr, _ = run_cmd_full(cmd)
    return stdout, stderr

# Ejecutar comando mostrando su salida en directo (construcciones largas: así se ve qué está pasando)
def run_cmd_stream(cmd):
    print(f"{Style.DIM}$ {cmd}{Style.RESET_ALL}", flush=True)
    try:
        return subprocess.run(cmd, shell=True).returncode
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}⚠ Cancelado por el usuario{Style.RESET_ALL}")
        return 130

# ¿Existe ya la imagen?
def imagen_existe():
    out, _, rc = run_cmd_full(f"{sudo_prefix()}docker image inspect -f '{{{{.Id}}}}' {IMAGEN}")
    return rc == 0 and bool(out.strip())

# Verificar que Docker está corriendo y levantarlo si es necesario
def verificar_docker():
    print(f"{Fore.CYAN}> Verificando servicios del sistema...{Style.RESET_ALL}")
    try:
        subprocess.check_call(f"{sudo_prefix()}docker info", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"{Fore.GREEN}✓ Docker: ONLINE{Style.RESET_ALL}")
        return True
    except subprocess.CalledProcessError:
        print(f"{Fore.YELLOW}⚠ Docker: OFFLINE{Style.RESET_ALL}")
        if sys.platform.startswith("win"):
            print(f"{Fore.RED}✖ En Windows, inicia Docker Desktop manualmente{Style.RESET_ALL}")
            return False
        print(f"{Fore.CYAN}> Intentando levantar servicios...{Style.RESET_ALL}")
        _, err = run_cmd(f"{sudo_prefix()}systemctl start docker")
        try:
            subprocess.check_call(f"{sudo_prefix()}docker info", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"{Fore.GREEN}✓ Servicios iniciados correctamente{Style.RESET_ALL}")
            return True
        except subprocess.CalledProcessError:
            print(f"{Fore.RED}✖ ERROR: No se pudo iniciar Docker{Style.RESET_ALL}")
            if err:
                print(f"{Fore.RED}✖ {cola(err, 400)}{Style.RESET_ALL}")
            return False

# Contenedor creado con "docker run" (versión antigua del script): hay que quitarlo
def migrar_contenedor_antiguo():
    existe, _ = run_cmd(f'{sudo_prefix()}docker ps -a -q -f "name=^{CONTAINER_NAME}$"')
    if not existe:
        return
    proyecto, _ = run_cmd(
        f"{sudo_prefix()}docker inspect -f "
        f"'{{{{ index .Config.Labels \"com.docker.compose.project\" }}}}' {CONTAINER_NAME}"
    )
    if proyecto.strip() == PROYECTO:
        return
    print(f"{Fore.YELLOW}⚠ Contenedor no gestionado por este proyecto, eliminándolo...{Style.RESET_ALL}")
    run_cmd(f"{sudo_prefix()}docker rm -f {CONTAINER_NAME}")
    time.sleep(0.3)

# Función para iniciar el contenedor (construye la imagen si no existe)
def iniciar():
    ruta = preparar_carpeta()
    if not ruta:
        return
    if not os.path.isfile(ARCHIVO_COMPOSE):
        print(f"{Fore.RED}✖ ERROR: no se encuentra {ARCHIVO_COMPOSE}{Style.RESET_ALL}")
        return

    migrar_contenedor_antiguo()

    # Solo se construye si la imagen no existe. Si ya está, arriba en segundos.
    if not imagen_existe():
        print(f"{Fore.YELLOW}⚠ No existe la imagen {IMAGEN}: se construye ahora.{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}  ℹ Puede tardar bastante; abajo verás el progreso real de Docker.{Style.RESET_ALL}")
        rc = run_cmd_stream(f"{compose()} build")
        if rc != 0:
            print(f"{Fore.RED}✖ ERROR: falló la construcción de la imagen{Style.RESET_ALL}")
            return

    print(f"{Fore.GREEN}> Ejecutando protocolo de inicio...{Style.RESET_ALL}")
    rc = run_cmd_stream(f"{compose()} up -d --remove-orphans")
    if rc != 0:
        print(f"{Fore.RED}✖ ERROR: no se pudo levantar el contenedor{Style.RESET_ALL}")
        return

    print(f"{Fore.GREEN}✓ Contenedor [{Fore.CYAN}{CONTAINER_NAME}{Fore.GREEN}] iniciado exitosamente{Style.RESET_ALL}")
    print(f"{Fore.CYAN}  ℹ Carpeta compartida: {ruta} ➜ {HOME_CONTENEDOR}{Style.RESET_ALL}")

    modo, _ = run_cmd(f"{sudo_prefix()}docker inspect -f '{{{{.HostConfig.NetworkMode}}}}' {CONTAINER_NAME}")
    if modo.strip() == "host":
        print(f"{Fore.CYAN}  ℹ Red: host (misma IP que el anfitrión){Style.RESET_ALL}")
    else:
        print(f"{Fore.YELLOW}  ⚠ Red: {modo.strip() or '?'} (no comparte la IP del anfitrión){Style.RESET_ALL}")

    print(f"{Fore.CYAN}  ℹ Nessus: https://localhost:8834 (actívalo la primera vez){Style.RESET_ALL}")

# Abrir shell interactivo en contenedor
def abrir_shell():
    out, _ = run_cmd(f'{sudo_prefix()}docker ps -q -f "name=^{CONTAINER_NAME}$"')
    if not out:
        print(f"{Fore.RED}✖ ERROR: Contenedor no está en ejecución{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}  ℹ Ejecuta la opción 1 primero{Style.RESET_ALL}")
        return
    print(f"{Fore.CYAN}> Estableciendo conexión segura...{Style.RESET_ALL}")
    shell_cmd = (f"{sudo_prefix()}docker exec -ti {CONTAINER_NAME} cmd"
                 if sys.platform.startswith("win")
                 else f"{sudo_prefix()}docker exec -ti {CONTAINER_NAME} /bin/bash")
    subprocess.run(shell_cmd, shell=True)

# Detener y eliminar contenedor (la imagen y la carpeta compartida se conservan)
def detener():
    out, _ = run_cmd(f'{sudo_prefix()}docker ps -a -q -f "name=^{CONTAINER_NAME}$"')
    if not out:
        print(f"{Fore.YELLOW}⚠ Contenedor ya se encuentra inactivo{Style.RESET_ALL}")
        return
    print(f"{Fore.MAGENTA}> Deteniendo servicios y eliminando contenedor...{Style.RESET_ALL}")
    run_cmd(f"{compose()} down --remove-orphans")
    # Por si el contenedor venía de la versión antigua (docker run, sin labels de compose)
    resto, _ = run_cmd(f'{sudo_prefix()}docker ps -a -q -f "name=^{CONTAINER_NAME}$"')
    if resto:
        run_cmd(f"{sudo_prefix()}docker rm -f {CONTAINER_NAME}")
    print(f"{Fore.MAGENTA}✓ Contenedor eliminado (imagen y carpeta compartida intactas){Style.RESET_ALL}")

# Actualizar: reconstruir la imagen con compose, recrear el contenedor y borrar la imagen vieja
def actualizar():
    ruta = preparar_carpeta()
    if not ruta:
        return
    if not os.path.isfile(ARCHIVO_COMPOSE):
        print(f"{Fore.RED}✖ ERROR: no se encuentra {ARCHIVO_COMPOSE}{Style.RESET_ALL}")
        return

    print(f"{Fore.YELLOW}> Comprobando estado del contenedor...{Style.RESET_ALL}")
    migrar_contenedor_antiguo()

    vieja_id, _, _ = run_cmd_full(f"{sudo_prefix()}docker image inspect -f '{{{{.Id}}}}' {IMAGEN}")

    # --pull  : coge la última kalilinux/kali-rolling
    # --no-cache: fuerza a repetir apt update/upgrade del Dockerfile (sin esto Docker reutiliza la caché)
    print(f"{Fore.CYAN}> Reconstruyendo la imagen. Puede tardar mucho; abajo verás el progreso real.{Style.RESET_ALL}")
    inicio = time.time()
    rc = run_cmd_stream(f"{compose()} build --pull --no-cache")
    if rc != 0:
        print(f"{Fore.RED}✖ ERROR: falló la construcción de la imagen (código {rc}){Style.RESET_ALL}")
        print(f"{Fore.YELLOW}  ℹ No se ha modificado nada: la imagen anterior sigue intacta{Style.RESET_ALL}")
        return
    print(f"{Fore.GREEN}✓ Imagen construida en {int(time.time() - inicio)}s{Style.RESET_ALL}")

    print(f"{Fore.MAGENTA}> Recreando el contenedor con la imagen actualizada...{Style.RESET_ALL}")
    rc = run_cmd_stream(f"{compose()} up -d --force-recreate")
    if rc != 0:
        print(f"{Fore.RED}✖ ERROR: la imagen se construyó, pero no se pudo recrear el contenedor{Style.RESET_ALL}")
        return

    nueva_id, _, _ = run_cmd_full(f"{sudo_prefix()}docker image inspect -f '{{{{.Id}}}}' {IMAGEN}")

    # La imagen nueva NO es hija de la vieja (se construye desde la base), así que ahora sí se puede borrar
    if vieja_id and vieja_id != nueva_id:
        _, err, rc = run_cmd_full(f"{sudo_prefix()}docker rmi {vieja_id}")
        if rc != 0:
            print(f"{Fore.YELLOW}⚠ No se pudo borrar la imagen antigua ({vieja_id[:12]}){Style.RESET_ALL}")
            if err:
                print(f"{Fore.YELLOW}{cola(err, 400)}{Style.RESET_ALL}")
        else:
            print(f"{Fore.GREEN}✓ Imagen antigua eliminada ({vieja_id[:12]}){Style.RESET_ALL}")
    else:
        print(f"{Fore.YELLOW}ℹ La imagen no cambió, no hay nada que borrar{Style.RESET_ALL}")

    print(f"{Fore.GREEN}✓ Imagen actualizada: {Fore.CYAN}{IMAGEN}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}✓ Contenedor recreado y listo{Style.RESET_ALL}")
    print(f"{Fore.YELLOW}  ℹ Lo que instales a mano dentro del contenedor se pierde al actualizar:{Style.RESET_ALL}")
    print(f"{Fore.YELLOW}    añádelo al dockerfile para que forme parte de la imagen{Style.RESET_ALL}")

def banner():
    print(f"""
{Fore.CYAN}╔══════════════════════════════════════════════════════════╗
║                                                          ║
║ m    m  mmmm  mmmmm  m        mm   mmmmm                 ║
║ #    # m"  "m #   "# #        ##   #    #                ║
║ #mmmm# #    # #mmm#" #       #  #  #mmmm"                ║
║ #    # #    # #      #       #mm#  #    #                ║
║ #    #  #mm#  #      #mmmmm #    # #mmmm"                ║
║                                                          ║
╠══════════════════════════════════════════════════════════╣
║  > SISTEMA DE GESTIÓN DE CONTENEDORES v3.1               ║
║  > MODO: {Fore.GREEN}HACKER{Style.RESET_ALL}{Fore.CYAN} | CONEXIÓN: {Fore.GREEN}SEGURA{Style.RESET_ALL}{Fore.CYAN}                       ║
╚══════════════════════════════════════════════════════════╝
""")

def menu():
    verificar_docker()
    banner()
    print(f"{Fore.CYAN}  ℹ Compartiendo {Fore.WHITE}{leer_env()}{Fore.CYAN} ➜ {HOME_CONTENEDOR}{Style.RESET_ALL}")
    time.sleep(0.5)
    while True:
        print(f"""
{Fore.CYAN}╔══════════════════════════════════════════════════════════╗
║  {Fore.MAGENTA}▓▓▓▓▓ MENÚ PRINCIPAL ▓▓▓▓▓{Fore.CYAN}                              ║
╠══════════════════════════════════════════════════════════╣
║  {Fore.GREEN}[1]{Style.RESET_ALL} ▸ INICIAR CONTENEDOR     [{Fore.GREEN}▲{Style.RESET_ALL}]                        ║
║  {Fore.CYAN}[2]{Style.RESET_ALL} ▸ ABRIR SHELL INTERACTIVO [{Fore.CYAN}◈{Style.RESET_ALL}]                       ║
║  {Fore.MAGENTA}[3]{Style.RESET_ALL} ▸ DETENER/ELIMINAR      [{Fore.MAGENTA}▼{Style.RESET_ALL}]                         ║
║  {Fore.YELLOW}[4]{Style.RESET_ALL} ▸ ACTUALIZAR/REBUILD    [{Fore.YELLOW}⟳{Style.RESET_ALL}]                         ║
║  {Fore.RED}[5]{Style.RESET_ALL} ▸ SALIR DEL SISTEMA       [{Fore.RED}✖{Style.RESET_ALL}]                       ║
╠══════════════════════════════════════════════════════════╣
║  {Fore.YELLOW}▸ SELECCIONA TU OPCIÓN:{Style.RESET_ALL} """, end="")
        opcion = input(f"{Fore.CYAN}▸{Style.RESET_ALL} ")
        
        print(f"{Fore.CYAN}╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
        
        if opcion == "1":
            print(f"{Fore.GREEN}[▓] INICIANDO PROTOCOLO...{Style.RESET_ALL}")
            iniciar()
        elif opcion == "2":
            print(f"{Fore.CYAN}[▓] ABRIENDO CANAL DE COMUNICACIÓN...{Style.RESET_ALL}")
            abrir_shell()
        elif opcion == "3":
            print(f"{Fore.MAGENTA}[▓] DETENIENDO Y ELIMINANDO CONTENEDOR...{Style.RESET_ALL}")
            detener()
        elif opcion == "4":
            print(f"{Fore.YELLOW}[▓] RECONSTRUYENDO IMAGEN Y GUARDANDO CAMBIOS...{Style.RESET_ALL}")
            actualizar()
        elif opcion == "5":
            print(f"""
{Fore.RED}
╔══════════════════════════════════════════════════════════╗
║  > CERRANDO SESIÓN...                                    ║
║  > CONEXIÓN TERMINADA                                    ║
║  > HASTA LA PRÓXIMA, HACKER                              ║
╚══════════════════════════════════════════════════════════╝
{Style.RESET_ALL}""")
            break
        else:
            print(f"{Fore.RED}╔══════════════════════════════════════════════════════════╗")
            print(f"║  █ ERROR: OPCIÓN INVÁLIDA                                 ║")
            print(f"║  █ REINTENTA CON UN COMANDO VÁLIDO                       ║")
            print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
        print()

if __name__ == "__main__":
    menu()

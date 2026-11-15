# Construye la imagen a partir del dockerfile usando docker compose.
# Uso: ./constructor.sh [opciones extra para docker compose build]

set -e
cd "$(dirname "$0")"

if docker info >/dev/null 2>&1; then
    SUDO=""
else
    SUDO="sudo"
fi

$SUDO docker compose build --pull "$@"

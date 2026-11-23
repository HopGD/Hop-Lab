#Cogemos el docker original de kali
FROM kalilinux/kali-rolling

LABEL maintainer="Hop"

# Evita que apt/dpkg se queden esperando respuestas durante el build
ENV DEBIAN_FRONTEND=noninteractive

# Añadimos las herramientas a la máquina (puedes probar a añadir)
# full-upgrade actualiza también lo que necesita dependencias nuevas (rolling)
RUN apt-get update && apt-get full-upgrade -y && \
    apt-get install -y nmap metasploit-framework exploitdb wordlists net-tools iproute2 iputils-ping python3 python3-pip python3-setuptools git nikto hydra nuclei dirb nano wfuzz seclists netcat-traditional dirbuster sqlmap theharvester gophish enum4linux ftp exiftool steghide whatweb arp-scan evil-winrm wpscan python3-impacket && \
    cp /usr/share/wordlists/rockyou.txt.gz /root/ && gunzip /root/rockyou.txt.gz && \
    cp -r /usr/share/dirbuster/ /root/wordlists/

# Instalamos tambien tor y proxychains y configuramos proxychains con tor
# Limpiamos las listas de apt para que la imagen pese menos
RUN apt-get install -y tor proxychains && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY config/proxychains.conf /etc/proxychains.conf

# Aquí se monta la carpeta del host (ver .env / compose.yaml)
WORKDIR /home/kali

# Establecemos la shell por defecto
CMD ["/bin/bash"]

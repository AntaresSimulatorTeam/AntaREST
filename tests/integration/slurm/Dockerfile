FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        libgomp1 \
        munge \
        openssh-server \
        slurm-client \
        slurmctld \
        slurmd \
        unzip \
        zip \
    && rm -rf /var/lib/apt/lists/*

ARG ANTARES_SOLVER_RELEASE=v9.3.13
ARG ANTARES_SOLVER_MINOR=9.3

RUN mkdir -p "/opt/antares/${ANTARES_SOLVER_MINOR}" \
    && curl -fsSL "https://github.com/AntaresSimulatorTeam/Antares_Simulator/releases/download/${ANTARES_SOLVER_RELEASE}/antares-solver_ubuntu22.04.tar.gz" \
        | tar -xz -C "/opt/antares/${ANTARES_SOLVER_MINOR}" \
    && chmod +x "/opt/antares/${ANTARES_SOLVER_MINOR}/antares-solver" \
    && LD_LIBRARY_PATH="/opt/antares/${ANTARES_SOLVER_MINOR}" "/opt/antares/${ANTARES_SOLVER_MINOR}/antares-solver" --version

RUN useradd -m -s /bin/bash slurmtest \
    && usermod -p '*' slurmtest \
    && install -d -m 700 -o slurmtest -g slurmtest /home/slurmtest/.ssh

RUN mkdir -p /run/sshd /etc/ssh/sshd_config.d \
    && printf '%s\n' \
        'PubkeyAuthentication yes' \
        'PasswordAuthentication no' \
        'KbdInteractiveAuthentication no' \
        'PermitRootLogin no' \
        > /etc/ssh/sshd_config.d/99-slurmtest.conf \
    && ssh-keygen -A \
    && /usr/sbin/sshd -t

RUN install -d -m 700 -o munge -g munge /etc/munge /var/lib/munge /var/log/munge \
    && install -d -m 755 -o munge -g munge /run/munge \
    && dd if=/dev/urandom bs=1 count=1024 of=/etc/munge/munge.key \
    && chown munge:munge /etc/munge/munge.key \
    && chmod 0400 /etc/munge/munge.key \
    && install -d -m 755 -o slurm -g slurm /etc/slurm /var/spool/slurmctld /var/log/slurm \
    && install -d -m 755 -o root -g root /var/spool/slurmd

COPY slurm.conf.template /etc/slurm/slurm.conf.template
COPY launch_antares.sh /opt/antares/launch_antares.sh
COPY entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod +x /opt/antares/launch_antares.sh /usr/local/bin/entrypoint.sh

EXPOSE 22

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
